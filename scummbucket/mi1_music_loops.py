"""Where the game jumps back in each looping MI1 music piece (DOS VGA floppy).

Derived from the game files with ``mi1_music`` (``MidiParser_RO`` for Roland MT-32 and
``convertADResource`` for AdLib): an RO stream loops to its first tick, an AdLib track to its
160-tick lead-in. Each entry is checked against the rendition's SHA-256, so it applies only to the
same bytes. ENGINE-SOURCE BACKED; checked against the native renders (151: loop period 22.445 s
by self-correlation against 22.446 s here; 101: renderer jump at 22.741 s against 22.762 s here).
Seconds only; no game data.
"""

# sound -> hardware -> (loop start s, loop end s, rendition sha256)
LOOPS = {
    100: {
        "adlib": (0.206, 29.881, "a6cdc0aeadb6f3dabc6faff3f7ebbd58d0244d83a2d7f0023daeb329be0b2604"),
    },
    101: {
        "adlib": (0.221, 22.762, "ace46af88c731d1f10276d588a4a90dd447ddacecb46f269f4824da45d33b7f8"),
    },
    103: {
        "adlib": (0.203, 56.279, "9b0aaaa61b4985d9e335c3401e646cab921ef99f672d09bd1280bb224d4a2dc9"),
    },
    108: {
        "adlib": (0.321, 23.415, "8e0ba02808cc22591d841f24ae2ecf714466c0fc7ebd45ff195698178cda60d0"),
    },
    109: {
        "adlib": (0.183, 39.736, "698478522277e307301349f8d421d4b8c40dd48081b0b5c39f1a9d384b4a8cfe"),
    },
    111: {
        "adlib": (0.19, 25.787, "f9b7d628fb5c76cdae658f1edc84b8c999a5fac60b85995bd919d6dd06ef4c2b"),
    },
    112: {
        "adlib": (0.21, 30.476, "4a6c90e8f43843a5d60f7d84a06d34dd05a371a4fc298a682bd1ae82cf8575e7"),
    },
    113: {
        "adlib": (0.219, 23.839, "94137966e24cf48fce6ea623731a7aa5a035212edf212ff49b9c84d8e5beb8c5"),
    },
    114: {
        "adlib": (0.183, 39.72, "73b008a17f9226911ccc3f4a6188b9e1dd232cc5a88b91d5cc14011b5a07d63a"),
    },
    115: {
        "adlib": (0.3, 29.146, "2962192ee36dff09d5f4d4ec4731ef6638d5a26faeb142b7a24109e64e9d6cfd"),
    },
    116: {
        "adlib": (0.262, 25.389, "83711588d8dc57affc518aad5499b1e1812fdeff3b4c3cf6a4441860b36b52f1"),
    },
    118: {
        "adlib": (0.305, 44.179, "42ac1d70273aa742273b479f3537f9e3ad0085def2606a098e91660484d9ef75"),
    },
    150: {
        "mt32": (0.0, 29.454, "8eee86fa2b234c6cb2e7bf2f3eafc1fa6dfa8f27bb9b8a01707b1499c541e357"),
    },
    151: {
        "mt32": (0.0, 22.446, "d053e28d0ed197e8fdfd7b55c14f95a64ac673d372e0b9546b5d283e19c29798"),
    },
    153: {
        "mt32": (0.0, 56.6, "2824e5c16d8667c0ac4d29651769e1b6a43f2a4ef51fb9bba10b56ecc9776b38"),
    },
    158: {
        "mt32": (0.0, 22.433, "649218b64a26e5005d426328fd782fd870fe48f5336b09a7fb215495472bb601"),
    },
    159: {
        "mt32": (0.0, 39.875, "c6b0f0e587085fd99f7a6f1f34fb9ee97baf9abe65448720f52e3a902301c53b"),
    },
    161: {
        "mt32": (0.0, 25.442, "53a9e564ba33432cddd991020210cc4e26fc1a743163e93f305fcc69ce598370"),
    },
    162: {
        "mt32": (0.0, 60.617, "817b70d21a9fa47e84b60f937dc1361f7b488a4e79aeeec52bbe5c81919f7ffc"),
    },
    163: {
        "mt32": (0.0, 44.758, "3ba7c828b86cddb1f1b72b96334ef6a0d64be39b906c50b8fc7afa2797514f84"),
    },
    164: {
        "mt32": (0.0, 41.9, "16c7d5cc60ee2f2d64046fc294e22cea5405615752e7f646eb9566bf8613f6a1"),
    },
    165: {
        "mt32": (0.0, 28.625, "ae2d223301e602de2373565c977633e8bf850e2011ca4f89d1b90a24af4f1aed"),
    },
    166: {
        "mt32": (0.0, 50.608, "b626919de5d2e279a7b838dd103feb681f5fd0cacffe660541e2f0d471aacaae"),
    },
    168: {
        "mt32": (0.0, 42.804, "c6b8b887cf54ff56badfc3e5f75000fc38f4cbb1952d2ca102ba217e1d0e4db2"),
    },
}


def loop_for(sound, hardware, rendition_sha256):
    """(start s, end s) when this exact rendition loops in the game, else ``None``."""
    entry = LOOPS.get(sound, {}).get(hardware)
    if entry is None or entry[2] != rendition_sha256:
        return None
    return entry[0], entry[1]
