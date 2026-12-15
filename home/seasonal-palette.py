import configparser
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import stat
import shutil
import struct
import tempfile
from functools import lru_cache
import sys
import tomllib

runtime, themes, action = sys.argv[1:4]
sys.path.insert(0, runtime)
from astro import get_ambient

state = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'seasonal-nixos'
config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
state.mkdir(parents=True, exist_ok=True, mode=0o700)

def write(name, value):
    p = state/name
    if p.exists() and p.read_text() == value:
        return
    temp = p.with_suffix(p.suffix+'.tmp')
    temp.write_text(value)
    temp.replace(p)

def ini(source, target, section, values):
    import io
    parser = configparser.ConfigParser(interpolation=None, delimiters=('=',), strict=False)
    parser.read(config/source)
    if section == 'foot':
        # Foot has two native palettes; both contain the current seasonal colours.
        # Choose the initial mode explicitly so its terminal mode also matches.
        parser.remove_section('colors')
        if not parser.has_section('main'):
            parser.add_section('main')
        parser['main']['initial-color-theme'] = data['mode']
        sections = ('colors-dark', 'colors-light')
    else:
        sections = (section,)
    for section in sections:
        if not parser.has_section(section):
            parser.add_section(section)
        for key, value in values.items():
            parser[section][key] = value
    out = io.StringIO()
    parser.write(out, space_around_delimiters=False)
    write(target, out.getvalue())

def rgb(hexcode):
    return ', '.join(str(int(hexcode[i:i+2],16)) for i in (0,2,4))

def recolor_xcursor(raw, accent, background):
    if raw[:4] != b'Xcur' or len(raw) < 16:
        raise ValueError('Not an XCursor file')
    header, version, count = struct.unpack_from('<III', raw, 4)
    if header < 16 or header + count*12 > len(raw):
        raise ValueError('Invalid XCursor header')
    result = bytearray(raw)
    # XCursor uses premultiplied ARGB, little-endian bytes B,G,R,A.
    a_rgb = tuple(bytes.fromhex(accent))
    b_rgb = tuple(bytes.fromhex(background))
    @lru_cache(maxsize=65536)
    def tint(pixel):
        b,g,r,a = pixel
        if not a:
            return b'\0'*4
        # Dark original pixels become accent, light pixels become the
        # contrasting background; preserve anti-aliasing and transparency.
        t = min(1.0, (.2126*r + .7152*g + .0722*b)/a)
        rgb = [round((x*(1-t)+y*t)*a/255) for x,y in zip(a_rgb,b_rgb)]
        return bytes((rgb[2],rgb[1],rgb[0],a))
    seen=set()
    for i in range(count):
        kind, subtype, pos = struct.unpack_from('<III',raw,header+i*12)
        if kind != 0xfffd0002 or pos in seen:
            continue
        seen.add(pos)
        if pos+36>len(raw):
            raise ValueError('Truncated image header')
        ch, typ, sub, ver, w, h, x, y, delay = struct.unpack_from('<9I',raw,pos)
        start=pos+ch; end=start+w*h*4
        if ch<36 or end>len(raw) or not w or not h or x>=w or y>=h:
            raise ValueError('Invalid cursor image')
        for off in range(start,end,4):
            result[off:off+4]=tint(raw[off:off+4])
    if not seen:
        raise ValueError('No XCursor images found')
    return bytes(result)


def seasonal_cursor(theme, accent, background):
    source=Path(os.environ['SEASONAL_CURSOR_SOURCE'])
    icons=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'icons'
    icons.mkdir(parents=True,exist_ok=True)
    # Include the colour hash in the name: changed palettes cannot be cached
    # under an old name by a running compositor or application.
    name='Seasonal-'+theme.removeprefix('seasonal-')+'-'+accent+background
    target=icons/name
    if not (target/'cursors/left_ptr').is_file():
        with tempfile.TemporaryDirectory(prefix='.seasonal-cursor-',dir=icons) as tmp:
            work=Path(tmp)/name
            cursors=work/'cursors'; cursors.mkdir(parents=True)
            if not (source/'left_ptr').is_file():
                raise RuntimeError(f'Adwaita cursor assets not found: {source}')
            originals={}
            for entry in sorted(source.iterdir()):
                if not entry.is_file():
                    continue
                resolved=entry.resolve()
                if resolved in originals:
                    (cursors/entry.name).symlink_to(originals[resolved])
                else:
                    raw=entry.read_bytes()
                    if raw[:4] != b'Xcur':
                        continue
                    (cursors/entry.name).write_bytes(recolor_xcursor(raw,accent,background))
                    originals[resolved]=entry.name
            if not (cursors/'left_ptr').is_file():
                raise RuntimeError('No default cursor generated')
            (work/'index.theme').write_text('[Icon Theme]\nName='+name+'\nInherits=Adwaita\n')
            if target.exists():
                raise RuntimeError(f'Incomplete cursor theme exists: {target}')
            work.rename(target)
    write('cursor-theme',name+'\n')
    return name


def desktop_mode(mode, cursor_theme='Adwaita'):
    # Use dconf, the same database used by Omarchy's GNOME colour-mode hook.
    values = {'color-scheme': 'prefer-light' if mode == 'light' else 'prefer-dark',
              'gtk-theme': 'Adwaita' if mode == 'light' else 'Adwaita-dark',
              'icon-theme': 'Adwaita', 'cursor-theme': cursor_theme}
    for key, value in values.items():
        path = '/org/gnome/desktop/interface/' + key
        literal = "'" + value + "'"
        current = subprocess.check_output(['dconf', 'read', path], text=True, timeout=5).strip()
        if current != literal:
            subprocess.run(['dconf', 'write', path, literal], check=True, timeout=5)


def terminal_payload(palette, cursor):
    codes = [(10, palette['foreground']),
             (12, cursor), (17, palette['selection-background']),
             (19, palette['selection-foreground'])]
    result = ''.join(f'\x1b]{number};#{value}\x07' for number, value in codes)
    result += f'\x1b]11;[{round(float(palette["alpha"])*100)}]#{palette["background"]}\x07'
    for i in range(16):
        key = f'regular{i}' if i < 8 else f'bright{i-8}'
        result += f'\x1b]4;{i};#{palette[key]}\x07'
    return result.encode('ascii')


def retint_foot(palette, cursor):
    # Discover only this user's Foot PTYs from their master fdinfo. Never write
    # to every /dev/pts device: that would include SSH and unrelated terminals.
    payload = terminal_payload(palette, cursor)
    devices = set()
    for process in Path('/proc').iterdir():
        try:
            if not process.name.isdecimal() or process.stat().st_uid != os.getuid():
                continue
            if (process/'comm').read_text().strip() != 'foot':
                continue
            for fdinfo in (process/'fdinfo').iterdir():
                try:
                    match = re.search(r'^tty-index:\s*(\d+)\s*$', fdinfo.read_text(), re.M)
                    if match:
                        devices.add(Path('/dev/pts')/match.group(1))
                except OSError:
                    continue
        except OSError:
            continue
    updated = 0
    for device in sorted(devices):
        try:
            fd = os.open(device, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
            try:
                info = os.fstat(fd)
                if info.st_uid == os.getuid() and stat.S_ISCHR(info.st_mode):
                    if os.write(fd, payload) == len(payload):
                        updated += 1
            finally:
                os.close(fd)
        except OSError as exc:
            print(f'Could not retint {device}: {exc}', file=sys.stderr)
    print(f'Live Foot palettes updated: {updated}/{len(devices)}', flush=True)


def active():
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not signature:
        return False
    try:
        instances = json.loads(subprocess.check_output(['hyprctl','-j','instances'], text=True, timeout=5))
        return any(x.get('instance') == signature for x in instances)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False

MOTION_PROFILES = {'spring', 'summer', 'autumn', 'winter', 'neutral', 'off'}


EFFECTS = {'spring':'cloth','summer':'bubble','autumn':'paper','winter':'smoke'}


def plugin_loaded():
    result = subprocess.run(['hyprctl','plugin','list'], check=True,
                            capture_output=True,text=True,timeout=5)
    return 'hyprimate' in result.stdout.lower()


def apply_effects(profile):
    if not os.environ.get("SEASONAL_HYPRIMATE"):
        write("effects-status", "native (plugin not built)\n")
        return
    selected = EFFECTS.get(profile)
    requested = (state/'effects-enabled').exists() and selected is not None
    pending = state/'effects-load-pending'
    try:
        loaded = plugin_loaded()
        if requested and not loaded:
            if pending.exists():
                write('effects-status','native (previous load interrupted)\n')
                return
            path = Path(os.environ['SEASONAL_HYPRIMATE'])
            if not path.is_file():
                raise RuntimeError('Packaged Hyprimate library is missing')
            subprocess.run(['hyprctl','eval','hl.config({ decoration = { wobble = { enabled = false } } })'],check=True,capture_output=True,text=True,timeout=5)
            write('effects-load-pending',os.environ['HYPRLAND_INSTANCE_SIGNATURE']+'\n')
            result = subprocess.run(['hyprctl','plugin','load',str(path)],check=True,
                                    capture_output=True,text=True,timeout=45)
            if not plugin_loaded():
                raise RuntimeError('Plugin not listed after load: '+result.stdout.strip())
            loaded = True
        if loaded:
            if requested:
                lua = ('hl.config({ decoration = { wobble = { enabled = false } }, '
                       'plugin = { hyprimate = { window = { enabled = true, style = "'+selected+'", '
                       'open = { enabled = true }, close = { enabled = true }, '
                       'movement = { enabled = true } }, workspace = { enabled = false } } } })')
            else:
                lua = 'hl.config({ plugin = { hyprimate = { window = { enabled = false }, workspace = { enabled = false } } } })'
            result = subprocess.run(['hyprctl','eval',lua],check=True,capture_output=True,text=True,timeout=5)
            if result.stdout.strip() != 'ok':
                raise RuntimeError('Plugin config not accepted: '+result.stdout.strip())
        if requested and loaded:
            pending.unlink(missing_ok=True)
            write('effects-status',selected+'\n')
            print('Hyprimate seasonal effect: '+selected,flush=True)
        else:
            write('effects-status','native\n')
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        print(f'Hyprimate fallback: {exc}',file=sys.stderr,flush=True)
        write('effects-status','native (plugin error)\n')
        # Avoid unloading a live compositor plugin; turn effects off if loaded.
        try:
            if plugin_loaded():
                subprocess.run(['hyprctl','eval','hl.config({ plugin = { hyprimate = { window = { enabled = false }, workspace = { enabled = false } } } })'],check=False,timeout=5)
        except (OSError,subprocess.SubprocessError):
            pass


def apply_motion(profile):
    if profile not in MOTION_PROFILES:
        raise ValueError('Invalid motion profile')
    motion_path = Path(os.environ['SEASONAL_MOTION_SOURCE']) / (profile + '.lua')
    # Eval in a single request; Lua curves are declared in the main config.
    source = '; '.join(line.strip() for line in motion_path.read_text().splitlines()
                       if line.strip() and not line.lstrip().startswith('--'))
    result = subprocess.run(['hyprctl', 'eval', source], check=True,
                            capture_output=True, text=True, timeout=5)
    if result.stdout.strip() != 'ok':
        raise RuntimeError(f'Hyprland did not confirm motion update: {result.stdout}')
    write('motion-profile', profile+'\n')
    print('Seasonal motion: '+profile, flush=True)
    apply_effects(profile)


with (state/'lock').open('a') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    if action.startswith('effects-'):
        choice = action.removeprefix('effects-')
        if choice == 'on':
            write('effects-enabled','yes\n')
            (state/'effects-load-pending').unlink(missing_ok=True)
        elif choice == 'off':
            (state/'effects-enabled').unlink(missing_ok=True)
            (state/'effects-load-pending').unlink(missing_ok=True)
        elif choice != 'refresh':
            raise SystemExit('Usage: seasonal-effects [on|off|refresh]')
        (state/'applied').unlink(missing_ok=True)
        sys.exit(0)
    if action.startswith('motion-'):
        choice = action.removeprefix('motion-')
        if choice == 'auto':
            (state/'motion-override').unlink(missing_ok=True)
        elif choice in MOTION_PROFILES:
            write('motion-override', choice+'\n')
        else:
            raise SystemExit('Usage: seasonal-motion [spring|summer|autumn|winter|neutral|off|auto]')
        sys.exit(0)
    if action == 'apply' and not active():
        sys.exit(0)
    a = get_ambient()
    season, phase = a['season'], a['phase']
    if season not in ('spring','summer','autumn','winter') or phase not in ('dawn','day','dusk','night'):
        raise ValueError('Invalid season or phase')
    name = f'seasonal-{season}-{phase}'
    motion = season
    override = state/'motion-override'
    if override.exists():
        selected = override.read_text().strip()
        if selected in MOTION_PROFILES:
            motion = selected
    data = tomllib.loads((Path(themes)/name/'colors.toml').read_text())
    def c(key):
        value = data[key]
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',value):
            raise ValueError(f'Invalid colour {key}')
        return value[1:]
    bg, fg, accent, selection, muted = map(c, ('background','foreground','accent','selection','muted'))
    cursor = c('bright_foreground')
    # Restrained seasonal glass: a single background tone, neutral text,
    # and semantic ANSI colours only where the application requests them.
    terminal_surfaces = {
        'spring': {'dawn': '343b4f', 'day': 'dfe8e4', 'dusk': '3c3548', 'night': '26333b'},
        'summer': {'dawn': '393d48', 'day': 'eee6d4', 'dusk': '41383a', 'night': '252d39'},
        'autumn': {'dawn': '403933', 'day': 'e4d8c0', 'dusk': '40332f', 'night': '302e2c'},
        'winter': {'dawn': '344153', 'day': 'ced9e5', 'dusk': '363c50', 'night': '2b3544'},
    }
    terminal_bg = terminal_surfaces[season][phase]
    terminal_alpha = '0.72' if data['mode'] == 'light' else '0.76'
    foot = {'background': terminal_bg, 'foreground': fg, 'selection-background': selection,
            'selection-foreground': cursor, 'cursor': terminal_bg + ' ' + cursor,
            'alpha': terminal_alpha, 'alpha-mode': 'matching', 'blur': 'yes'}
    for i,k in enumerate(('background','red','green','yellow','blue','magenta','cyan','foreground')):
        foot[f'regular{i}'] = c(k)
    foot['regular0'] = terminal_bg
    foot['bright0'] = muted
    foot['bright7'] = cursor
    for i,k in enumerate(('red','green','yellow','blue','magenta','cyan'),1):
        # Match Omarchy's semantic bright-colour fallback: mix 20% white.
        explicit = 'bright_' + k
        legacy = f'color{i+8}'
        base = c(k)
        foot[f'bright{i}'] = c(explicit) if explicit in data else c(legacy) if legacy in data else ''.join(
            f'{(int(base[j:j+2],16)*80+255*20+50)//100:02x}' for j in (0,2,4))
    ini('foot/foot.ini','foot.ini','foot',foot)
    ini('fuzzel/fuzzel.ini','fuzzel.ini','colors', {
        'background':bg+'e0','text':fg+'ff','match':accent+'ff','selection':selection+'ff',
        'selection-text':fg+'ff','border':accent+'ff'})
    css = (config/'waybar/style.css').read_text()
    replacements = {'rgba(16, 25, 35, 0.30)':f'rgba({rgb(bg)}, 0.30)',
                    '#e0e9ef':'#'+fg, '#8299aa':'#'+muted,
                    'rgba(126, 167, 191, 0.28)':f'rgba({rgb(accent)}, 0.28)', '#e89999':'#'+c('red')}
    for old,new in replacements.items():
        css = css.replace(old,new)
    write('waybar.css',css)
    mako = (config/'mako/config').read_text()
    for key,val in {'background-color':'#'+bg+'e0','text-color':'#'+fg,'border-color':'#'+accent}.items():
        mako = re.sub(r'^'+key+r'=.*$',key+'='+val,mako,flags=re.M)
    write('mako.conf',mako)
    write('current-theme.json',json.dumps({'theme':name,'mode':data['mode'],'season':season,'phase':phase},indent=2)+'\n')
    digest = hashlib.sha256(b''.join((state/f).read_bytes() for f in ('current-theme.json','foot.ini','fuzzel.ini','waybar.css','mako.conf'))).hexdigest()
    if action == 'apply':
        lua = f'hl.config({{ general = {{ col = {{ active_border = "rgba({accent}ff)", inactive_border = "rgba({selection}99)" }} }} }})'
        result = subprocess.run(['hyprctl','eval',lua],check=True,capture_output=True,text=True,timeout=5)
        if result.stdout.strip() != 'ok':
            raise RuntimeError(f'Hyprland did not confirm palette update: {result.stdout}')
        applied = state/'applied'
        stamp = 'v056:'+os.environ['HYPRLAND_INSTANCE_SIGNATURE']+':'+digest+':'+motion
        if not applied.exists() or applied.read_text() != stamp:
            try:
                theme_cursor = seasonal_cursor(name, accent, bg)
                desktop_mode(data['mode'], theme_cursor)
                # Explicitly set the name for new clients as well as the
                # compositor cursor. Theme name is constructed from safe fields.
                subprocess.run(['hyprctl','eval',f'hl.env("XCURSOR_THEME", "{theme_cursor}")'],check=True,timeout=5)
                result = subprocess.run(['hyprctl','setcursor',theme_cursor,'24'],check=True,capture_output=True,text=True,timeout=5)
                if result.stdout.strip() != 'ok':
                    raise RuntimeError(result.stdout.strip())
                print('Seasonal cursor: '+theme_cursor,flush=True)
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                print(f'Seasonal cursor could not be applied: {exc}; using Adwaita',file=sys.stderr)
                desktop_mode(data['mode'])
                write('cursor-theme','Adwaita\n')
                subprocess.run(['hyprctl','eval','hl.env("XCURSOR_THEME", "Adwaita")'],check=False,timeout=5)
                subprocess.run(['hyprctl','setcursor','Adwaita','24'],check=False,timeout=5)
            retint_foot(foot, cursor)
            apply_motion(motion)
            subprocess.run(['pkill','-USR2','-u',str(os.getuid()),'-x','waybar'],check=False)
            subprocess.run(['makoctl','reload'],check=False,timeout=5)
            write('applied',stamp)
            print('Applied '+name,flush=True)
