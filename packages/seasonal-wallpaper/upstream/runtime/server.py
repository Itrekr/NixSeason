#!/usr/bin/env python3
"""Independent loopback-only weather + Readwise backend for Omarchy wallpaper."""
import json
import logging
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from weather import WeatherCache
from astro import get_ambient
from readwise_quotes import QuoteCache

STATIC = Path(__file__).resolve().parent.parent / 'static'
STATE = Path(os.getenv('XDG_STATE_HOME', Path.home() / '.local/state')) / 'omarchy-seasonal'
PORT = int(os.getenv('SEASONAL_PORT', '8767'))
VERSION = (Path(__file__).resolve().parent.parent / 'VERSION').read_text().strip()
FILE_MAP = {'/': 'index.html', '/index.html': 'index.html',
            '/styles.css': 'styles.css', '/wallpaper.css': 'wallpaper.css',
            '/wallpaper.js': 'wallpaper.js', '/weather-scene.js': 'weather-scene.js',
            '/weather-preview': 'weather-preview.html'}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith('/api/'):
            try:
                if path == '/api/version': response = {'version': VERSION}
                elif path == '/api/ambient': response = self.server.ambient_fn()
                elif path == '/api/weather': response = self.server.weather.snapshot()
                elif path == '/api/quotes': response = self.server.quotes.snapshot()
                else: self.send_error(404); return
                payload = json.dumps(response).encode('utf-8')
            except Exception as exc:
                logging.exception('API failure on %s', path)
                payload = json.dumps({'error': type(exc).__name__}).encode('utf-8')
                self.send_response(503)
            else:
                self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if path not in FILE_MAP:
            self.send_error(404)
            return
        file = STATIC / FILE_MAP[path]
        content = file.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, fmt, *args):
        if not self.path.startswith('/api/'):
            super().log_message(fmt, *args)


def create_server(port=PORT, weather=None, quotes=None, ambient_fn=get_ambient):
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(STATE, 0o700)
    server.weather = weather or WeatherCache()
    server.quotes = quotes or QuoteCache(STATE)
    server.ambient_fn = ambient_fn
    return server

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    s = create_server()
    s.weather.start()
    print(f'Seasonal wallpaper portal on http://127.0.0.1:{PORT}', flush=True)
    try:
        s.serve_forever(poll_interval=.5)
    finally:
        s.weather.stop()
        s.server_close()
