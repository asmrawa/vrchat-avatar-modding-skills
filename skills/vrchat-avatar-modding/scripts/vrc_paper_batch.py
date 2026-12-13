"""Check or export independent paper-avatar states from approved RGBA renders."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops, ImageDraw


def key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w-]+", value):
        raise ValueError(f"invalid ID {value!r}")
    return value


def read(path, size=None, mode="RGBA"):
    with Image.open(path) as im:
        if im.format != "PNG" or im.mode != mode or im.is_animated or (size and size != im.size):
            raise ValueError(f"expected static {mode} PNG {size or ''}: {path.name}")
        if mode == "RGBA" and im.getchannel("A").getbbox() is None:
            raise ValueError(f"empty render: {path.name}")
        return im.copy()


def mask(root, spec, size):
    if isinstance(spec, str):
        result = read(root / spec, size, "L")
        if sum(result.histogram()[1:255]):
            raise ValueError("mask must be binary (0/255)")
    else:
        result = Image.new("L", size)
        for x, y, right, bottom in spec:
            if not (0 <= x < right <= size[0] and 0 <= y < bottom <= size[1]):
                raise ValueError("rectangle outside canvas")
            ImageDraw.Draw(result).rectangle((x, y, right-1, bottom-1), fill=255)
    if not result.getbbox():
        raise ValueError("empty mask")
    return result


def changes(a, b):
    # Ignore only hidden RGB when both pixels have zero alpha. Never flatten antialiasing.
    r, g, blue, alpha = ImageChops.difference(a, b).split()
    rgb = ImageChops.lighter(ImageChops.lighter(r, g), blue)
    visible = ImageChops.lighter(a.getchannel("A"), b.getchannel("A"))
    return ImageChops.lighter(alpha, ImageChops.darker(rgb, visible)).point([0] + [255]*255)


def reject(diff, reason):
    if diff.getbbox():
        raise ValueError(f"{reason}: {diff.histogram()[255]} px, bbox={diff.getbbox()}")


def fingerprint(im):
    visible = im.getchannel("A").point([0] + [255]*255)
    clean = Image.new("RGBA", im.size)
    clean.paste(im, mask=visible)
    return hashlib.sha256(clean.tobytes()).hexdigest()


def process(root, job, dest, rows):
    states, masters = job["states"], job["masters"]
    if not states or not masters or job["base"] not in states:
        raise ValueError("expected states, base and masters")
    names = [f"{key(m)}_{key(s)}.png".casefold() for m in masters for s in states]
    if len(names) != len(set(names)):
        raise ValueError("colliding output names")
    original = read(root / states[job["base"]])
    size = original.size
    protected = mask(root, job["protect"], size)
    allowed = mask(root, job["allow"], size)
    seen = {}
    for state, path in states.items():
        try:
            reference = read(root / path, size)
            delta = changes(original, reference)
            reject(ImageChops.subtract(delta, allowed), "reference change outside allowed region")
            if state != job["base"] and not delta.getbbox():
                raise ValueError("state identical to base")
        except (OSError, ValueError, TypeError) as exc:
            rows.append(dict(job=job["id"], state=state, error=str(exc)))
            continue
        for name, source in masters.items():
            filename = f"{name}_{state}.png"
            row = dict(job=job["id"], file=filename)
            rows.append(row)
            try:
                master = read(root / source, size)
                collision = ImageChops.darker(changes(master, original), delta)
                reject(collision, "state overlaps new artwork, supply a separate master")
                result = master.copy()
                result.paste(reference, mask=delta)
                reject(ImageChops.darker(changes(result, reference), protected), "protected pixels")
                digest = fingerprint(result)
                if digest in seen:
                    raise ValueError(f"duplicate of {seen[digest]}")
                seen[digest] = filename
                if dest is None:
                    target = root / job["existing"] / filename
                    reject(changes(result, read(target, size)), "existing render mismatch")
                else:
                    target = dest / job["id"] / filename
                    target.parent.mkdir(exist_ok=True)
                    with target.open("xb") as stream:
                        result.save(stream, format="PNG")
                    reject(changes(result, read(target, size)), "PNG readback mismatch")
                row.update(sha256=hashlib.sha256(target.read_bytes()).hexdigest(), size=size)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                row["error"] = str(exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--export", type=Path, help="new directory, otherwise check existing PNGs only")
    args = parser.parse_args()
    rows = []
    try:
        jobs = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        ids = [key(job["id"]).casefold() for job in jobs]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("empty plan or duplicate job IDs")
        if args.export:
            args.export.mkdir(parents=True, exist_ok=False)
        for job in jobs:
            try:
                process(args.plan.parent, job, args.export, rows)
            except (OSError, KeyError, TypeError, ValueError) as exc:
                rows.append(dict(job=job["id"], error=str(exc)))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    errors = sum("error" in row for row in rows)
    print(json.dumps(dict(passed=len(rows)-errors, errors=errors, rows=rows), ensure_ascii=False, indent=2))
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
