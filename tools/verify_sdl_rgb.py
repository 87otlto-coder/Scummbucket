"""Compare indexed captures with 1x SDL software RGB565 presentation."""

import argparse
from collections import Counter
import ctypes as ct
import json
import os
from pathlib import Path


def verify(capture, dll):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    search = os.add_dll_directory(str(dll.parent))
    sdl = ct.CDLL(str(dll))
    integer, word, pointer = ct.c_int, ct.c_uint32, ct.c_void_p

    def bind(name, result, *params):
        method = getattr(sdl, name)
        method.restype, method.argtypes = result, params
        return method

    def check(result):
        if not result:
            return
        error = bind("SDL_GetError", ct.c_char_p)()
        raise ValueError(error.decode(errors="replace"))

    check(bind("SDL_Init", integer, word)(32))
    try:
        window = bind("SDL_CreateWindow", pointer, ct.c_char_p, integer, integer,
                      integer, integer, word)(b"Indexed capture verification", 0, 0, 320, 200, 8)
        renderer = bind("SDL_CreateRenderer", pointer, pointer, integer, word)(window, -1, 1) if window else None
        enum = bind("SDL_MasksToPixelFormatEnum", word, integer, word, word, word, word)
        rgb565 = enum(16, 0xF800, 0x07E0, 0x001F, 0)
        rgb24 = enum(24, 0xFF, 0xFF00, 0xFF0000, 0)
        texture = (bind("SDL_CreateTexture", pointer, pointer, word, integer, integer, integer)(
            renderer, rgb565, 1, 320, 200) if renderer else None)
        if not texture:
            check(-1)

        upload = bind("SDL_UpdateTexture", integer, pointer, pointer, pointer, integer)
        copy = bind("SDL_RenderCopy", integer, pointer, pointer, pointer, pointer)
        read = bind("SDL_RenderReadPixels", integer, pointer, pointer, word, pointer, integer)
        counts = Counter(frames=0, exact_frames=0, mismatched_pixels=0)
        differences = []
        lags = []
        if (capture / "presents.tsv").exists():
            raise ValueError("Capture uses independent presentation numbering")
        for engine in sorted(capture.glob("engine-*.bin"), key=lambda p: int(p.stem.split("-")[1])):
            header, _, payload = engine.read_bytes().partition(b"DATA\n")
            magic, sequence, time, _, _, _, depth, *_ = header.splitlines()[0].split()
            present = engine.with_name(engine.name.replace("engine-", "present-"))
            header, _, actual = present.read_bytes().partition(b"\n")
            tag, present_id, present_time, width, height, renderer_name = header.split()
            if (magic != b"R23E1" or tag != b"R23D1" or sequence != present_id
                    or renderer_name != b"software" or (width, height) != (b"320", b"200")
                    or len(actual) != 192000 or int(present_time) < int(time)):
                raise ValueError(f"Unsupported presentation pair {engine.name}")
            lags.append(int(present_time) - int(time))
            palette = payload[2304:3072]
            start = 3072 + 2 * 320 * 144 + int(depth) * 40 * 144
            indices = payload[start:start + 64000]
            if len(indices) != 64000:
                raise ValueError(f"Truncated indexed surface {engine.name}")
            words = [(r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)
                     for r, g, b in zip(palette[::3], palette[1::3], palette[2::3])]
            source = (ct.c_uint16 * 64000)(*(words[index] for index in indices))
            destination = (ct.c_ubyte * 192000)()
            check(upload(texture, None, source, 640))
            check(copy(renderer, texture, None, None))
            check(read(renderer, None, rgb24, destination, 960))
            predicted = bytes(destination)
            different = [i for i in range(64000) if predicted[i*3:i*3+3] != actual[i*3:i*3+3]]
            counts.update(frames=1, exact_frames=not different, mismatched_pixels=len(different))
            if different:
                x, y = zip(*(divmod(i, 320)[::-1] for i in different))
                differences.append({"frame": engine.name, "pixels": len(different),
                                    "bounds": [min(x), min(y), max(x), max(y)]})
        if not lags:
            raise ValueError("No indexed capture pairs")
        return {"summary": dict(counts), "pair_lag_ms": [min(lags), max(lags)], "differences": differences}
    finally:
        sdl.SDL_Quit()
        search.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--sdl-dll", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = verify(args.capture, args.sdl_dll.resolve())
    except (OSError, ValueError) as exc:
        parser.exit(2, f"RGB presentation audit failed: {exc}\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(2 if report["differences"] else 0)
