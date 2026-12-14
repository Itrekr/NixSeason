#!/usr/bin/env python3
"""Retint an *opted-in* Seasonal Omarchy theme at dawn, day, dusk or night.

Manually selecting another Omarchy theme or wallpaper is an opt-out.  Never
fight the user's selection at the next timer tick.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from astro import get_ambient
from eligibility import selected_theme, seasonal_name, matches_background, CURRENT
from bar import bar_mode, preserve_after_switch

STATE = Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'omarchy-seasonal'
CONFIG = Path(os.getenv('XDG_CONFIG_HOME', Path.home()/'.config'))/'omarchy-seasonal'/'config.json'
THEME_FILE = STATE/'last-theme.json'


def desired_theme(ambient):
    season, phase = ambient['season'], ambient['phase']
    if season not in ('spring','summer','autumn','winter') or phase not in ('dawn','day','dusk','night'):
        raise ValueError('Unrecognised astronomical season or phase')
    return f'seasonal-{season}-{phase}'


def run_theme(ambient=None, config=None, call=None, force=False, activate=False,
              active_name=None, background_matches=None, preserve_bar=None):
    if config is None:
        config=json.loads(CONFIG.read_text())
    if not config.get('auto_theme', True):
        return 'Automatic theme switching disabled'
    if not config.get('seasonal_palette', True):
        return 'Seasonal palette disabled; leaving the selected Omarchy theme untouched'
    if ambient is None:
        ambient=get_ambient()
    name=desired_theme(ambient)
    current=selected_theme(CURRENT) if active_name is None else active_name
    bg_ok=matches_background(CURRENT) if background_matches is None else background_matches

    # The only exception is first installation, where an explicit --activate
    # opts this user into Seasonal Omarchy. '--force' only re-renders an already
    # opted-in theme and must not override a later manual selection.
    if not activate:
        if not seasonal_name(current, include_legacy=True):
            return f'Paused: {current or "unknown theme"} is not a Seasonal Omarchy theme'
        if not bg_ok:
            return 'Paused: user-selected wallpaper is not the seasonal gradient'
    if current == name and not force:
        return f'Already using {name}'
    themes=(Path.home()/'.config/omarchy/themes', Path('/usr/share/omarchy/themes'))
    if not any((base/name).is_dir() for base in themes):
        raise RuntimeError(f'Theme {name!r} not installed; rerun the installer')
    env=os.environ.copy()
    env['OMARCHY_THEME_WAIT']='1'
    runner=call or subprocess.run
    previous_bar=bar_mode() if preserve_bar is None else preserve_bar
    runner(['omarchy-theme-set',name], env=env, check=True, timeout=180)
    # 'none' is a global preference; on some Omarchy releases a theme switch
    # can leave its transparent bar using the previous foreground colour.
    # Reassert it after the shell has received the new colours and background.
    if preserve_bar is None:
        preserve_after_switch(previous_bar)
    else:
        preserve_bar(previous_bar)
    STATE.mkdir(parents=True,exist_ok=True)
    THEME_FILE.write_text(json.dumps({'phase':ambient['phase'], 'season':ambient['season'],
                                      'theme':name, 'at':int(time.time())}))
    return f'Switched to {name}'


if __name__=='__main__':
    try:
        print(run_theme(force='--force' in sys.argv[1:],
                        activate='--activate' in sys.argv[1:]),flush=True)
    except Exception as exc:
        print(f'Theme update failed: {exc}',file=sys.stderr,flush=True)
        sys.exit(1)
