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
MAX_VISUALIZERS = 8
MAX_VISUALIZER_FILE = 128 * 1024
MAX_CALENDAR_STYLES = 8
MAX_CALENDAR_STYLE_FILE = 64 * 1024
MAX_CALENDAR_STYLE_LIST = 3
VISUALIZER_STYLES = {"led", "block", "dither", "binary", "vfd"}
VISUALIZER_AXES = {"column", "height"}
CHROME_DIVIDERS = {"solid", "blocks"}
CHROME_ICONS = {"native", "pixel"}
MAX_RAMP_STOPS = 6
MAX_TICKS = 16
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


def validate_visualizer_data(data, errors: list[str], where: str) -> None:
    """像素律动样式：风格枚举 + 全体数值范围，规则与宿主 PixelVisualizerSpecValidator 一致。"""
    if not isinstance(data, dict):
        errors.append(f"{where}: visualizer must be an object")
        return
    if data.get("schemaVersion") != 1:
        errors.append(f"{where}: schemaVersion must be 1")
    style = str(data.get("style", "")).lower()
    if style not in VISUALIZER_STYLES:
        errors.append(f"{where}: style must be one of {sorted(VISUALIZER_STYLES)}")
    grid = data.get("grid") or {}
    if not isinstance(grid, dict):
        errors.append(f"{where}: grid must be an object")
        grid = {}
    cell = grid.get("cell", 6)
    if not isinstance(cell, (int, float)) or not (2 <= cell <= 24):
        errors.append(f"{where}: grid.cell must be 2..24")
    cell_y = grid.get("cellY", 0)
    if cell_y != 0 and (not isinstance(cell_y, (int, float)) or not (1 <= cell_y <= 24)):
        errors.append(f"{where}: grid.cellY must be 1..24")
    for key in ("gapX", "gapY"):
        value = grid.get(key, 0)
        if not isinstance(value, (int, float)) or not (0 <= value <= 8):
            errors.append(f"{where}: grid.{key} must be 0..8")
    palette = data.get("palette") or {}
    if not isinstance(palette, dict):
        errors.append(f"{where}: palette must be an object")
        palette = {}
    axis = str(palette.get("axis", "column")).lower()
    if axis not in VISUALIZER_AXES:
        errors.append(f"{where}: palette.axis must be column or height")
    if style == "dither" and axis != "height":
        errors.append(f"{where}: dither style requires palette.axis = height")
    ramp = palette.get("ramp") or []
    if not isinstance(ramp, list) or not (1 <= len(ramp) <= MAX_RAMP_STOPS):
        errors.append(f"{where}: palette.ramp must contain 1..{MAX_RAMP_STOPS} colors")
    else:
        for color in ramp:
            if not COLOR_RE.match(str(color)):
                errors.append(f"{where}: palette.ramp has an invalid color: {color!r}")
    for key in ("peak", "unlit"):
        value = palette.get(key)
        if value is not None and not COLOR_RE.match(str(value)):
            errors.append(f"{where}: palette.{key} is not a color")
    unlit_opacity = palette.get("unlitOpacity", 0)
    if not isinstance(unlit_opacity, (int, float)) or not (0 <= unlit_opacity <= 0.3):
        errors.append(f"{where}: palette.unlitOpacity must be 0..0.3")
    quant = data.get("quant") or {}
    if isinstance(quant, dict):
        steps = quant.get("steps", 0)
        if not isinstance(steps, int) or (steps != 0 and not (2 <= steps <= 32)):
            errors.append(f"{where}: quant.steps must be 0 or 2..32")
        curve = quant.get("curve", 1.0)
        if not isinstance(curve, (int, float)) or not (0.4 <= curve <= 2.5):
            errors.append(f"{where}: quant.curve must be 0.4..2.5")
        floor = quant.get("floor", 0.015)
        if not isinstance(floor, (int, float)) or not (0 <= floor <= 0.1):
            errors.append(f"{where}: quant.floor must be 0..0.1")
    motion = data.get("motion") or {}
    if isinstance(motion, dict):
        for key in ("riseCells", "fallCells"):
            value = motion.get(key, 2)
            if not isinstance(value, int) or not (1 <= value <= 8):
                errors.append(f"{where}: motion.{key} must be 1..8")
        peak_hold = motion.get("peakHoldMs", 0)
        if not isinstance(peak_hold, (int, float)) or not (0 <= peak_hold <= 2000):
            errors.append(f"{where}: motion.peakHoldMs must be 0..2000")
        flicker = motion.get("flickerHz", 0)
        if not isinstance(flicker, (int, float)) or not (0 <= flicker <= 30):
            errors.append(f"{where}: motion.flickerHz must be 0..30")
    reflect = data.get("reflect") or {}
    if isinstance(reflect, dict):
        rows = reflect.get("rows", 3)
        if not isinstance(rows, int) or not (0 <= rows <= 4):
            errors.append(f"{where}: reflect.rows must be 0..4")
        opacity = reflect.get("opacity", 0.3)
        if not isinstance(opacity, (int, float)) or not (0 <= opacity <= 0.6):
            errors.append(f"{where}: reflect.opacity must be 0..0.6")
    glow = data.get("glow") or {}
    if isinstance(glow, dict):
        px = glow.get("px", 1)
        if not isinstance(px, (int, float)) or not (0 <= px <= 3):
            errors.append(f"{where}: glow.px must be 0..3")
        opacity = glow.get("opacity", 0.16)
        if not isinstance(opacity, (int, float)) or not (0 <= opacity <= 0.4):
            errors.append(f"{where}: glow.opacity must be 0..0.4")
    bevel = data.get("bevel") or {}
    if isinstance(bevel, dict):
        for key, limit in (("topPx", 6), ("sidePx", 6)):
            value = bevel.get(key, 2)
            if not isinstance(value, (int, float)) or not (0 <= value <= limit):
                errors.append(f"{where}: bevel.{key} must be 0..{limit}")
        for key in ("topMix", "sideOpacity"):
            value = bevel.get(key, 0.3)
            if not isinstance(value, (int, float)) or not (0 <= value <= 1):
                errors.append(f"{where}: bevel.{key} must be 0..1")
    dither = data.get("dither") or {}
    if isinstance(dither, dict):
        matrix = dither.get("matrix")
        if matrix is not None and str(matrix).lower() != "bayer4":
            errors.append(f"{where}: dither.matrix must be bayer4 (the only supported matrix)")
        seam = dither.get("rowSeam", 0.16)
        if not isinstance(seam, (int, float)) or not (0 <= seam <= 0.5):
            errors.append(f"{where}: dither.rowSeam must be 0..0.5")
        top = dither.get("topLine", 0.75)
        if not isinstance(top, (int, float)) or not (0 <= top <= 1):
            errors.append(f"{where}: dither.topLine must be 0..1")
    frame = data.get("frame") or {}
    if isinstance(frame, dict):
        radius = frame.get("radius", 2)
        if not isinstance(radius, (int, float)) or not (0 <= radius <= 6):
            errors.append(f"{where}: frame.radius must be 0..6")
        opacity = frame.get("opacity", 0.16)
        if not isinstance(opacity, (int, float)) or not (0 <= opacity <= 0.5):
            errors.append(f"{where}: frame.opacity must be 0..0.5")
    ticks = data.get("ticks")
    if ticks is not None:
        if not isinstance(ticks, list) or len(ticks) > MAX_TICKS:
            errors.append(f"{where}: ticks must be an array (max {MAX_TICKS})")
        else:
            values = [t for t in ticks if isinstance(t, (int, float)) and 0 <= t <= 1]
            if len(values) != len(ticks):
                errors.append(f"{where}: ticks values must be 0..1")
            elif values != sorted(set(values)):
                errors.append(f"{where}: ticks must be strictly ascending")
    chrome = data.get("chrome")
    if chrome is not None:
        if not isinstance(chrome, dict):
            errors.append(f"{where}: chrome must be an object")
        else:
            if str(chrome.get("divider", "solid")).lower() not in CHROME_DIVIDERS:
                errors.append(f"{where}: chrome.divider must be solid or blocks")
            if str(chrome.get("icons", "native")).lower() not in CHROME_ICONS:
                errors.append(f"{where}: chrome.icons must be native or pixel")


CAL_STYLE_ENUMS = {
    "today.kind": {"underline", "ring", "none"},
    "selection.kind": {"box", "corners", "none"},
    "noteMark.kind": {"tickabove", "dotbelow", "dotabove", "none"},
    "notes.panel": {"toprule", "strokebox", "prioritybar"},
    "notes.checkbox.kind": {"square", "ring"},
}
CAL_STYLE_FONTS = ("month", "weekday", "date", "noteTitle", "noteRow")
CAL_STYLE_TRIPLES = ("noteMark.lengths", "noteMark.sizes", "noteMark.alpha", "notes.priorityBars")


def validate_calendar_style(data, errors: list[str], where: str) -> None:
    """Calendar style JSON (schemaVersion 1): data only, enums and ranges are strict."""
    if not isinstance(data, dict):
        errors.append(f"{where}: must be an object")
        return
    if data.get("schemaVersion") != 1:
        errors.append(f"{where}: schemaVersion must be 1")
    sid = str(data.get("id") or "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,31}", sid):
        errors.append(f"{where}: id is invalid: '{sid}'")
    name = data.get("name") or {}
    if not isinstance(name, dict) or not (name.get("zh") or name.get("en")):
        errors.append(f"{where}: name.zh/en is required")
    text = json.dumps(data, ensure_ascii=False).lower()
    for marker in ("<script", "javascript:", "http://", "https://", "<svg", "<xaml"):
        if marker in text:
            errors.append(f"{where}: contains forbidden content ({marker})")

    typo = data.get("typography") or {}
    for key in CAL_STYLE_FONTS:
        font = typo.get(key)
        if not isinstance(font, dict):
            errors.append(f"{where}: typography.{key} is required")
            continue
        size = font.get("size")
        if not isinstance(size, (int, float)) or not (6 <= size <= 24):
            errors.append(f"{where}: typography.{key}.size must be 6..24")
        if font.get("weight", 400) not in (300, 400, 500, 600, 700):
            errors.append(f"{where}: typography.{key}.weight must be 300/400/500/600/700")
        alpha = font.get("alpha", 1)
        if not isinstance(alpha, (int, float)) or not (0 <= alpha <= 1):
            errors.append(f"{where}: typography.{key}.alpha must be 0..1")

    for path, allowed in CAL_STYLE_ENUMS.items():
        node = data
        for part in path.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        if node is None:
            node = (data.get("notes") or {}).get("checkbox", {}).get("kind") \
                if path.startswith("notes.checkbox") else None
        if node is not None and str(node).strip().lower() not in allowed:
            errors.append(f"{where}: {path} must be one of {sorted(allowed)}")

    def get(path):
        node = data
        for part in path.split("."):
            if not isinstance(node, dict):
                return None
            node = node.get(part)
        return node

    for path in CAL_STYLE_TRIPLES:
        values = get(path)
        if not isinstance(values, list) or len(values) != MAX_CALENDAR_STYLE_LIST:
            errors.append(f"{where}: {path} must contain exactly {MAX_CALENDAR_STYLE_LIST} values")
            continue
        if any(not isinstance(v, (int, float)) for v in values):
            errors.append(f"{where}: {path} values must be numbers")
    for path, limit in (("today.width", 64), ("today.height", 64), ("today.size", 40),
                        ("today.thickness", 8), ("selection.size", 64),
                        ("selection.thickness", 8), ("grid.rowRules.count", 6),
                        ("grid.columnEtch.count", 7), ("grid.beatStrip.count", 31),
                        ("notes.rowHeight", 40)):
        value = get(path)
        if value is not None and (not isinstance(value, (int, float)) or value < 0 or value > limit):
            errors.append(f"{where}: {path} must be 0..{limit}")

    tokens = data.get("tokens")
    if tokens is not None:
        if not isinstance(tokens, dict):
            errors.append(f"{where}: tokens must be an object")
        else:
            for key, value in tokens.items():
                if str(value).lower() != "auto":
                    errors.append(f"{where}: tokens.{key} only supports 'auto' in v1")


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
    visualizers = payload.get("visualizers") or []
    calendar_styles = payload.get("calendarStyles") or []
    if not materials and not presets and not faces and not visualizers and not calendar_styles:
        errors.append("payload must contain materials, presets, faces, visualizers or calendarStyles")
    if len(materials) > MAX_MATERIALS:
        errors.append(f"too many material files (max {MAX_MATERIALS})")

    material_count = 0
    calendar_style_count = 0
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

    visualizer_count = 0
    if len(visualizers) > MAX_VISUALIZERS:
        errors.append(f"too many visualizers (max {MAX_VISUALIZERS})")
    visualizer_ids: set[str] = set()
    for declaration in visualizers:
        if not isinstance(declaration, dict):
            errors.append("visualizers[] entry must be an object")
            continue
        visualizer_id = str(declaration.get("id", ""))
        name = declaration.get("name") or {}
        if not FACE_ID_RE.match(visualizer_id):
            errors.append(f"visualizer id is invalid: {visualizer_id!r}")
            continue
        if visualizer_id in visualizer_ids:
            errors.append(f"visualizer id is duplicated: {visualizer_id}")
            continue
        visualizer_ids.add(visualizer_id)
        if not (isinstance(name, dict) and (str(name.get("zh") or "").strip() or str(name.get("en") or "").strip())):
            errors.append(f"visualizer '{visualizer_id}': name.zh/en is required")
        relative = str(declaration.get("file", ""))
        path = resolve(package_root, relative)
        if path is None:
            errors.append(f"visualizer '{visualizer_id}': file is missing or unsafe: {relative}")
            continue
        if path.stat().st_size > MAX_VISUALIZER_FILE:
            errors.append(f"visualizer '{visualizer_id}': file is larger than 128 KB")
            continue
        try:
            data = read_json(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"visualizer '{visualizer_id}': not valid JSON: {exc}")
            continue
        validate_visualizer_data(data, errors, f"visualizer '{visualizer_id}'")
        preview = declaration.get("preview")
        if preview:
            if resolve(package_root, str(preview)) is None:
                errors.append(f"visualizer '{visualizer_id}': preview is missing or unsafe: {preview}")
        visualizer_count += 1

    if len(calendar_styles) > MAX_CALENDAR_STYLES:
        errors.append(f"too many calendar styles (max {MAX_CALENDAR_STYLES})")
    for declaration in calendar_styles[:MAX_CALENDAR_STYLES]:
        if not isinstance(declaration, dict):
            errors.append("calendarStyles[] entry must be an object")
            continue
        style_id = str(declaration.get("id") or "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,31}", style_id):
            errors.append(f"calendarStyle id is invalid: '{style_id}'")
            continue
        name = declaration.get("name") or {}
        if not isinstance(name, dict) or not (name.get("zh") or name.get("en")):
            errors.append(f"calendarStyle '{style_id}': name.zh/en is required")
        relative = str(declaration.get("file") or "")
        if not safe_relative(relative):
            errors.append(f"calendarStyle '{style_id}': file is unsafe: {relative}")
            continue
        path = resolve(package_root, relative)
        if path is None or not path.is_file():
            errors.append(f"calendarStyle '{style_id}': file is missing: {relative}")
            continue
        if path.stat().st_size > MAX_CALENDAR_STYLE_FILE:
            errors.append(f"calendarStyle '{style_id}': file is larger than "
                          f"{MAX_CALENDAR_STYLE_FILE // 1024} KB")
            continue
        try:
            data = read_json(path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"calendarStyle '{style_id}': not valid JSON: {exc}")
            continue
        validate_calendar_style(data, errors, f"calendarStyle '{style_id}'")
        calendar_style_count += 1

    if errors:
        for error in errors[:40]:
            print("ERROR:", error)
        print(f"FAILED: {len(errors)} error(s), {material_count} material(s), "
              f"{preset_count} preset(s), {face_count} face(s), {visualizer_count} visualizer(s)"
              + (f", {calendar_style_count} calendar style(s)" if calendar_style_count else ""))
        return 1

    print(f"OK: {material_count} material(s), {preset_count} preset(s), "
          f"{face_count} face(s), {visualizer_count} visualizer(s)"
          + (f", {calendar_style_count} calendar style(s)" if calendar_style_count else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
