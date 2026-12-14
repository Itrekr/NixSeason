"""Read-only Hyprland IPC watcher. No process suspension or compositor changes."""
import json
import os
from pathlib import Path
import select
import socket
import time


def decisions(monitors, locked):
    """Fail open on missing/unknown opacity evidence. One decision per connector."""
    if not isinstance(monitors, list) or type(locked) is not bool:
        return {}
    result = {}
    for mon in monitors:
        if not isinstance(mon, dict) or not isinstance(mon.get('name'), str):
            continue
        reason = 'visible-or-uncertain'
        if locked:
            reason = 'session-locked'
        elif mon.get('dpmsStatus') is False or mon.get('disabled') is True:
            reason = 'display-off'
        elif mon.get('dpmsStatus') is True and 'solitaryBlockedBy' in mon:
            blockers = mon['solitaryBlockedBy']
            # Hyprland 0.57.2 computes this from live opacity, output-sized
            # geometry, animation and workspace state, not just fullscreen flags.
            # SURFACES alone means the opaque candidate has subsurfaces;
            # that prevents direct scanout, not occlusion of the wallpaper.
            if blockers is None or blockers == [] or blockers == ['SURFACES']:
                reason = 'opaque-fullscreen'
        result[mon['name']] = reason
    return result


def request(directory, command):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(0.35)
        conn.connect(str(directory / '.socket.sock'))
        conn.sendall(('j/' + command).encode())
        chunks = bytearray()
        while True:
            piece = conn.recv(65536)
            if not piece:
                break
            chunks.extend(piece)
            if len(chunks) > 4 * 1024 * 1024:
                raise ValueError('oversized IPC response')
    return json.loads(chunks)


def sample(directory):
    lock = request(directory, 'locked')
    if not isinstance(lock, dict) or type(lock.get('locked')) is not bool:
        raise ValueError('unknown lock response')
    return decisions(request(directory, 'monitors all'), lock['locked'])


def watch(publish, stop):
    """Runs off the GTK thread. Event wakeups plus bounded 500ms fallback."""
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not runtime or not signature or '/' in signature or signature in ('.', '..'):
        publish({})
        return
    directory = Path(runtime) / 'hypr' / signature
    event = None
    old = None
    last_sample = 0.0
    try:
        while not stop.is_set():
            if event is None:
                try:
                    event = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    event.settimeout(0.2)
                    event.connect(str(directory / '.socket2.sock'))
                except OSError:
                    if event is not None:
                        event.close()
                    event = None
            try:
                state = sample(directory)
            except (OSError, ValueError, TypeError):
                state = {}  # never leave wallpaper frozen after IPC failure
            if state != old:
                publish(state)
                old = state
            last_sample = time.monotonic()
            if event is None:
                stop.wait(0.5)
                continue
            try:
                ready, _, _ = select.select([event], [], [], 0.5)
                if ready and not event.recv(65536):
                    event.close()
                    event = None
            except OSError:
                event.close()
                event = None
            # Coalesce bursts of window/workspace events; do not spin.
            stop.wait(max(0.0, 0.1 - (time.monotonic() - last_sample)))
    finally:
        if event is not None:
            event.close()
