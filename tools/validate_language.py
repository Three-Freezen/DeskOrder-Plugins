#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a DeskOrder language pack payload (i18n/<code>.json).

Checks (same rules as the host's LanguagePackService):
  * flat JSON object of string values;
  * every key exists in the host's i18n source;
  * {0} / {1} ... placeholder sets match the source entry exactly;
  * value length <= 4000; empty string = untranslated (allowed, not counted);
  * reports coverage = translated keys / host keys.

Usage:
    python tools/validate_language.py samples/lang-ja/i18n/ja.json
    python tools/validate_language.py ja.json --source ../DeskOrder/i18n/source.zh.json
    python tools/validate_language.py ja.json --keys tools/host-keys.json --json

Exit code 0 = OK, 1 = errors (unknown key / placeholder mismatch / bad JSON).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACEHOLDER_RE = re.compile(r"(?<!\{)\{(\d+)(?:[^}]*)?\}(?!\})")
MAX_VALUE = 4000
MAX_REPORTED = 20


def placeholders(text: str) -> set[int]:
    return {int(m.group(1)) for m in PLACEHOLDER_RE.finditer(text or "")}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def host_sources(source: Path | None, keys_file: Path | None) -> tuple[dict[str, set[int]], int]:
    """Return key -> expected placeholders and the host key count."""
    if source:
        zh = read_json(source)
        en_path = source.with_name("source.en.json")
        en = read_json(en_path) if en_path.exists() else {}
        merged = {k: v for k, v in zh.items() if not k.startswith("_")}
        for k, v in en.items():
            if k.startswith("_"):
                continue
            merged.setdefault(k, v)
        return {k: placeholders(v) for k, v in merged.items()}, len(merged)

    path = keys_file or (HERE / "host-keys.json")
    if not path.exists():
        raise SystemExit(f"error: host key file not found: {path}")
    data = read_json(path)
    return {k: set(v) for k, v in data.items()}, len(data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("translation", help="i18n/<code>.json to validate")
    parser.add_argument("--source", help="host i18n/source.zh.json (dev checkout)")
    parser.add_argument("--keys", help="pre-exported host-keys.json")
    parser.add_argument("--manifest", help="plugin.json; checks declared coverage within 2 percent")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    translation_path = Path(args.translation)
    try:
        payload = read_json(translation_path)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot read {translation_path}: {exc}")
        return 1
    if not isinstance(payload, dict):
        print("ERROR: payload must be a flat JSON object")
        return 1

    host, host_count = host_sources(
        Path(args.source) if args.source else None,
        Path(args.keys) if args.keys else None,
    )

    errors: list[str] = []
    translated = 0
    for key, value in payload.items():
        if key.startswith("_"):
            errors.append(f"unknown key: {key}")
            continue
        if key not in host:
            errors.append(f"unknown key: {key}")
            continue
        if not isinstance(value, str):
            errors.append(f"key '{key}': value must be a string")
            continue
        if len(value) > MAX_VALUE:
            errors.append(f"key '{key}': value is longer than {MAX_VALUE} characters")
            continue
        if not value.strip():
            continue
        expected = host[key]
        actual = placeholders(value)
        if expected != actual:
            fmt = lambda s: "none" if not s else ", ".join("{%d}" % i for i in sorted(s))
            errors.append(
                f"key '{key}': expected placeholders {fmt(expected)}, got {fmt(actual)}"
            )
            continue
        translated += 1

    if translated == 0 and not errors:
        errors.append("payload contains no translated entries")

    coverage = translated / host_count if host_count else 0.0
    declared = None
    if args.manifest:
        try:
            manifest = read_json(Path(args.manifest))
            declared = (manifest.get("language") or {}).get("coverage")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"cannot read manifest: {exc}")
    if isinstance(declared, (int, float)) and abs(declared - coverage) > 0.02:
        errors.append(
            f"declared coverage {declared:.0%} differs from actual {coverage:.0%} by more than 2%"
        )

    reported = errors[:MAX_REPORTED]
    if args.json:
        print(json.dumps(
            {
                "ok": not errors,
                "translated": translated,
                "hostKeys": host_count,
                "coverage": round(coverage, 4),
                "declaredCoverage": declared,
                "errors": errors,
            },
            ensure_ascii=False,
            indent=2,
        ))
    else:
        for error in reported:
            print("ERROR:", error)
        if len(errors) > len(reported):
            print(f"... {len(errors) - len(reported)} more error(s)")
        print(
            f"{'OK' if not errors else 'FAILED'}: {translated}/{host_count} keys "
            f"({coverage:.2%} coverage)"
        )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
