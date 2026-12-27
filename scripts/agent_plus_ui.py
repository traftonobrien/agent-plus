"""Read-only interface checks. Never fetch, run, or print profile targets."""
import argparse
import re
import sys
from pathlib import Path

LINK = re.compile(r"- \[[^\[\]]+\]\(<\.\./([^<>\[\]]+)>\)(?: [^<>\[\]]*)?")


def regular(root: Path, name: str) -> Path:
    path = root
    for part in name.split("/"):
        if part in ("", ".", "..") or any(c in part for c in "\\:#?%"):
            raise ValueError
        path /= part
        if path.is_symlink():
            raise ValueError
    if not path.is_file():
        raise ValueError
    return path


def check_profile(root: Path) -> int:
    if not root.is_dir() or root.is_symlink():
        raise ValueError
    folder = root / ".agent-plus"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ValueError
    profile = folder / "UI.md"
    if not profile.is_symlink() and not profile.exists():
        print("UI_NO_PROFILE use local instructions and existing components")
        return 0
    source = regular(root, ".agent-plus/UI.md")
    if source.stat().st_size > 32768:
        raise ValueError
    count = 0
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        if "://" in line or "\x00" in line:
            print(f"UI_INVALID line={number} expected local reference", file=sys.stderr)
            return 1
        match = LINK.fullmatch(line)
        if not match:
            if line.startswith("-") or any(c in line for c in "[]<>"):
                print(f"UI_INVALID line={number} expected local reference", file=sys.stderr)
                return 1
            continue
        try:
            regular(root, match[1])
        except (OSError, ValueError):
            print(f"UI_INVALID line={number} check local file", file=sys.stderr)
            return 1
        count += 1
    if not count:
        raise ValueError
    print(f"UI_REFERENCES_OK count={count} links only")
    return 0


def compare(before: Path, after: Path) -> int:
    try:
        from PIL import Image, ImageChops
    except ImportError:
        print("UI_UNTESTED comparison requires Pillow", file=sys.stderr)
        return 2
    if before.samefile(after):
        raise ValueError

    def pixels(path: Path):
        if path.is_symlink() or not path.is_file():
            raise ValueError
        with Image.open(path, formats=["PNG"]) as image:
            if image.n_frames != 1 or image.width * image.height > 20000000:
                raise ValueError
            if image.mode == "RGBA":
                image.load()
                return image
            return image.convert("RGBA")

    try:
        a, b = pixels(before), pixels(after)
    except Image.DecompressionBombError as exc:
        raise ValueError from exc
    if a.size != b.size:
        print("UI_DIFFERENT dimensions")
        return 1
    changed = 0
    left, top, right, bottom = a.width, a.height, 0, 0
    tile = 512
    for y in range(0, a.height, tile):
        for x in range(0, a.width, tile):
            box = (x, y, min(x + tile, a.width), min(y + tile, a.height))
            diff = ImageChops.difference(a.crop(box), b.crop(box))
            # Include RGB differences even under zero alpha.
            try:
                region = diff.getbbox(alpha_only=False)
            except TypeError:  # Older Pillow only checks alpha. Use the merged mask below.
                region = None
            else:
                if not region:
                    continue
                if region != (0, 0, diff.width, diff.height):
                    diff = diff.crop(region)
            red, green, blue, alpha = diff.split()
            mask = ImageChops.lighter(
                ImageChops.lighter(red, green), ImageChops.lighter(blue, alpha)
            )
            region = region or mask.getbbox()
            if region:
                changed += mask.width * mask.height - mask.histogram()[0]
                left, top = min(left, x + region[0]), min(top, y + region[1])
                right, bottom = max(right, x + region[2]), max(bottom, y + region[3])
    if changed:
        bounds = (left, top, right, bottom)
        print(f"UI_DIFFERENT pixels={changed} bounds={bounds}")
        return 1
    print("UI_IDENTICAL pixels only")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--target", type=Path, action="append")
    group.add_argument("--compare", nargs=2, type=Path, action="append")
    args = parser.parse_args()
    if len(args.target or args.compare) != 1:
        parser.error("choose one project or one image pair")
    try:
        return check_profile(args.target[0]) if args.target else compare(*args.compare[0])
    except (OSError, ValueError, SyntaxError, OverflowError):
        print("UI_INVALID check project, profile or PNG inputs", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
