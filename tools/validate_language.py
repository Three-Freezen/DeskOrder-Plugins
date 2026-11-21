#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a DeskOrder language pack payload (i18n/<code>.json).

Checks (same rules as the host's LanguagePackService):
  * flat JSON object of string values, plus an optional `_plural` section;
  * every key exists in the host's i18n source;
  * {0} / {1} ... placeholder sets match the source entry exactly;
  * value length <= 4000; empty string = untranslated (allowed, not counted);
  * `_plural`: { hostKey: { zero/one/two/few/many/other: text } }; nested keys must
    exist in the host source, categories must be one of the six ICU categories,
    text must be non-empty and keep the same placeholder set as the source entry;
  * reports coverage = translated keys / host keys (`_plural` does not count).

RTL language codes (ar / he / fa / ur ...) are allowed: the host mirrors the UI with
WPF FlowDirection, the pack itself is a plain dictionary like any other language.

Usage:
    python tools/validate_language.py samples/lang-ja/i18n/ja.json
    python tools/validate_language.py samples/lang-ar/i18n/ar.json --keys tools/host-keys.json
    python tools/validate_language.py ar.json --source ../DeskOrder/i18n/source.zh.json
    python tools/validate_language.py ar.json --keys tools/host-keys.json --json

Exit code 0 = OK, 1 = errors (unknown key / placeholder mismatch / bad plural form / bad JSON).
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
PLURAL_SECTION = "_plural"
PLURAL_CATEGORIES = ("zero", "one", "two", "few", "many", "other")


def placeholders(text: str) -> set[int]:
    return {int(m.group(1)) for m in PLACEHOLDER_RE.finditer(text or "")}


def fmt_placeholders(values: set[int]) -> str:
    return "none" if not values else ", ".join("{%d}" % i for i in sorted(values))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def host_sources(source: Path | None, keys_file: Path | None) -> tuple[dict[str, set[int]], int]:
    """Return key -> expected placeholders and the host key count.

    Keys starting with `_` are host metadata (`_meta` / `_plural`) and never part of
    the key whitelist.
    """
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


def validate_plural(section, host: dict[str, set[int]]) -> tuple[list[str], dict[str, int]]:
    """Validate the `_plural` section; return (errors, {hostKey: formCount})."""
    errors: list[str] = []
    counted: dict[str, int] = {}
    if not isinstance(section, dict):
        return [f"{PLURAL_SECTION} must be an object of hostKey -> {{ category: text }}"], counted

    for key, forms in section.items():
        if len(errors) >= MAX_REPORTED:
            break
        if key not in host:
            errors.append(f"{PLURAL_SECTION}: unknown key: {key}")
            continue
        if not isinstance(forms, dict):
            errors.append(f"{PLURAL_SECTION} key '{key}': value must be an object of plural categories")
            continue

        expected = host[key]
        seen: set[str] = set()
        valid_forms = 0
        for raw_category, text in forms.items():
            if len(errors) >= MAX_REPORTED:
                break
            category = str(raw_category).strip().lower()
            if category not in PLURAL_CATEGORIES:
                errors.append(f"{PLURAL_SECTION} key '{key}': unknown plural category '{raw_category}'")
                continue
            if category in seen:
                errors.append(f"{PLURAL_SECTION} key '{key}': duplicate plural category '{category}'")
                continue
            seen.add(category)
            if not isinstance(text, str):
                errors.append(
                    f"{PLURAL_SECTION} key '{key}' category '{category}': value must be a string"
                )
                continue
            if len(text) > MAX_VALUE:
                errors.append(
                    f"{PLURAL_SECTION} key '{key}' category '{category}': "
                    f"value is longer than {MAX_VALUE} characters"
                )
                continue
            if not text.strip():
                errors.append(
                    f"{PLURAL_SECTION} key '{key}' category '{category}': value must not be empty"
                )
                continue
            actual = placeholders(text)
            if expected != actual:
                errors.append(
                    f"{PLURAL_SECTION} key '{key}' category '{category}': "
                    f"expected placeholders {fmt_placeholders(expected)}, got {fmt_placeholders(actual)}"
                )
                continue
            valid_forms += 1

        if valid_forms == 0:
            errors.append(f"{PLURAL_SECTION} key '{key}': no valid plural forms")
        else:
            counted[key] = valid_forms

    return errors, counted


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
    plural_counted: dict[str, int] = {}
    plural_seen = False
    for key, value in payload.items():
        if key == PLURAL_SECTION:
            if plural_seen:
                errors.append(f"{PLURAL_SECTION}: duplicate section")
                continue
            plural_seen = True
            plural_errors, plural_counted = validate_plural(value, host)
            errors.extend(plural_errors)
            continue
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
            errors.append(
                f"key '{key}': expected placeholders {fmt_placeholders(expected)}, "
                f"got {fmt_placeholders(actual)}"
            )
            continue
        translated += 1

    if translated == 0 and not errors:
        errors.append("payload contains no translated entries")

    coverage = translated / host_count if host_count else 0.0
    plural_forms = sum(plural_counted.values())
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
                "pluralKeys": len(plural_counted),
                "pluralForms": plural_forms,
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
        plural_note = ""
        if plural_seen:
            plural_note = f", _plural: {len(plural_counted)} key(s) / {plural_forms} form(s)"
        print(
            f"{'OK' if not errors else 'FAILED'}: {translated}/{host_count} keys "
            f"({coverage:.2%} coverage){plural_note}"
        )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
