"""Readwise v2 quote-tag sync. Only the local portal process sees the API token.

The browser receives one quote at a time, never credentials or the full export.
No request to external services is ever made with user-supplied URLs.
"""
import json
import os
import secrets
from pathlib import Path
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

AUTH_URL = 'https://readwise.io/api/v2/auth/'
EXPORT_URL = 'https://readwise.io/api/v2/export/'
SYNC_PERIOD = 8 * 3600
RETRY_PERIOD = 15 * 60
MAX_PAGES = 300
MAX_RESPONSE_BYTES = 8_000_000


def _get_json(url, token):
    req = Request(url, headers={'Authorization': 'Token ' + token,
                                'Accept': 'application/json', 'User-Agent': 'SeasonalKiosk/16'})
    with urlopen(req, timeout=18) as response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError('Readwise response is too large')
    return json.loads(raw)


def validate_token(token):
    if not isinstance(token, str) or not 12 <= len(token) <= 512 or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError('Enter a valid Readwise API token')
    req = Request(AUTH_URL, headers={'Authorization': 'Token ' + token,
                                     'User-Agent': 'SeasonalKiosk/16'})
    try:
        with urlopen(req, timeout=12) as response:
            if response.status != 204:
                raise ValueError('Readwise did not accept the token')
    except HTTPError as e:
        if e.code in (401, 403):
            raise ValueError('Readwise rejected this token') from None
        raise ValueError(f'Readwise returned HTTP {e.code}') from None
    except (URLError, TimeoutError, OSError):
        raise ValueError('Could not reach Readwise; check your VPN or internet connection') from None
    return token


def extract_quotes(export_pages):
    quotes = []
    seen = set()
    for page in export_pages:
        for book in page.get('results', []):
            for highlight in book.get('highlights', []):
                tags = highlight.get('tags') or []
                if not any(isinstance(t, dict) and str(t.get('name', '')).strip().casefold() == 'quote'
                           for t in tags):
                    continue
                text = str(highlight.get('text') or '').strip()
                if not text or len(text) > 3500:
                    continue
                ident = highlight.get('id') or (book.get('user_book_id'), text)
                ident = str(ident)
                if ident in seen:
                    continue
                seen.add(ident)
                quotes.append({'text': text,
                               'author': str(book.get('author') or '').strip()[:150],
                               'source': str(book.get('title') or '').strip()[:150],
                               'date': highlight.get('highlighted_at') or highlight.get('created_at') or '',
                               'id': ident})
    quotes.sort(key=lambda q: (q['date'], q['id']))
    return quotes


def fetch_quotes(token):
    pages = []
    cursor = None
    visited = set()
    for _ in range(MAX_PAGES):
        url = EXPORT_URL + ('?' + urlencode({'pageCursor': cursor}) if cursor else '')
        page = _get_json(url, token)
        pages.append(page)
        cursor = page.get('nextPageCursor')
        if not cursor:
            return extract_quotes(pages)
        if cursor in visited:
            raise ValueError('Readwise returned repeated pagination cursors')
        visited.add(cursor)
    raise ValueError('Readwise export exceeded the page limit')


class QuoteCache:
    def __init__(self, state_dir):
        directory = Path(state_dir)
        directory.mkdir(parents=True, exist_ok=True)
        self.token_file = directory / 'readwise.token'
        self.cache_file = directory / 'readwise-quotes.cache'
        self.lock = threading.RLock()
        self.quotes = []
        self.last_error = ''
        self.last_success = None
        self.syncing = False
        self.next_sync = 0
        self.stop_event = threading.Event()
        if self.cache_file.exists():
            try:
                self.quotes = json.loads(self.cache_file.read_text('utf-8'))
                # Older kiosk versions saved chronological order. Shuffle on
                # load too, before the next Readwise sync is due.
                secrets.SystemRandom().shuffle(self.quotes)
            except (OSError, ValueError):
                self.quotes = []
        self.worker = threading.Thread(target=self._loop, daemon=True, name='readwise-quotes')
        self.worker.start()

    def _token(self):
        return self.token_file.read_text('utf-8').strip() if self.token_file.exists() else ''

    def configure(self, token):
        validate_token(token)
        temporary = self.token_file.with_suffix('.pending')
        temporary.write_text(token + '\n', encoding='utf-8')
        os.chmod(temporary, 0o600)
        os.replace(temporary, self.token_file)
        self.cache_file.unlink(missing_ok=True)
        with self.lock:
            self.quotes = []
            self.last_error = ''
            self.next_sync = 0
        self.stop_event.set()

    def _loop(self):
        while True:
            token = self._token()
            now = time.time()
            if token and now >= self.next_sync:
                with self.lock:
                    self.syncing = True
                try:
                    quotes = fetch_quotes(token)
                    # One unpredictable shuffle per successful refresh. Retain that
                    # order in the private cache so every reload has a stable
                    # quote during its five-minute slot, with no repeat in a cycle.
                    secrets.SystemRandom().shuffle(quotes)
                    with self.lock:
                        if self._token() != token:
                            continue
                        self.quotes = quotes
                        self.last_success = time.time()
                        self.last_error = ''
                        self.next_sync = time.time() + SYNC_PERIOD
                    temp = self.cache_file.with_suffix('.pending')
                    temp.write_text(json.dumps(quotes, ensure_ascii=False), encoding='utf-8')
                    os.chmod(temp, 0o600)
                    os.replace(temp, self.cache_file)
                except Exception as e:
                    # Never include token or full URL in a client-visible error.
                    with self.lock:
                        self.last_error = ('Readwise authentication failed' if isinstance(e, HTTPError) and e.code in (401,403)
                                           else 'Readwise sync failed; will retry')
                        self.next_sync = time.time() + RETRY_PERIOD
                finally:
                    with self.lock:
                        self.syncing = False
            self.stop_event.wait(10)
            self.stop_event.clear()

    def snapshot(self):
        with self.lock:
            quotes = self.quotes[:]
            active = self._token() != ''
            syncing = self.syncing
            error = self.last_error
        # Randomised cached order, advancing once per five-minute UTC slot.
        # Reloads preserve both the slot and the shuffled order.
        if not active:
            quotes = []
        index = int(time.time() // 300) % len(quotes) if quotes else 0
        return {'configured':active, 'count':len(quotes),
                'quote': ({k:v for k,v in quotes[index].items() if k in ('text','author','source')}
                          if quotes else None),
                'syncing':syncing,'synced':self.last_success is not None,
                'error':error, 'interval_seconds':300}
