#!/usr/bin/env python3
"""Build twice, run the ROM and check every pixel of its startup frame."""
import pathlib
import subprocess
import tempfile

from emulator import Emulator

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="jumpnbump-build-") as temporary:
        sizes = {}
        for source in ("game", "startup"):
            outputs = []
            for name in ("first", "second"):
                output = pathlib.Path(temporary) / (name + ".rom")
                subprocess.run(["v6asm", str(ROOT / ("src/" + source + ".asm")), "-c", "i8080",
                                "-o", str(output), "-l", "-g"], check=True, cwd=ROOT)
                outputs.append(output.read_bytes())
            if outputs[0] != outputs[1]:
                raise AssertionError(f"{source} ROM build is not reproducible")
            if not 0 < len(outputs[0]) <= 0x6F00:
                raise AssertionError("ROM exceeds code and resource region below runtime data")
            sizes[source] = len(outputs[0])
        with Emulator(pathlib.Path(temporary) / "first.rom") as emulator:
            result = emulator.frames(100)
            if result["sp"] != 0x7F00 or not 0x100 <= result["pc"] < 0x100 + len(outputs[0]):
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
            Image.frombytes("RGBA", (512, 256), frame["pixels"]).save(ROOT / "build/startup.png")
        print(f"PASS: reproducible ROMs {sizes}; startup PC/SP; all 131072 startup frame pixels")


if __name__ == "__main__":
    main()
