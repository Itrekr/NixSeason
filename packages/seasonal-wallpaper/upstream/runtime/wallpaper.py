#!/usr/bin/env python3
"""Show a Wayland wallpaper surface only while its Omarchy gradient is active.

A user switching to another theme/background must see that actual background,
not an orphaned WebKit surface above it. The single idle GTK application remains
running so reselecting the seasonal theme brings back the scene immediately.
"""
from pathlib import Path
from ctypes import CDLL
CDLL('libgtk4-layer-shell.so')
import os
import sys
import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
gi.require_version('WebKit', '6.0')
from gi.repository import Gtk, Gdk, Gio, Gtk4LayerShell as LayerShell, WebKit, GLib
from eligibility import enabled
import threading
from nixseason_visibility import watch as watch_visibility

URL = 'http://127.0.0.1:8767/'
RELEASE = (Path(__file__).resolve().parent.parent / 'VERSION').read_text().strip()


class Wallpaper(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='nl.omarchy.seasonal.wallpaper',
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.windows_by_monitor = {}
        self.hold_set = False
        self.visibility_stop = None

    def do_activate(self):
        display=Gdk.Display.get_default()
        if not display:
            print('No Wayland display; will retry via systemd.',flush=True)
            os._exit(2)
        if not LayerShell.is_supported():
            raise RuntimeError('Compositor lacks wlr-layer-shell support')
        # Stay alive with no surfaces so we can resume on a seasonal theme.
        self.hold()
        self.monitors=display.get_monitors()
        self.monitors.connect('items-changed',self.refresh)
        self.start_visibility()
        self.refresh()
        GLib.timeout_add_seconds(1,self.poll_theme)

    # NixSeason visibility controller (one state per physical output).
    def start_visibility(self):
        self.visibility_stop = threading.Event()
        self.visibility_state = {}
        self.visibility_sent = {}
        self.visibility_ready = set()
        self.visibility_thread = threading.Thread(
            target=watch_visibility,
            args=(lambda state: GLib.idle_add(self.apply_visibility, state), self.visibility_stop),
            daemon=True)
        self.visibility_thread.start()
        GLib.timeout_add_seconds(1, self.retry_visibility)

    def apply_visibility(self, state):
        self.visibility_state = state
        self.retry_visibility()
        return GLib.SOURCE_REMOVE

    def retry_visibility(self):
        for mon, win in self.windows_by_monitor.items():
            self.update_view_visibility(mon, win.get_child())
        return GLib.SOURCE_CONTINUE

    def view_loaded(self, view, event, mon):
        if event == WebKit.LoadEvent.STARTED:
            self.visibility_ready.discard(view)
            self.visibility_sent.pop(view, None)
        elif event == WebKit.LoadEvent.FINISHED:
            self.visibility_ready.add(view)
            self.visibility_sent.pop(view, None)
            self.update_view_visibility(mon, view)

    def update_view_visibility(self, mon, view):
        if view not in self.visibility_ready:
            return
        connector = mon.get_connector() if hasattr(mon, 'get_connector') else None
        reason = self.visibility_state.get(connector, 'visible-or-uncertain')
        paused = reason in ('session-locked', 'display-off', 'opaque-fullscreen')
        if self.visibility_sent.get(view) == paused:
            return
        self.visibility_sent[view] = paused
        script = 'window.nixseasonSetPaused && window.nixseasonSetPaused(%s)' % ('true' if paused else 'false')
        def done(webview, result, _data):
            try:
                value = webview.evaluate_javascript_finish(result)
                if not value or not value.to_boolean():
                    raise RuntimeError('wallpaper visibility hook not ready')
                if self.visibility_sent.get(webview) == paused:
                    print('NixSeason visibility: %s %s (%s)' % (connector, 'paused' if paused else 'running', reason), flush=True)
            except Exception as exc:
                if self.visibility_sent.get(webview) == paused:
                    self.visibility_sent.pop(webview, None)
                    print('NixSeason visibility retry: %s' % exc, flush=True)
        try:
            view.evaluate_javascript(script, -1, None, None, None, done, None)
        except Exception as exc:
            self.visibility_sent.pop(view, None)
            print('NixSeason visibility retry: %s' % exc, flush=True)

    def do_shutdown(self):
        if self.visibility_stop is not None:
            self.visibility_stop.set()
        Gtk.Application.do_shutdown(self)

    def poll_theme(self):
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def refresh(self,*unused):
        is_visible=enabled()
        mons=({self.monitors.get_item(i) for i in range(self.monitors.get_n_items())}
              if is_visible else set())
        for mon,win in list(self.windows_by_monitor.items()):
            if mon not in mons:
                view = win.get_child()
                self.visibility_ready.discard(view)
                self.visibility_sent.pop(view, None)
                win.destroy()
                del self.windows_by_monitor[mon]
        for mon in mons:
            if mon in self.windows_by_monitor:
                continue
            win=Gtk.ApplicationWindow(application=self)
            win.set_title('Seasonal Omarchy background')
            win.set_decorated(False)
            LayerShell.init_for_window(win)
            # The native wallpaper is BACKGROUND; the animation is BOTTOM and
            # remains beneath the shell's bar, until we destroy this surface.
            LayerShell.set_layer(win,LayerShell.Layer.BOTTOM)
            LayerShell.set_namespace(win,'omarchy-seasonal-wallpaper')
            # Cover the complete output, including space reserved by the bar.
            # Zone 0 respects other exclusive surfaces and leaves a native strip.
            LayerShell.set_exclusive_zone(win,-1)
            LayerShell.set_monitor(win,mon)
            LayerShell.set_keyboard_mode(win,LayerShell.KeyboardMode.NONE)
            for edge in (LayerShell.Edge.LEFT,LayerShell.Edge.RIGHT,
                         LayerShell.Edge.TOP,LayerShell.Edge.BOTTOM):
                LayerShell.set_anchor(win,edge,True)
            view=WebKit.WebView()
            view.set_can_focus(False)
            view.connect("load-changed", self.view_loaded, mon)
            view.load_uri(URL+'?release='+RELEASE)
            win.set_child(view)
            self.windows_by_monitor[mon]=win
            win.present()


if __name__=='__main__':
    os.environ['GDK_BACKEND']='wayland'
    if not os.environ.get('WAYLAND_DISPLAY'):
        raise SystemExit('Wayland display not exported; systemd will retry')
    Wallpaper().run(None)
