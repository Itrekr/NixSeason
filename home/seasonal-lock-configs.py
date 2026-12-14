"""Generate immutable, private-data-free Hyprlock configs from bundled palettes."""
import re, sys, tomllib
from pathlib import Path

themes, out = map(Path, sys.argv[1:]); out.mkdir(parents=True, exist_ok=True)
for season in ('spring','summer','autumn','winter'):
    for phase in ('dawn','day','dusk','night'):
        name = f'seasonal-{season}-{phase}'
        data = tomllib.loads((themes/name/'colors.toml').read_text())
        def color(key, alpha='ff'):
            v = data[key]
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', v): raise ValueError(f'{name}: invalid {key}')
            return f'rgba({v[1:]}{alpha})'
        bg = themes/name/'backgrounds/seasonal-gradient.png'
        if not bg.is_file(): raise ValueError(f'Missing wallpaper: {bg}')
        card = color('background', 'f5'); fg=color('foreground'); accent=color('accent')
        selection=color('selection'); red=color('red'); yellow=color('yellow')
        def label(text, size, y, ink=fg):
            return f'''label {{
    monitor =
    text = {text}
    color = {ink}
    font_size = {size}
    font_family = DejaVu Sans
    position = 0, {y}
    halign = center
    valign = center
    zindex = 2
}}\n'''
        text = f'''general {{
    hide_cursor = true
    ignore_empty_input = true
    immediate_render = true
}}
background {{
    monitor =
    path = {bg}
    color = {color('background')}
    blur_passes = 2
    blur_size = 5
}}
shape {{
    monitor =
    size = 440, 350
    color = {card}
    rounding = 24
    border_size = 1
    border_color = {accent}
    position = 0, 0
    halign = center
    valign = center
    zindex = 1
}}
'''
        text += label(f'{season.upper()}  /  {phase.upper()}', 13, 135, accent)
        text += label('$TIME', 72, 58)
        text += label('cmd[update:60000] date +"%A, %d %B %Y"', 17, -8)
        text += f'''input-field {{
    monitor =
    size = 300, 54
    outline_thickness = 2
    rounding = 14
    dots_center = true
    outer_color = {accent}
    inner_color = {selection}
    font_color = {fg}
    check_color = {accent}
    fail_color = {red}
    capslock_color = {yellow}
    placeholder_text = Enter password
    fail_text = $FAIL ($ATTEMPTS)
    fade_on_empty = false
    position = 0, -89
    halign = center
    valign = center
    zindex = 3
}}
'''
        text += label('SESSION LOCKED', 11, -146)
        (out/(name+'.conf')).write_text(text)
