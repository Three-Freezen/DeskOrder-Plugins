#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Export the host i18n key set (with expected placeholders) for CI.

The community repo does not contain the DeskOrder source, so language-pack PRs are
checked against a snapshot: tools/host-keys.json. Regenerate it whenever the host
adds/renames i18n keys.

Usage (from the DeskOrder workspace):
    python tools/export-host-keys.py --source ../DeskOrder/i18n/source.zh.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACEHOLDER_RE = re.compile(r"(?<!\{)\{(\d+)(?:[^}]*)?\}(?!\})")


def placeholders(text: str) -> list[int]:
    return sorted({int(m.group(1)) for m in PLACEHOLDER_RE.finditer(text or "")})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="host i18n/source.zh.json")
    parser.add_argument("--out", default=str(HERE / "host-keys.json"))
    args = parser.parse_args()

    source = Path(args.source)
    zh = json.loads(source.read_text(encoding="utf-8-sig"))
    en_path = source.with_name("source.en.json")
    en = json.loads(en_path.read_text(encoding="utf-8-sig")) if en_path.exists() else {}

    merged: dict[str, str] = {k: v for k, v in zh.items() if not k.startswith("_")}
    for key, value in en.items():
        if not key.startswith("_"):
            merged.setdefault(key, value)

    data = {key: placeholders(value) for key, value in sorted(merged.items())}
    Path(args.out).write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(data)} keys to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
