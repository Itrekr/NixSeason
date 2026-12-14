#!/usr/bin/env python3
import json, os, re, select, struct, sys, tomllib
from pathlib import Path

THEMES = Path(sys.argv[1])
STATE = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'seasonal-nixos/current-theme.json'
KEYS = ('mode accent selection muted background dark_background darker_background lighter_background '
        'foreground dark_foreground light_foreground bright_foreground red yellow orange green cyan blue magenta brown '
        'bright_red bright_yellow bright_green bright_cyan bright_blue bright_magenta').split()

def mix(color, target, percent):
    a,b=bytes.fromhex(color[1:]),bytes.fromhex(target[1:])
    return '#'+''.join(f'{(x*(100-percent)+y*percent)//100:02x}' for x,y in zip(a,b))

def payload():
    current=json.loads(STATE.read_text())
    name=current['theme']
    if not re.fullmatch(r'seasonal-(spring|summer|autumn|winter)-(dawn|day|dusk|night)',name):
        raise ValueError('Unexpected seasonal theme name')
    data=tomllib.loads((THEMES/name/'colors.toml').read_text())
    for color in ('red','yellow','green','cyan','blue','magenta'):
        key='bright_'+color
        if key not in data:
            dark=data['mode']=='dark'
            data[key]=mix(data[color], '#ffffff' if dark else '#000000', 18 if dark else 8)
    # No extra TOML keys: Omafox rejects unexpected palette values.
    palette={key:data[key] for key in KEYS}
    if palette['mode'] not in ('light','dark') or not all(re.fullmatch(r'#[0-9a-fA-F]{6}',v) for k,v in palette.items() if k!='mode'):
        raise ValueError('Invalid seasonal palette')
    return {'protocol':'omafox','version':1,'action':'theme-set','theme':name,'palette':palette}

def main():
    if '--print' in sys.argv[2:]:
        print(json.dumps(payload(),indent=2)); return
    previous=None
    # The signed extension connects via native messaging and expects unsolicited
    # theme-set messages. Check local state every two seconds, only send changes.
    # EOF on Firefox's pipe ends this process. No network or daemon.
    while True:
        try:
            data=json.dumps(payload(),separators=(',',':')).encode('utf-8')
            if data!=previous:
                sys.stdout.buffer.write(struct.pack('=I',len(data))+data)
                sys.stdout.buffer.flush(); previous=data
        except (FileNotFoundError,ValueError,KeyError,OSError) as exc:
            if isinstance(exc,BrokenPipeError): return
            print(f'Omafox seasonal host: {exc}',file=sys.stderr)
        ready,_,_=select.select([sys.stdin.fileno()],[],[],2)
        if ready and not os.read(sys.stdin.fileno(),65536): return

if __name__=='__main__': main()
