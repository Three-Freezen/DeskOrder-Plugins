#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a DeskOrder appearance pack (materials + presets).

Mirrors the host's AppearancePackService rules:
  * materials: id regex, name, backdrop acrylic|blur, blur 0..100,
    tint 0..100, luminosity 0..200, grain 0..0.3, <= 32 entries;
  * presets: declared kind is supported, the JSON's Kind matches,
    name is non-empty, <= 32 entries;
  * every payload path stays inside the package.

Usage:
    python tools/validate_appearance.py samples/appearance-aurora/manifest/plugin.json

Exit code 0 = OK, 1 = errors.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MATERIAL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,31}$")
MAX_MATERIALS = 32
MAX_PRESETS = 32
MAX_FILE = 2 * 1024 * 1024
KIND_NAMES = {
    "zone": 0,
    "clock": 1,
    "calendar": 2,
    "sticky": 3,
    "panel": 5,
    "dock": 9,
}
MEDIA_KINDS = {7, 8}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def safe_relative(value: str) -> bool:
    if not value or len(value) > 240 or value.startswith(("/", "\\")):
        return False
    if ":" in value:
        return False
    parts = re.split(r"[/\\]", value)
    return all(part not in ("", ".", "..") for part in parts)


def resolve(root: Path, relative: str) -> Path | None:
    if not safe_relative(relative):
        return None
    target = (root / relative.replace("\\", "/")).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


def validate_material(item: dict, errors: list[str]) -> None:
    mid = str(item.get("id", ""))
    if not MATERIAL_ID_RE.match(mid):
        errors.append(f"material id is invalid: {mid!r}")
        return
    name = item.get("name") or {}
    if not (isinstance(name, dict) and (str(name.get("zh") or "").strip() or str(name.get("en") or "").strip())):
        errors.append(f"material '{mid}': name.zh/en is required")
    if str(item.get("backdrop", "")).lower() not in ("acrylic", "blur"):
        errors.append(f"material '{mid}': backdrop must be acrylic or blur")
    for key, limit in (("blur", 60), ("tint", 100), ("luminosity", 150)):
        value = item.get(key)
        if not isinstance(value, int) or not (0 <= value <= limit):
            errors.append(f"material '{mid}': {key} must be 0..{limit}")
    grain = item.get("grain", 0)
    if not isinstance(grain, (int, float)) or not (0 <= grain <= 0.3):
        errors.append(f"material '{mid}': grain must be 0..0.3")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", help="path to manifest/plugin.json")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    package_root = manifest_path.parent.parent
    errors: list[str] = []
    try:
        manifest = read_json(manifest_path)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot read {manifest_path}: {exc}")
        return 1

    if manifest.get("kind") != "appearance":
        errors.append("kind must be appearance")
    payload = manifest.get("payload") or {}
    materials = payload.get("materials") or []
    presets = payload.get("presets") or []
    if not materials and not presets:
        errors.append("payload must contain materials or presets")
    if len(materials) > MAX_MATERIALS:
        errors.append(f"too many material files (max {MAX_MATERIALS})")

    material_count = 0
    for relative in materials:
        path = resolve(package_root, str(relative))
        if path is None:
            errors.append(f"material file is missing or unsafe: {relative}")
            continue
        if path.stat().st_size > MAX_FILE:
            errors.append(f"material file is larger than 2 MB: {relative}")
            continue
        try:
            data = read_json(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"material file is not valid JSON: {relative}: {exc}")
            continue
        entries = data if isinstance(data, list) else data.get("materials") if isinstance(data, dict) else None
        if not isinstance(entries, list):
            errors.append(f"material file must be an array or an object with materials[]: {relative}")
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                errors.append(f"material entry must be an object: {relative}")
                continue
            material_count += 1
            validate_material(entry, errors)

    preset_count = 0
    if len(presets) > MAX_PRESETS:
        errors.append(f"too many presets (max {MAX_PRESETS})")
    for declaration in presets:
        if not isinstance(declaration, dict):
            errors.append("presets[] entry must be an object")
            continue
        declared = str(declaration.get("kind", ""))
        relative = str(declaration.get("file", ""))
        path = resolve(package_root, relative)
        if path is None:
            errors.append(f"preset file is missing or unsafe: {relative}")
            continue
        if path.stat().st_size > MAX_FILE:
            errors.append(f"preset file is larger than 2 MB: {relative}")
            continue
        try:
            preset = read_json(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"preset is not valid JSON: {relative}: {exc}")
            continue
        if not str(preset.get("Name") or "").strip():
            errors.append(f"preset name is required: {relative}")
        if declared == "media":
            if preset.get("Kind") not in MEDIA_KINDS:
                errors.append(f"preset kind is {preset.get('Kind')}, expected media (7/8): {relative}")
        elif declared in KIND_NAMES:
            expected = KIND_NAMES[declared]
            if preset.get("Kind") != expected:
                errors.append(
                    f"preset kind is {preset.get('Kind')}, expected {expected} ({declared}): {relative}"
                )
        else:
            errors.append(f"presets[].kind is not supported: {declared}")
        preset_count += 1

    if errors:
        for error in errors[:40]:
            print("ERROR:", error)
        print(f"FAILED: {len(errors)} error(s), {material_count} material(s), {preset_count} preset(s)")
        return 1

    print(f"OK: {material_count} material(s), {preset_count} preset(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
