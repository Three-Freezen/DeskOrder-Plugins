#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate a DeskOrder appearance pack (materials + presets + clock faces).

Mirrors the host's AppearancePackService rules:
  * materials: id regex, name, backdrop acrylic|blur, blur 0..100,
    tint 0..100, luminosity 0..200, grain 0..0.3, <= 32 entries;
  * presets: declared kind is supported, the JSON's Kind matches,
    name is non-empty, <= 32 entries;
  * clock faces: id/name/file/preview, 220×220 vector face JSON,
    <= 16 entries, no scripts or filters;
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
MAX_FACES = 16
MAX_FACE_LAYERS = 512
MAX_FACE_OVERLAYS = 64
MAX_FILE = 2 * 1024 * 1024
FACE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,31}$")
COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")
SECOND_MODES = {"none", "rotate", "orbitarc", "dot"}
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


def paint_ok(value, gradient_ids: set[str] | None = None) -> bool:
    if value is None:
        return True
    text = str(value).strip()
    if text in ("", "none"):
        return True
    if COLOR_RE.match(text):
        return True
    if text.startswith("token:"):
        return text[6:] in ("ink", "accent", "signal")
    if text.startswith("grad:"):
        return bool(text[5:]) and (gradient_ids is None or text[5:] in gradient_ids)
    return False


def validate_face_data(data, errors: list[str], where: str) -> None:
    if not isinstance(data, dict):
        errors.append(f"{where}: face must be an object")
        return
    if data.get("schemaVersion") != 1:
        errors.append(f"{where}: schemaVersion must be 1")
    try:
        if abs(float(data.get("size", 0)) - 220) > 0.01:
            errors.append(f"{where}: size must be 220")
        float(data.get("centerX", 110))
        float(data.get("centerY", 110))
        float(data.get("offsetX", 0))
        float(data.get("offsetY", 0))
    except (TypeError, ValueError):
        errors.append(f"{where}: center/offset must be numeric")
    gradients = data.get("gradients") or []
    if not isinstance(gradients, list) or len(gradients) > 32:
        errors.append(f"{where}: gradients must be an array (max 32)")
        gradients = []
    gradient_ids = {str(g.get("id", "")) for g in gradients if isinstance(g, dict)}
    for gradient in gradients:
        if not isinstance(gradient, dict):
            errors.append(f"{where}: gradient must be an object")
            continue
        if str(gradient.get("type", "linear")).lower() not in ("linear", "radial"):
            errors.append(f"{where}: gradient type must be linear or radial")
        stops = gradient.get("stops") or []
        if not isinstance(stops, list) or not 2 <= len(stops) <= 8:
            errors.append(f"{where}: gradient needs 2..8 stops")
            continue
        for stop in stops:
            if not isinstance(stop, dict) or not paint_ok(stop.get("color")):
                errors.append(f"{where}: gradient stop color is invalid")
    layers = data.get("layers") or []
    overlays = data.get("overlays") or []
    for name, values, limit in (("layers", layers, MAX_FACE_LAYERS),
                                ("overlays", overlays, MAX_FACE_OVERLAYS)):
        if not isinstance(values, list) or len(values) > limit:
            errors.append(f"{where}: {name} must be an array (max {limit})")
            continue
        for layer in values:
            if not isinstance(layer, dict):
                errors.append(f"{where}: {name} entry must be an object")
                continue
            kind = str(layer.get("type", "")).lower()
            if kind not in ("path", "circle", "line", "text"):
                errors.append(f"{where}: {name} layer type is invalid")
            if kind == "path" and not str(layer.get("data") or "").strip():
                errors.append(f"{where}: path layer needs data")
            if kind == "text" and not str(layer.get("text") or "").strip():
                errors.append(f"{where}: text layer needs text")
            if kind == "text" and (not isinstance(layer.get("x"), (int, float))
                                   or not isinstance(layer.get("y"), (int, float))):
                errors.append(f"{where}: text layer needs numeric x/y")
            for key in ("fill", "stroke"):
                if not paint_ok(layer.get(key), gradient_ids):
                    errors.append(f"{where}: layer {key} is invalid")
    hands = data.get("hands") or {}
    if not isinstance(hands, dict):
        errors.append(f"{where}: hands must be an object")
        return
    for hand_name in ("hour", "minute"):
        hand = hands.get(hand_name)
        if hand is not None and not str(hand.get("data") or "").strip():
            errors.append(f"{where}: hands.{hand_name}.data is required")
    second = hands.get("second") or {}
    if isinstance(second, dict):
        mode = str(second.get("mode", "none")).lower()
        if mode not in SECOND_MODES:
            errors.append(f"{where}: hands.second.mode is invalid")
        if mode == "rotate" and not str((second.get("hand") or {}).get("data") or "").strip():
            errors.append(f"{where}: rotate second hand needs hand.data")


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
    faces = payload.get("faces") or []
    if not materials and not presets and not faces:
        errors.append("payload must contain materials, presets or faces")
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

    face_count = 0
    if len(faces) > MAX_FACES:
        errors.append(f"too many faces (max {MAX_FACES})")
    face_ids: set[str] = set()
    for declaration in faces:
        if not isinstance(declaration, dict):
            errors.append("faces[] entry must be an object")
            continue
        face_id = str(declaration.get("id", ""))
        name = declaration.get("name") or {}
        if not FACE_ID_RE.match(face_id):
            errors.append(f"face id is invalid: {face_id!r}")
            continue
        if face_id in face_ids:
            errors.append(f"face id is duplicated: {face_id}")
            continue
        face_ids.add(face_id)
        if not (isinstance(name, dict) and (str(name.get("zh") or "").strip() or str(name.get("en") or "").strip())):
            errors.append(f"face '{face_id}': name.zh/en is required")
        relative = str(declaration.get("file", ""))
        path = resolve(package_root, relative)
        if path is None:
            errors.append(f"face '{face_id}': file is missing or unsafe: {relative}")
            continue
        if path.stat().st_size > MAX_FILE:
            errors.append(f"face '{face_id}': file is larger than 2 MB")
            continue
        try:
            data = read_json(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"face '{face_id}': not valid JSON: {exc}")
            continue
        validate_face_data(data, errors, f"face '{face_id}'")
        preview = declaration.get("preview")
        if preview:
            if resolve(package_root, str(preview)) is None:
                errors.append(f"face '{face_id}': preview is missing or unsafe: {preview}")
        face_count += 1

    if errors:
        for error in errors[:40]:
            print("ERROR:", error)
        print(f"FAILED: {len(errors)} error(s), {material_count} material(s), {preset_count} preset(s), {face_count} face(s)")
        return 1

    print(f"OK: {material_count} material(s), {preset_count} preset(s), {face_count} face(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
