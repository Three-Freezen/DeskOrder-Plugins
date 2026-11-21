#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate registry.json (structure + optional remote assets).

Usage:
    python tools/validate_registry.py [--check-assets] [--check-signatures] [registry.json]

Exit code 0 = OK, 1 = at least one error.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import minisign_lite  # noqa: E402  (同目录的签名工具，CI 里不装 minisign 也能验)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{2,63}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?$")
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
LANG_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
KINDS = {"widget", "zonebar", "appearance", "language", "tool", "integration"}
CODE_KINDS = {"widget", "zonebar", "tool", "integration"}
# 各类型开放的「最低」插件 API 版本：widget=1 / zonebar=2 / tool=3 / integration（数据源）=4。
# v1.2.2 起 apiVersion 不再要求精确等于最低版本：单类型插件的 v5 能力（插件设置页、本地化名）
# 可以声明 5；多类型包取各能力最低要求里最大的一个。声明式包仍固定 0。
API_VERSION_BY_KIND = {
    "widget": 1,
    "zonebar": 2,
    "tool": 3,
    "integration": 4,
    "appearance": 0,
    "language": 0,
}
# 宿主当前插件 API 版本（plugin.schema.json 的 maximum 与它保持一致）。
CURRENT_API_VERSION = 5
MAX_SIZE = 50 * 1024 * 1024
OFFICIAL_OWNER = "three-freezen"


def localized_ok(value) -> bool:
    return isinstance(value, dict) and any(
        isinstance(value.get(k), str) and value[k].strip() for k in ("zh", "en")
    )


def validate_kinds(kind, kinds) -> tuple[list[str] | None, list[str]]:
    """一个包多类型：kinds 与宿主同一套规则。

    返回 (解析后的完整能力集合, 错误列表)；kinds 缺省时返回 None（= 只有 kind 一种）。
    规则：1–4 个、元素必须是合法类型、不允许重复、kinds[0] 必须等于 kind；
    代码类之间可任意组合，不允许声明式与代码类混装；声明式包只能写 [kind]。
    """
    errors: list[str] = []
    if kinds is None:
        return None, errors
    if not isinstance(kinds, list):
        return None, ["kinds must be an array"]
    if not 1 <= len(kinds) <= 4:
        return None, ["kinds must have 1..4 entries"]
    parsed: list[str] = []
    for index, value in enumerate(kinds):
        if not isinstance(value, str) or value not in KINDS:
            errors.append(f"kinds[{index}] is invalid")
            continue
        if value in parsed:
            errors.append(f"kinds[{index}] duplicates '{value}'")
            continue
        parsed.append(value)
    if errors:
        return None, errors
    if parsed[0] != kind:
        return None, [f"kinds[0] must equal kind ('{kind}')"]
    code = [value for value in parsed if value in CODE_KINDS]
    if code and len(code) != len(parsed):
        return None, ["kinds cannot mix declarative and code plugin kinds"]
    if not code and len(parsed) > 1:
        return None, ["declarative packages cannot declare multiple kinds"]
    return parsed, errors


def is_official(entry: dict) -> bool:
    author = entry.get("author") or {}
    github = str(author.get("github", "")).strip().lower()
    repo = str(entry.get("repo", "")).strip().lower()
    return github == OFFICIAL_OWNER and repo.startswith(OFFICIAL_OWNER + "/")


def validate_signature(entry: dict) -> list[str]:
    """签名相关规则：官方代码插件必须有签名；有签名就得是 74 字节的 minisign 结构。"""
    errors: list[str] = []
    kind = entry.get("kind")
    inline = entry.get("signature")
    url = entry.get("signatureUrl")

    if inline is not None and not isinstance(inline, str):
        errors.append("signature must be a string")
    if url is not None:
        if not isinstance(url, str) or not url.startswith("https://"):
            errors.append("signatureUrl must be https")
        elif not url.endswith(".minisig"):
            errors.append("signatureUrl must point to a .minisig asset")

    if is_official(entry) and kind in CODE_KINDS and not inline and not url:
        errors.append(
            "official code plugins must be signed (add signature or signatureUrl); "
            "the app refuses to install them unsigned"
        )

    if isinstance(inline, str) and inline.strip():
        lines = [line.strip() for line in inline.replace("\r\n", "\n").split("\n") if line.strip()]
        payload = None
        for line in lines:
            if line.startswith("untrusted comment:") or line.startswith("trusted comment:"):
                continue
            payload = line
            break
        if payload is None:
            errors.append("signature has no base64 payload")
        else:
            try:
                raw = base64.b64decode(payload)
            except Exception:  # noqa: BLE001
                errors.append("signature is not valid base64")
            else:
                if len(raw) != 74 or raw[:2] not in (b"Ed", b"ED"):
                    errors.append("signature must be a 74-byte Ed25519 minisign signature")
    return errors


def validate_blocked(blocked) -> list[str]:
    errors: list[str] = []
    if blocked is None:
        return errors
    if not isinstance(blocked, list):
        return ["blocked must be an array"]
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(blocked):
        label = f"blocked[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object")
            continue
        pid = item.get("id", "")
        if not ID_RE.match(str(pid)):
            errors.append(f"{label}.id is invalid")
        version = item.get("version")
        if version is not None and not SEMVER_RE.match(str(version)):
            errors.append(f"{label}.version must be SemVer or omitted")
        reason = item.get("reason")
        if reason is not None and not localized_ok(reason):
            errors.append(f"{label}.reason.zh/en must be a non-empty object")
        key = (str(pid), str(version or "*"))
        if key in seen:
            errors.append(f"{label} duplicates {key[0]}@{key[1]}")
        seen.add(key)
    return errors


def validate(entry: dict, seen: set[str]) -> list[str]:
    errors: list[str] = []
    pid = entry.get("id", "")
    if not ID_RE.match(pid):
        errors.append("id is invalid")
    if pid in seen:
        errors.append("id is duplicated")
    seen.add(pid)

    if not localized_ok(entry.get("name")):
        errors.append("name.zh/en is required")
    if not localized_ok(entry.get("summary")):
        errors.append("summary.zh/en is required")
    if not SEMVER_RE.match(entry.get("version", "")):
        errors.append("version is not SemVer")
    if not SEMVER_RE.match(entry.get("minAppVersion", "")):
        errors.append("minAppVersion is not SemVer")

    author = entry.get("author") or {}
    if not isinstance(author, dict) or not author.get("name") or not author.get("github"):
        errors.append("author.name/author.github is required")

    if not REPO_RE.match(entry.get("repo", "")):
        errors.append("repo must be owner/name")
    if not entry.get("license"):
        errors.append("license is required")

    kind = entry.get("kind")
    if kind not in KINDS:
        errors.append("kind is invalid")
    parsed_kinds, kinds_errors = validate_kinds(kind, entry.get("kinds"))
    errors.extend(kinds_errors)
    api = entry.get("apiVersion", -1)
    # apiVersion 语义：代码类「≥ 该能力最低版本、≤ 宿主当前版本」，不是精确等于 ——
    # v1.2.2 起单类型插件也能用 v5 能力（插件设置页 / 命令与数据源本地化名），
    # 多类型包取各能力最低要求的最大值。声明式包仍固定 0。
    api_is_int = isinstance(api, int) and not isinstance(api, bool)
    if parsed_kinds is None:
        minimum = API_VERSION_BY_KIND.get(kind)
        if minimum is not None:
            if kind in CODE_KINDS:
                if not api_is_int or api < minimum:
                    errors.append(f"apiVersion must be at least {minimum} for {kind} plugins")
                elif api > CURRENT_API_VERSION:
                    errors.append(
                        f"apiVersion must be <= {CURRENT_API_VERSION} for {kind} plugins"
                    )
            elif api != minimum:
                errors.append(f"apiVersion must be {minimum} for {kind} plugins")
    else:
        # 多类型：apiVersion 取各能力最低要求的最大值（一个包同时用两类能力，
        # 宿主 API 至少要满足要求最高的那一类）。
        required_api = max(API_VERSION_BY_KIND[value] for value in parsed_kinds)
        if not api_is_int or api < required_api:
            errors.append(
                f"apiVersion must be at least {required_api} for kinds "
                f"[{', '.join(parsed_kinds)}]"
            )
        elif api > CURRENT_API_VERSION:
            errors.append(
                f"apiVersion must be <= {CURRENT_API_VERSION} for kinds "
                f"[{', '.join(parsed_kinds)}]"
            )
    effective_kinds = parsed_kinds or ([kind] if kind in KINDS else [])

    url = entry.get("downloadUrl", "")
    if not str(url).startswith("https://"):
        errors.append("downloadUrl must be https")
    size = entry.get("size")
    if not isinstance(size, int) or size < 0 or size > MAX_SIZE:
        errors.append("size must be 0..50 MB")
    sha = entry.get("sha256", "")
    if not SHA_RE.match(str(sha)):
        errors.append("sha256 must be 64 lowercase hex chars")

    if "widget" in effective_kinds:
        # registry 条目不必带 widgets（市场卡片用不到）；带了就顺手校验。
        widgets = entry.get("widgets")
        if widgets is not None:
            if not (1 <= len(widgets) <= 8):
                errors.append("widgets must have 1..8 entries")
            for w in widgets:
                if not ID_RE.match((w or {}).get("id", "")):
                    errors.append("widgets[].id is invalid")
                if not localized_ok((w or {}).get("name")):
                    errors.append("widgets[].name.zh/en is required")
    if kind == "language":
        lang = entry.get("language") or {}
        if not LANG_RE.match(str(lang.get("code", ""))):
            errors.append("language.code is invalid")
        if not lang.get("nativeName"):
            errors.append("language.nativeName is required")
        coverage = lang.get("coverage")
        if not isinstance(coverage, (int, float)) or not (0 <= coverage <= 1):
            errors.append("language.coverage must be 0..1")

    errors.extend(validate_signature(entry))
    changelog = entry.get("changelog")
    if changelog is not None and not localized_ok(changelog):
        errors.append("changelog.zh/en must be a non-empty object")

    return [f"{pid or '<no id>'}: {e}" for e in errors]


def check_asset(entry: dict) -> list[str]:
    pid = entry.get("id", "?")
    url = entry.get("downloadUrl", "")
    expected_sha = entry.get("sha256", "")
    expected_size = entry.get("size", -1)
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
    except Exception as exc:  # noqa: BLE001 - report the real reason
        return [f"{pid}: cannot download asset: {exc}"]
    if expected_size >= 0 and len(data) != expected_size:
        return [f"{pid}: size mismatch ({len(data)} != {expected_size})"]
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_sha:
        return [f"{pid}: sha256 mismatch ({actual} != {expected_sha})"]
    return []


def trusted_public_key() -> str | None:
    """官方公钥（信任锚）。公钥可以公开，私钥绝不进仓库。"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "official.pub")
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def check_signature(entry: dict, package_bytes: bytes) -> list[str]:
    pid = entry.get("id", "?")
    inline = entry.get("signature")
    url = entry.get("signatureUrl")
    if not inline and not url:
        return []

    key_text = trusted_public_key()
    if key_text is None:
        return [f"{pid}: tools/official.pub is missing, cannot verify signatures"]

    if inline:
        signature_text = inline
    else:
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                signature_text = response.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            return [f"{pid}: cannot download signature: {exc}"]

    try:
        key_id, public_key = minisign_lite.parse_public_key(key_text)
        minisign_lite.verify_signature(
            public_key, key_id, f"{pid}.dopkg", package_bytes, signature_text
        )
    except Exception as exc:  # noqa: BLE001
        return [f"{pid}: signature check failed: {exc}"]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("registry", nargs="?", default="registry.json")
    parser.add_argument("--check-assets", action="store_true")
    parser.add_argument("--check-signatures", action="store_true",
                        help="download every signed package and verify it against tools/official.pub")
    args = parser.parse_args()

    try:
        with open(args.registry, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot read {args.registry}: {exc}")
        return 1

    errors: list[str] = []
    if data.get("schemaVersion") != 1:
        errors.append("schemaVersion must be 1")
    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        errors.append("plugins[] is required")
        plugins = []

    seen: set[str] = set()
    for entry in plugins:
        if not isinstance(entry, dict):
            errors.append("plugins[] entry must be an object")
            continue
        errors.extend(validate(entry, seen))

    errors.extend(validate_blocked(data.get("blocked")))

    if args.check_assets and not errors:
        for entry in plugins:
            errors.extend(check_asset(entry))

    if args.check_signatures and not errors:
        for entry in plugins:
            if not isinstance(entry, dict) or not (entry.get("signature") or entry.get("signatureUrl")):
                continue
            try:
                with urllib.request.urlopen(entry.get("downloadUrl", ""), timeout=60) as response:
                    payload = response.read()
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{entry.get('id', '?')}: cannot download asset for signature check: {exc}")
                continue
            errors.extend(check_signature(entry, payload))

    if errors:
        for error in errors:
            print("ERROR:", error)
        print(f"FAILED: {len(errors)} error(s), {len(plugins)} plugin(s)")
        return 1

    print(f"OK: {len(plugins)} plugin(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
