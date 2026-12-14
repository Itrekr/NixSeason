#!/usr/bin/env python3
import json
import os
import re
import runpy
import select
import struct
import sys
from pathlib import Path

# argv: script, immutable themes directory, existing Omafox Python reader.
# run_path does not execute its __main__ block. The reader uses argv[1].
read_palette = runpy.run_path(sys.argv[2])['payload']
ANSI = ('background red green yellow blue magenta cyan foreground muted '
        'bright_red bright_green bright_yellow bright_blue bright_magenta '
        'bright_cyan bright_foreground').split()

def payload():
    record = read_palette()
    name = record['theme']
    palette = record['palette']
    # The upstream Web Theme native host emits only hex values in colors.
    colors = {k:v for k,v in palette.items()
              if isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v)}
    for i, key in enumerate(ANSI):
        colors[f'color{i}'] = colors[key]
    colors['selection_background'] = colors['selection']
    colors['selection_foreground'] = colors['bright_foreground']
    return {'theme_name': name, 'bg': colors['background'],
            'fg': colors['foreground'], 'accent': colors['accent'],
            'selection_bg': colors['selection'], 'chrome': None,
            'colors': colors}

def main():
    if '--print' in sys.argv[3:]:
        print(json.dumps(payload(), indent=2))
        return
    previous = None
    # Push-only, like upstream. No network, no commands accepted from Firefox.
    # Poll the small local palette state every two seconds, sending only changes.
    # EOF on the browser pipe ends the host. This needs no daemon or theme hook.
    while True:
        try:
            data = json.dumps(payload(), sort_keys=True, separators=(',',':')).encode('utf-8')
            if data != previous:
                sys.stdout.buffer.write(struct.pack('=I', len(data)) + data)
                sys.stdout.buffer.flush()
                previous = data
        except BrokenPipeError:
            return
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'Seasonal Web Theme: {exc}', file=sys.stderr, flush=True)
        ready, _, _ = select.select([sys.stdin.fileno()], [], [], 2)
        if ready and not os.read(sys.stdin.fileno(), 65536):
            return

if __name__ == '__main__':
    main()
