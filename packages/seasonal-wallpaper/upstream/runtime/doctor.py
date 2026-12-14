#!/usr/bin/env python3
"""Inspect running wallpaper, rather than trusting installed files or 'active' units."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
from astro import get_ambient
from eligibility import enabled, selected_theme, matches_background, seasonal_name
from bar import bar_mode

APP = Path.home() / '.local/share/omarchy-seasonal/current'
CURRENT = Path.home() / '.local/state/omarchy/current'
CONFIG = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'omarchy-seasonal/config.json'
URL = 'http://127.0.0.1:8767'


def run(args, timeout=5):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def layer_surfaces(raw):
    """Extract namespace/level from each monitor's Hyprland layer listing."""
    result = []
    for mon, data in raw.items():
        for level, entries in data.get('levels', {}).items():
            for entry in entries:
                if entry.get('namespace') == 'omarchy-seasonal-wallpaper':
                    result.append((mon, str(level)))
    return result


def inspect(strict=False):
    issues = []
    info = []
    expected = (APP / 'VERSION').read_text().strip()
    for service in ('omarchy-seasonal-portal.service', 'omarchy-seasonal-wallpaper.service'):
        status = run(['systemctl', '--user', 'is-active', service]).stdout.strip()
        info.append(f'{service}: {status}')
        if status != 'active':
            issues.append(f'{service} is not active')
    def fetch(path):
        with urlopen(URL + path, timeout=2) as response:
            return response.read().decode('utf-8')
    try:
        actual = json.loads(fetch('/api/version'))['version']
        info.append(f'HTTP serving version: {actual} (installed {expected})')
        if actual != expected:
            issues.append('RUNNING PORTAL IS NOT THE INSTALLED RELEASE (possible old process on port 8767)')
        html = fetch('/index.html')
        css = fetch('/wallpaper.css')
        if 'wallpaper-layout' not in html or 'Open-Meteo' in html or 'Seasonal Omarchy · Live weather' in html:
            issues.append('Running HTML has old branding or unexpected markup')
        from html.parser import HTMLParser
        class WeatherTree(HTMLParser):
            def __init__(self):
                super().__init__(); self.parents=[]; self.ok=False; self.count=0
            def handle_starttag(self, tag, attributes):
                a=dict(attributes)
                if a.get('id')=='weather-particles':
                    self.count+=1
                    self.ok=any(p.get('class')=='landscape' for p in self.parents) and not any(p.get('class')=='sky-foreground' for p in self.parents)
                if tag not in ('meta','link','img','input','br','hr'):
                    self.parents.append(a)
            def handle_endtag(self, tag):
                if self.parents:self.parents.pop()
        w=WeatherTree();w.feed(html)
        if w.count!=1 or not w.ok:
            issues.append('Weather animation layer is missing or inside a hidden container (rain/snow/wind invisible)')
        if 'width:min(50vw,1100px)' not in css:
            issues.append('Running CSS does not include the half-screen quote layout')
    except (OSError, KeyError, ValueError) as exc:
        issues.append(f'Cannot validate running web assets: {exc}')

    # A renderer launched manually outside the user unit can otherwise
    # continue drawing over the managed one. Diagnose duplicates, never kill it.
    try:
        found = run(['pgrep', '-af', r'omarchy-seasonal/(.*/)?runtime/wallpaper[.]py']).stdout.splitlines()
        info.append(f'Wallpaper main processes: {len(found)}')
        if len(found) > 1:
            issues.append(f'Multiple seasonal wallpaper processes found: {found}')
    except (OSError, subprocess.TimeoutExpired) as exc:
        info.append(f'Process check unavailable: {exc}')

    # A deselected seasonal theme/background MUST have zero overlay surfaces.
    show_overlay = enabled()
    info.append(f'Overlay should be: {"visible" if show_overlay else "inactive"}')
    try:
        raw = json.loads(run(['hyprctl', '-j', 'layers']).stdout)
        actual_layers = layer_surfaces(raw)
        for _ in range(15):
            # Allow a GTK redraw/theme switch to register/remove its surfaces.
            if bool(actual_layers) == show_overlay:
                break
            time.sleep(.25)
            raw = json.loads(run(['hyprctl', '-j', 'layers']).stdout)
            actual_layers = layer_surfaces(raw)
        info.append(f'Wallpaper layers: {actual_layers}')
        if not show_overlay and actual_layers:
            issues.append('SEASONAL OVERLAY STILL VISIBLE OVER USER-SELECTED THEME/BACKGROUND')
        if show_overlay and not actual_layers:
            issues.append('Seasonal gradient selected but renderer has no Wayland surface')
        if actual_layers and any(level != '1' for _, level in actual_layers):
            issues.append('Wallpaper layer is not BOTTOM (level 1)')
        monitors = json.loads(run(['hyprctl', '-j', 'monitors']).stdout)
        count = len(monitors)
        if show_overlay and count != len(actual_layers):
            issues.append(f'{len(actual_layers)} wallpaper layer(s) for {count} monitor(s)')
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        issues.append(f'Cannot inspect Hyprland layers: {exc}')

    try:
        config = json.loads(CONFIG.read_text())
        ambient = get_ambient()
        current = selected_theme(CURRENT)
        info.append(f'Omarchy theme: {current}')
        info.append(f'Bar background setting: {bar_mode() or "unspecified"}')
        if seasonal_name(current) and not matches_background(CURRENT):
            info.append('User selected a non-seasonal wallpaper inside a seasonal theme; overlay suspended')
        if show_overlay and config.get('auto_theme', True) and config.get('seasonal_palette', True):
            desired = f"seasonal-{ambient['season']}-{ambient['phase']}"
            info.append(f'Expected astronomical phase theme: {desired}')
            if current != desired:
                issues.append('Seasonal palette does not match astronomical phase')
        elif not show_overlay:
            info.append('Theme timer will not overwrite a non-seasonal selection')
        elif not config.get('auto_theme', True):
            info.append('Automatic theme switching disabled by user configuration')
    except (OSError, ValueError, KeyError) as exc:
        issues.append(f'Cannot verify active Omarchy theme: {exc}')
    for line in info:
        print(line)
    for issue in issues:
        print('PROBLEM: ' + issue, file=sys.stderr)
    print(f'Check: {len(issues)} problem(s) found')
    return 1 if strict and issues else 0


if __name__ == '__main__':
    sys.exit(inspect(strict='--strict' in sys.argv[1:]))
