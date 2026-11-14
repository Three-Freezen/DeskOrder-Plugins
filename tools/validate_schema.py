#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate registry.json and sample manifests against the JSON Schemas.

Extra manifest paths may be passed as arguments (used by build-ja-pack.ps1):
    python tools/validate_schema.py ..\\DeskOrder-Plugin-Japanese\\manifest\\plugin.json
"""
import json
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:  # pragma: no cover - CI installs it
    print("ERROR: pip install jsonschema")
    sys.exit(2)

root = Path(__file__).resolve().parents[1]
schemas = root / "schema"
manifest_schema = json.loads((schemas / "plugin.schema.json").read_text(encoding="utf-8-sig"))
registry_schema = json.loads((schemas / "registry.schema.json").read_text(encoding="utf-8-sig"))
registry = json.loads((root / "registry.json").read_text(encoding="utf-8-sig"))

errors = 0
try:
    jsonschema.validate(registry, registry_schema)
    print("ok registry.json")
except jsonschema.ValidationError as exc:
    errors += 1
    print("registry ->", exc.message)

for path in (root / "samples").glob("*/manifest/plugin.json"):
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        jsonschema.validate(manifest, manifest_schema)
        print("ok", path)
    except jsonschema.ValidationError as exc:
        errors += 1
        print("manifest", path, "->", exc.message)

for arg in sys.argv[1:]:
    path = Path(arg)
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        jsonschema.validate(manifest, manifest_schema)
        print("ok", path)
    except jsonschema.ValidationError as exc:
        errors += 1
        print("manifest", path, "->", exc.message)

print("errors:", errors)
sys.exit(1 if errors else 0)
