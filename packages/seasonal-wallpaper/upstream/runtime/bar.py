"""Preserve the user's chosen Omarchy bar transparency across theme changes.

Omarchy 4.0.x used ``omarchy-bar transparent true|false`` and stored
``bar.transparent`` in shell.json. Newer releases also offer
``omarchy-bar background none|glassy|opaque`` and ``bar.background``.
Do not alter the user's preference. A bar refresh is cosmetic and must never
turn a successful theme switch / installation into a rollback.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

SHELL = Path.home() / '.config/omarchy/shell.json'


def read_bar(path=SHELL):
    try:
        data = json.loads(path.read_text()).get('bar', {})
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def bar_mode(path=SHELL):
    bar = read_bar(path)
    if bar.get('background') in ('opaque', 'glassy', 'none'):
        return bar['background']
    if isinstance(bar.get('transparent'), bool):
        return 'none' if bar['transparent'] else 'opaque'
    return None


def bar_command(mode, style):
    """Select an interface without depending on a particular Omarchy release."""
    if style == 'transparent' and mode in ('none', 'opaque'):
        return ['omarchy-bar', 'transparent', 'true' if mode == 'none' else 'false']
    return ['omarchy-bar', 'background', mode]


def _bar_style(path=SHELL):
    bar = read_bar(path)
    if 'background' in bar:
        return 'background'
    if 'transparent' in bar:
        return 'transparent'
    return 'background'  # Try current syntax, then fall back if unsupported.


def _warn(message):
    print('Seasonal Omarchy: bar refresh skipped: ' + message, file=sys.stderr, flush=True)


def preserve_after_switch(previous, runner=subprocess.run, delay=time.sleep,
                          command_exists=shutil.which):
    """Best-effort reassert the existing bar style, without changing its choice.

    Only reassert transparent bars normally (their text colour may otherwise
    lag the theme). Reassert another mode only if the theme switch changed it.
    Older Omarchy supports ``transparent`` but not ``background``. A cosmetic
    refresh must never cause an installer rollback or override the theme.
    """
    if previous not in ('none', 'glassy', 'opaque'):
        return False
    if previous != 'none' and bar_mode() == previous:
        return False
    if not command_exists('omarchy-bar'):
        _warn('omarchy-bar is unavailable; leaving your bar configuration unchanged')
        return False
    if previous == 'none':
        delay(1.5)
    style = _bar_style()
    candidates = [bar_command(previous, style)]
    # Older shell versions have no 'background' subcommand; they *do* support
    # 'transparent'. Glassy is not representable by the older interface.
    if style == 'background' and previous in ('none', 'opaque'):
        candidates.append(bar_command(previous, 'transparent'))
    for index, cmd in enumerate(candidates):
        try:
            result = runner(cmd, check=False, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            _warn(str(exc))
            return False
        # Default to success for simplistic test runners that don't return an
        # object; real subprocess.run always returns a CompletedProcess.
        if getattr(result, 'returncode', 0) == 0:
            if bar_mode() != previous:
                _warn(f'{previous!r} was not retained by Omarchy; current bar settings were not modified further')
                return False
            return True
        message = (str(getattr(result, 'stderr', '') or '') + '\n' +
                   str(getattr(result, 'stdout', '') or '')).strip()
        # Only fall back if we KNOW the subcommand is unsupported. Don't mask
        # a different error, e.g. failed IPC or a broken shell configuration.
        if index == 0 and len(candidates) > 1 and 'unknown command' in message.lower():
            continue
        _warn(f"{' '.join(cmd)} failed ({message or 'exit status '+str(result.returncode)})")
        return False
    return False
