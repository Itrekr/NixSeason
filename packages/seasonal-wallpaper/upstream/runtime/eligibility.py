"""Which Omarchy backgrounds opt into the animated seasonal renderer.

A seasonal *theme name alone* is insufficient: the user may select their own
still wallpaper inside that theme.  Do not cover that deliberate choice.
"""
from pathlib import Path
import os
import re

CURRENT = Path.home() / '.local/state/omarchy/current'
PATTERN = re.compile(r'^seasonal-(spring|summer|autumn|winter)-(dawn|day|dusk|night)$')
LEGACY = re.compile(r'^seasonal-(spring|summer|autumn|winter)-(light|dark)$')


def selected_theme(current=CURRENT):
    try:
        return (current / 'theme.name').read_text().strip().lower()
    except OSError:
        return ''


def seasonal_name(name, include_legacy=False):
    return bool(PATTERN.fullmatch(name) or (include_legacy and LEGACY.fullmatch(name)))


def matches_background(current=CURRENT):
    """Compare inodes rather than symlink text: Omarchy can repoint either link."""
    background = current / 'background'
    gradient = current / 'theme/backgrounds/seasonal-gradient.png'
    try:
        return background.is_file() and gradient.is_file() and os.path.samefile(background, gradient)
    except OSError:
        # The theme swap updates links in stages. During that brief interval,
        # rendering is suspended rather than painting over the new background.
        return False


def enabled(current=CURRENT, include_legacy=False):
    return seasonal_name(selected_theme(current), include_legacy) and matches_background(current)
