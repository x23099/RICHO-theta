#!/usr/bin/env python3
"""Set the G923 steering direction on ffb_follow's bump constant effect.

The 2026-12-02 bench showed that the G923 needs the FF_CONSTANT effect's
``direction`` field to be ``0x4000``. ``ffb_follow.make_bump_constant_effect``
still uses ``0``, so the bump may be silent. This patch changes only that
function and writes a ``.py.bak_bump`` backup.
"""
import re
from pathlib import Path

TARGET = Path.home() / "yopi_ws/src/oit/oit/ffb_follow.py"
FUNCTION = "def make_bump_constant_effect"

source = TARGET.read_text()
start = source.find(FUNCTION)
if start < 0:
    raise SystemExit(f"{FUNCTION} not found in {TARGET}")
end = source.find("\ndef ", start + 1)
if end < 0:
    end = len(source)
block = source[start:end]

pattern = re.compile(
    r"((?:ff|ff_module)\.Effect\(\s*"
    r"(?:ecodes|ecodes_module)\.FF_CONSTANT,\s*"
    r"[^,]+,\s*)0(\s*,)"
)
patched, count = pattern.subn(r"\g<1>0x4000\g<2>", block, count=1)
if count != 1:
    raise SystemExit(
        "FF_CONSTANT direction pattern not found in make_bump_constant_effect; "
        "paste the function before patching"
    )

TARGET.with_suffix(".py.bak_bump").write_text(source)
TARGET.write_text(source[:start] + patched + source[end:])
print("patched", TARGET)
print("backup ", TARGET.with_suffix(".py.bak_bump"))
print(patched[:500])
