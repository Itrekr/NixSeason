#!/usr/bin/env python3
"""Managed, reversible rounded-corner override for Omarchy's looknfeel.lua."""
from pathlib import Path
import sys

LOOK = Path.home() / '.config/hypr/looknfeel.lua'
BEGIN = '-- BEGIN omarchy-seasonal rounded corners (managed)'
END = '-- END omarchy-seasonal rounded corners (managed)'
BLOCK = f"""
{BEGIN}
hl.config({{ decoration = {{ rounding = 8 }} }})
{END}
"""


def apply():
    if not LOOK.is_file():
        print(f'WARNING: {LOOK} does not exist; rounded corners not installed', file=sys.stderr)
        return
    current = LOOK.read_text()
    if BEGIN in current:
        return
    # Avoid corrupting an unrecognised config layout or inserting a missing global.
    if 'hl.config(' not in current:
        print(f'WARNING: {LOOK} has no hl.config(); rounded corners not installed', file=sys.stderr)
        return
    LOOK.write_text(current.rstrip() + chr(10) + BLOCK)
    print('Enabled 8px window corner rounding in', LOOK)


def remove():
    if not LOOK.is_file():
        return
    current = LOOK.read_text()
    if BEGIN not in current:
        return
    before, rest = current.split(BEGIN, 1)
    if END not in rest:
        print('WARNING: rounding block was edited; leaving file intact', file=sys.stderr)
        return
    after = rest.split(END, 1)[1]
    LOOK.write_text(before.rstrip() + after)
    print('Removed managed rounding block from', LOOK)

if __name__ == '__main__':
    {'install': apply, 'uninstall': remove}[sys.argv[1]]()
