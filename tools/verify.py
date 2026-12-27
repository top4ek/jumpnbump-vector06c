#!/usr/bin/env python3
"""Build twice, run the ROM and check every pixel of its startup frame."""
import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile

from emulator import Emulator

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _generate(tree):
    (tree / "tools").mkdir(parents=True)
    for name in ("assets.py", "color_assets.py"):
        shutil.copyfile(ROOT / "tools" / name, tree / "tools" / name)
    (tree / "vendor").symlink_to(ROOT / "vendor")
    shutil.copytree(ROOT / "src", tree / "src")
    subprocess.run([sys.executable, "tools/assets.py"], cwd=tree, check=True)
    return tree / "build"


def _compare(first, second, name):
    digests = []
    for directory in (first, second):
        path = directory / name
        digests.append(hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing")
    if digests[0] != digests[1]:
        raise AssertionError(f"{name}: first={digests[0]}, second={digests[1]}")
    print(f"{digests[0]}  {name}")


def main():
    with tempfile.TemporaryDirectory(prefix="jumpnbump-build-") as temporary:
        first, second = (_generate(pathlib.Path(temporary) / run) for run in ("first", "second"))
        assets = {path.relative_to(directory) for directory in (first, second)
                  for path in directory.rglob("*") if path.is_file()}
        for name in sorted(assets):
            _compare(first, second, name)
        sizes = {}
        for source in ("game", "startup"):
            rom = source + ".rom"
            for directory in (first, second):
                subprocess.run(["v6asm", f"src/{source}.asm", "-c", "i8080",
                                "-o", str(directory / rom), "-l", "-g"], check=True, cwd=directory.parent)
            _compare(first, second, rom)
            sizes[source] = (first / rom).stat().st_size
            if not 0 < sizes[source] <= 0x6F00:
                raise AssertionError("ROM exceeds code and resource region below runtime data")
        with Emulator(first / "startup.rom") as emulator:
            result = emulator.frames(100)
            if result["sp"] != 0x7F00 or not 0x100 <= result["pc"] < 0x100 + sizes["startup"]:
                raise AssertionError(f"ROM failed to reach its own idle loop: {result}")
            frame = emulator.frame()
            if (frame["width"], frame["height"]) != (512, 256):
                raise AssertionError("Expected borderless 512x256 frame")
            # Literal expected hardware colors, independent of the assembly loop.
            bands = [bytes((224, 0, 0, 255)), bytes((0, 0, 192, 255)),
                     bytes((0, 224, 0, 255)), bytes((224, 224, 192, 255))]
            row = b"".join(color * 128 for color in bands)
            if frame["pixels"] != row * 256:
                raise AssertionError("Startup frame differs from four full-height color bands")
            from PIL import Image
            (ROOT / "build").mkdir(exist_ok=True)
            Image.frombytes("RGBA", (512, 256), frame["pixels"]).save(ROOT / "build/startup.png")
        print(f"PASS: reproducible ROMs {sizes}; startup PC/SP; all 131072 startup frame pixels")


if __name__ == "__main__":
    main()
