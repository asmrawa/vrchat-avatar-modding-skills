"""Read-only validation of Unity material plans and optional Animator observations."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sys


def asset(root, relative, extension=None):
    path = (root / relative).resolve()
    if not relative.startswith("Assets/") or not path.is_relative_to(root / "Assets"):
        raise ValueError(f"Outside project Assets: {relative}")
    if extension and path.suffix != extension:
        raise ValueError(f"Expected {extension}: {relative}")
    if not path.is_file():
        raise ValueError(f"Missing asset: {relative}")
    return path


def guid(path):
    meta = Path(str(path) + ".meta").read_text(encoding="utf-8-sig")
    match = re.search(r"^guid:\s*([0-9a-f]{32})\s*$", meta, re.M)
    if not match:
        raise ValueError(f"Missing GUID: {path.name}")
    return match[1]


def texture_ref(material, slot):
    pattern = (r"^\s*-\s*" + re.escape(slot) +
               r":\s*m_Texture:\s*\{([^}]+)\}")
    matches = re.findall(pattern, material.read_text(encoding="utf-8-sig"), re.M)
    if len(matches) != 1:
        raise ValueError(f"Expected one {slot} in {material.name}")
    fields = dict(re.findall(r"(\w+):\s*([^,\s}]+)", matches[0]))
    if fields.get("fileID", "0") == "0" or "guid" not in fields:
        raise ValueError(f"Missing texture: {material.name} {slot}")
    return fields["guid"]


def check_clip(clip, renderer, slot, material_id):
    """Accept only direct, constant material curves. Defer blends to Unity."""
    source = clip.read_text(encoding="utf-8-sig")
    curves = re.split(r"^  - serializedVersion:", source, flags=re.M)
    refs = []
    for curve in curves:
        attr = re.search(r"^    attribute: m_Materials\.Array\.data\[(\d+)\]\s*$", curve, re.M)
        path = re.search(r"^    path: (.*)$", curve, re.M)
        if attr and int(attr[1]) == slot and path and path[1].strip() == renderer:
            keys = re.findall(r"^      value: \{([^}]+)\}", curve, re.M)
            refs.append(keys)
    if len(refs) != 1 or not refs[0]:
        raise ValueError(f"Expected one material curve for {renderer}[{slot}] in {clip.name}")
    return all(f"guid: {material_id}" in key and "fileID: 2100000," in key for key in refs[0])


def require_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty string")
    return value


def validate(root, plans, observations=None):
    if not isinstance(plans, list) or not plans:
        raise ValueError("Supply a nonempty list of scene plans")
    expected = {}
    files = {}
    owners = defaultdict(set)
    hashes = {}
    errors = []
    for plan in plans:
        scene = require_text(plan["scene"])
        asset(root, scene, ".unity")
        avatar = require_text(plan["avatar"])
        renderer = require_text(plan["renderer"])
        slot = plan["slot"]
        if type(slot) is not int or slot < 0:
            raise ValueError("Invalid renderer slot")
        key = (scene, avatar, renderer, slot)
        if key in expected:
            raise ValueError(f"Duplicate target: {key}")
        axes = plan["axes"]
        if not isinstance(axes, list) or not axes or len(set(axes)) != len(axes):
            raise ValueError("Expected unique Boolean axes")
        for axis in axes:
            require_text(axis)
        states = plan["states"]
        if not isinstance(states, dict) or len(states) != 2 ** len(axes):
            raise ValueError(f"Incomplete Boolean matrix: {key}")
        combinations = {"".join(bits) for bits in product("01", repeat=len(axes))}
        if set(states) != combinations or plan["default"] not in states:
            raise ValueError(f"Invalid states or default: {key}")
        controller = None
        if "controller" in plan:
            controller = asset(root, plan["controller"], ".controller").read_text(encoding="utf-8-sig")
        bindings = {}
        expected[key] = (plan["default"], bindings)
        for bits, row in states.items():
            mat = asset(root, row["material"], ".mat")
            mat_id = guid(mat)
            owners[mat_id].add(scene)
            if controller is not None or "clip" in row:
                clip = asset(root, row["clip"], ".anim")
                if not check_clip(clip, renderer, slot, mat_id):
                    errors.append(f"{scene} {bits}: wrong material in {clip.name}")
                if controller is not None and f"m_Motion: {{fileID: 7400000, guid: {guid(clip)}," not in controller:
                    errors.append(f"{scene} {bits}: {clip.name} missing from controller")
            textures = row["textures"]
            if not isinstance(textures, dict) or not textures:
                raise ValueError("Supply one or more texture properties")
            binding = {"material": mat_id, "textures": {}}
            for prop, filename in textures.items():
                path = asset(root, filename)
                tex_id = guid(path)
                binding["textures"][prop] = tex_id
                if texture_ref(mat, prop) != tex_id:
                    errors.append(f"{scene} {bits}: {mat.name} {prop} GUID mismatch")
                if path not in hashes:
                    hashes[path] = sha256(path.read_bytes()).hexdigest()
                if prop in row.get("sha256", {}) and hashes[path] != row["sha256"][prop]:
                    errors.append(f"{scene} {bits}: {prop} content changed")
                for identifier, source in ((tex_id, filename), (mat_id, row["material"])):
                    if files.setdefault(identifier, source) != source:
                        raise ValueError(f"Conflicting paths for GUID {identifier}")
            if not set(row.get("sha256", {})).issubset(textures):
                raise ValueError("Unknown texture property in sha256")
            bindings[bits] = binding

    if observations is not None:
        if not isinstance(observations, list):
            raise ValueError("Observations must be an ordered list")
        visits = defaultdict(list)
        for sample in observations:
            key = (sample["scene"], sample["avatar"], sample["renderer"], sample["slot"])
            if type(sample["slot"]) is not int or key not in expected:
                raise ValueError(f"Unknown target: {key}")
            bits = sample["state"]
            correct = expected[key][1][bits]
            visits[key].append(bits)
            if any(sample[field] != correct[field] for field in correct):
                errors.append(f"{key} {bits}: sampled material or texture mismatch")
        for key, (default, bindings) in expected.items():
            path = visits[key]
            if set(path) != set(bindings):
                errors.append(f"{key}: missing runtime states")
            if not path or path[0] != default or path[-1] != default:
                errors.append(f"{key}: expected default at start and return")

    return {"evidence": "disk + supplied observations" if observations is not None else "disk only",
            "targets": len(expected), "states": sum(len(item[1]) for item in expected.values()),
            "shared_materials": {files[g]: sorted(v) for g, v in owners.items() if len(v) > 1},
            "sha256": {p.relative_to(root).as_posix(): h for p, h in hashes.items()},
            "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--observed", type=Path)
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        samples = None
        if args.observed:
            samples = json.loads(args.observed.read_text(encoding="utf-8-sig"))
            if not isinstance(samples, list):
                raise ValueError("Expected observations array")
        result = validate(args.project.resolve(), plan, samples)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result["errors"] else 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
