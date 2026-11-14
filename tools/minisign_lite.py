#!/usr/bin/env python3
"""minisign_lite — 无依赖的 minisign 兼容签名工具。

为什么需要它：DeskOrder 市场要求官方代码插件带 minisign 签名，应用侧用内嵌公钥验签。
上游 minisign 是 C 写的，作者机器上不一定装了；CI 也不该为了验一个签名去装编译链。
这个脚本用纯 Python 复刻 minisign 的**文件格式**（不是重新发明格式）：

- 公钥文件 / 裸 base64：``Ed`` + 8B key id + 32B Ed25519 公钥（base64 后 56 字符，``RW…``）
- 签名文件：4 行文本，算法标识 ``Ed``（签文件原文）或 ``ED``（签 BLAKE2b-512 摘要）
- 全局签名：对「主签名(64B) + trusted comment 原文」再做一次 Ed25519

所以用官方 ``minisign -S`` 签出来的包，这个脚本能验；这个脚本签出来的包，官方 minisign
和应用也能验。**私钥只以本脚本自己的 JSON 形式保存（未加密）**，仅用于本地/CI 出包；
真正的发布私钥应当保存在密码管理器或 CI secret 里，不要进仓库。

用法：
    python minisign_lite.py keygen --out keys --name official
    python minisign_lite.py sign --key keys/official.key.json --file x.dopkg [--prehashed]
    python minisign_lite.py verify --pub keys/official.pub --file x.dopkg --sig x.dopkg.minisig
    python minisign_lite.py vectors --pub keys/lab.pub --key keys/lab.key.json
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import time

# ── Ed25519（RFC 8032 参考实现，纯整数运算；只用于出包，慢一点无所谓） ──

Q = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493


def _sha512(data: bytes) -> bytes:
    return hashlib.sha512(data).digest()


def _inv(x: int) -> int:
    return pow(x, Q - 2, Q)


_D = (-121665 * _inv(121666)) % Q
_I = pow(2, (Q - 1) // 4, Q)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(_D * y * y + 1)
    x = pow(xx, (Q + 3) // 8, Q)
    if (x * x - xx) % Q != 0:
        x = (x * _I) % Q
    if x % 2 != 0:
        x = Q - x
    return x


_BY = (4 * _inv(5)) % Q
_B = (_xrecover(_BY) % Q, _BY)


def _edwards(p: tuple[int, int], q: tuple[int, int]) -> tuple[int, int]:
    x1, y1 = p
    x2, y2 = q
    k = _D * x1 * x2 * y1 * y2
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + k)
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - k)
    return (x3 % Q, y3 % Q)


def _scalarmult(p: tuple[int, int], e: int) -> tuple[int, int]:
    if e == 0:
        return (0, 1)
    q = _scalarmult(p, e // 2)
    q = _edwards(q, q)
    if e & 1:
        q = _edwards(q, p)
    return q


def _encodepoint(p: tuple[int, int]) -> bytes:
    x, y = p
    value = y | ((x & 1) << 255)
    return value.to_bytes(32, "little")


def _decodepoint(data: bytes) -> tuple[int, int] | None:
    if len(data) != 32:
        return None
    value = int.from_bytes(data, "little")
    sign = (value >> 255) & 1
    y = value & ((1 << 255) - 1)
    if y >= Q:
        return None
    x = _xrecover(y)
    if x == 0 and sign == 1:
        return None
    if (x & 1) != sign:
        x = Q - x
    return (x, y)


def _clamp(seed: bytes) -> int:
    h = _sha512(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a


def _hint(data: bytes) -> int:
    # RFC 8032：整个 512 位摘要按小端解释后 mod L（不是只取前 32 字节）。
    return int.from_bytes(_sha512(data), "little") % L


def ed25519_public_key(seed: bytes) -> bytes:
    return _encodepoint(_scalarmult(_B, _clamp(seed)))


def ed25519_sign(seed: bytes, message: bytes) -> bytes:
    pk = ed25519_public_key(seed)
    a = _clamp(seed)
    h = _sha512(seed)
    r = _hint(h[32:64] + message)
    big_r = _encodepoint(_scalarmult(_B, r))
    s = (r + _hint(big_r + pk + message) * a) % L
    return big_r + s.to_bytes(32, "little")


def ed25519_verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    if len(public_key) != 32 or len(signature) != 64:
        return False
    point_a = _decodepoint(public_key)
    point_r = _decodepoint(signature[:32])
    if point_a is None or point_r is None:
        return False
    s = int.from_bytes(signature[32:], "little")
    if s >= L:
        return False
    k = _hint(signature[:32] + public_key + message)
    left = _scalarmult(_B, s)
    right = _edwards(point_r, _scalarmult(point_a, k))
    return left == right


# ── minisign 容器 ──

SIG_ALG_RAW = b"Ed"
SIG_ALG_PREHASHED = b"ED"


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def public_key_text(key_id: bytes, public_key: bytes) -> str:
    raw = b"Ed" + key_id + public_key
    return (
        "untrusted comment: minisign public key %s\n%s\n"
        % (key_id.hex().upper(), b64(raw))
    )


def parse_public_key(text: str) -> tuple[bytes, bytes]:
    payload = None
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.strip()
        if not line or line.startswith("untrusted comment:") or line.startswith("trusted comment:"):
            continue
        payload = line
        break
    if payload is None:
        raise ValueError("public key has no base64 payload")
    raw = base64.b64decode(payload)
    if len(raw) != 42 or raw[:2] != b"Ed":
        raise ValueError("not an Ed25519 minisign public key")
    return raw[2:10], raw[10:42]


def signature_text(seed: bytes, key_id: bytes, filename: str, data: bytes, prehashed: bool) -> str:
    body = hashlib.blake2b(data, digest_size=64).digest() if prehashed else data
    signature = ed25519_sign(seed, body)
    algorithm = SIG_ALG_PREHASHED if prehashed else SIG_ALG_RAW
    trusted = "timestamp:%d\tfile:%s" % (int(time.time()), filename)
    if prehashed:
        trusted += "\tprehashed"
    global_signature = ed25519_sign(seed, signature + trusted.encode("utf-8"))
    return (
        "untrusted comment: signature from minisign secret key\n%s\n"
        "trusted comment: %s\n%s\n"
        % (b64(algorithm + key_id + signature), trusted, b64(global_signature))
    )


def verify_signature(public_key: bytes, expected_key_id: bytes, filename: str, data: bytes, text: str) -> str:
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n") if line.strip()]
    payloads = []
    trusted = None
    for line in lines:
        if line.startswith("untrusted comment:"):
            continue
        if line.startswith("trusted comment:"):
            trusted = line[len("trusted comment:"):].lstrip()
            continue
        payloads.append(line)
    if not payloads:
        raise ValueError("signature file has no base64 payload")
    raw = base64.b64decode(payloads[0])
    if len(raw) != 74:
        raise ValueError("signature has an unexpected length")
    algorithm, key_id, signature = raw[:2], raw[2:10], raw[10:]
    if key_id != expected_key_id:
        raise ValueError("signature was made by a different key")
    prehashed = algorithm == SIG_ALG_PREHASHED
    if algorithm not in (SIG_ALG_RAW, SIG_ALG_PREHASHED):
        raise ValueError("unsupported signature algorithm %r" % algorithm)
    body = hashlib.blake2b(data, digest_size=64).digest() if prehashed else data
    if not ed25519_verify(public_key, body, signature):
        raise ValueError("signature does not match the file")
    if len(payloads) > 1 and trusted is not None:
        global_signature = base64.b64decode(payloads[1])
        if not ed25519_verify(public_key, signature + trusted.encode("utf-8"), global_signature):
            raise ValueError("trusted comment signature does not match")
    return "prehashed" if prehashed else "raw"


# ── CLI ──


def cmd_keygen(args: argparse.Namespace) -> int:
    os.makedirs(args.out, exist_ok=True)
    seed = secrets.token_bytes(32)
    key_id = secrets.token_bytes(8)
    public_key = ed25519_public_key(seed)
    key_path = os.path.join(args.out, args.name + ".key.json")
    pub_path = os.path.join(args.out, args.name + ".pub")
    if os.path.exists(key_path) and not args.force:
        print("refusing to overwrite %s (use --force)" % key_path, file=sys.stderr)
        return 1
    with open(key_path, "w", encoding="utf-8") as handle:
        json.dump(
            {
                "comment": "minisign_lite secret key — DO NOT COMMIT",
                "keyId": key_id.hex(),
                "seed": b64(seed),
                "publicKey": b64(b"Ed" + key_id + public_key),
            },
            handle,
            indent=2,
        )
        handle.write("\n")
    with open(pub_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(public_key_text(key_id, public_key))
    print("wrote %s" % key_path)
    print("wrote %s" % pub_path)
    print("public key: %s" % b64(b"Ed" + key_id + public_key))
    return 0


def load_key(path: str) -> tuple[bytes, bytes]:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return base64.b64decode(payload["seed"]), bytes.fromhex(payload["keyId"])


def cmd_sign(args: argparse.Namespace) -> int:
    seed, key_id = load_key(args.key)
    with open(args.file, "rb") as handle:
        data = handle.read()
    text = signature_text(seed, key_id, os.path.basename(args.file), data, args.prehashed)
    out = args.output or (args.file + ".minisig")
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print("signed %s -> %s" % (args.file, out))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    with open(args.pub, "r", encoding="utf-8") as handle:
        key_id, public_key = parse_public_key(handle.read())
    with open(args.sig, "r", encoding="utf-8") as handle:
        text = handle.read()
    with open(args.file, "rb") as handle:
        data = handle.read()
    try:
        mode = verify_signature(public_key, key_id, os.path.basename(args.file), data, text)
    except Exception as error:  # noqa: BLE001 - CLI 边界
        print("FAILED: %s" % error, file=sys.stderr)
        return 1
    print("OK: %s signature, key id %s" % (mode, key_id.hex()))
    return 0


def cmd_vectors(args: argparse.Namespace) -> int:
    """生成自测台用的固定向量（公钥 / 载荷 / 签名 / 被篡改的一份）。"""
    seed, key_id = load_key(args.key)
    public_key = ed25519_public_key(seed)
    payload = b"DeskOrder plugin signature self-test payload v1"
    text = signature_text(seed, key_id, "selftest.dopkg", payload, prehashed=False)
    tampered = signature_text(seed, key_id, "selftest.dopkg", payload + b"!", prehashed=False)
    prehashed = signature_text(seed, key_id, "selftest.dopkg", payload, prehashed=True)
    print(
        json.dumps(
            {
                "publicKey": b64(b"Ed" + key_id + public_key),
                "payload": b64(payload),
                "signature": text,
                "signatureTampered": tampered,
                "signaturePrehashed": prehashed,
            },
            indent=2,
        )
    )
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="minisign-compatible signing without dependencies")
    sub = parser.add_subparsers(dest="command", required=True)

    keygen = sub.add_parser("keygen", help="generate a minisign key pair")
    keygen.add_argument("--out", required=True)
    keygen.add_argument("--name", required=True)
    keygen.add_argument("--force", action="store_true")
    keygen.set_defaults(func=cmd_keygen)

    sign = sub.add_parser("sign", help="sign a file")
    sign.add_argument("--key", required=True)
    sign.add_argument("--file", required=True)
    sign.add_argument("--output")
    sign.add_argument("--prehashed", action="store_true", help="sign the BLAKE2b-512 digest (minisign -S default)")
    sign.set_defaults(func=cmd_sign)

    verify = sub.add_parser("verify", help="verify a signature")
    verify.add_argument("--pub", required=True)
    verify.add_argument("--file", required=True)
    verify.add_argument("--sig", required=True)
    verify.set_defaults(func=cmd_verify)

    vectors = sub.add_parser("vectors", help="print self-test vectors for the plugin lab")
    vectors.add_argument("--key", required=True)
    vectors.add_argument("--pub")
    vectors.set_defaults(func=cmd_vectors)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
