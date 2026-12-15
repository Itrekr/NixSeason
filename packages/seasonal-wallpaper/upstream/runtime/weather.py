"""Selected-location weather for the wallpaper, fetched only by the backend.

The homepage never contacts Open-Meteo. Fetched current conditions are model
estimates and may differ from observations at a particular street address.
"""
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
import socket
import ssl
from threading import Event, RLock, Thread
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from location import get_location
import json
import logging
import math

UTC = timezone.utc
REFRESH_SECONDS = 12 * 60
RETRY_SECONDS = 45  # A failed fetch must not leave the kiosk offline for 12 minutes.
STALE_SECONDS = 45 * 60
CURRENT_FIELDS = (
    'temperature_2m', 'weather_code', 'cloud_cover', 'precipitation',
    'rain', 'showers', 'snowfall', 'wind_speed_10m', 'wind_gusts_10m'
)



def _number(value, default=0.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    value = float(value)
    return value if math.isfinite(value) else default


def interpret(current):
    """Convert WMO codes and wind readings into independent visual layers."""
    if not isinstance(current, dict):
        raise ValueError('Missing current weather values')
    code = current.get('weather_code')
    if isinstance(code, bool) or not isinstance(code, int):
        raise ValueError('Invalid WMO weather code')
    cloud = max(0, min(100, _number(current.get('cloud_cover'))))
    wind = max(0, _number(current.get('wind_speed_10m')))
    gust = max(0, _number(current.get('wind_gusts_10m')))
    # WMO thunderstorm 95–99; rain and snow codes follow Open-Meteo's table.
    storm = code in (95, 96, 97, 99)
    snow = code in (71, 73, 75, 77, 85, 86)
    rain = code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82)
    fog = code in (45, 48)
    windy = wind >= 28 or gust >= 45  # km/h; UI visual threshold, not a warning
    cloudy = cloud >= 72 or code == 3
    partly_cloudy = cloud >= 27 or code == 2
    if storm:
        condition = 'storm'
        description = 'Thunderstorms'
    elif snow:
        condition = 'snow'
        description = 'Snow'
    elif rain:
        condition = 'rain'
        description = 'Rain'
    elif fog:
        condition = 'fog'
        description = 'Fog'
    elif cloudy:
        condition = 'cloudy'
        description = 'Cloudy'
    elif partly_cloudy:
        condition = 'partly-cloudy'
        description = 'Partly cloudy'
    else:
        condition = 'clear'
        description = 'Clear'
    if windy and condition == 'clear':
        description = 'Windy'
    elif windy and condition == 'partly-cloudy':
        description = 'Windy · partly cloudy'
    elif windy:
        description += ' · windy'
    # Current precipitation is an accumulation over the API's reported interval.
    # Convert snowfall (cm) into approximate water-equivalent mm (7:1 ratio).
    interval = _number(current.get('interval'), 900)
    interval = interval if 0 < interval <= 86400 else 900
    factor = 3600 / interval
    total = max(0, _number(current.get('precipitation')))
    liquid = max(0, _number(current.get('rain'))) + max(0, _number(current.get('showers')))
    frozen = max(0, _number(current.get('snowfall'))) * 10 / 7
    if liquid == 0 and frozen == 0:
        if snow:
            frozen = total
        else:
            liquid = total
    return {
        'precipitation_interval_seconds': interval,
        'precipitation_rate_mmh': round(total * factor, 3),
        'rain_rate_mmh': round(liquid * factor, 3),
        'showers_rate_mmh': round(max(0, _number(current.get('showers'))) * factor, 3),
        'snow_rate_mmh': round(frozen * factor, 3),
        'condition': condition,
        'description': description,
        'windy': windy,
        'cloud_cover': round(cloud),
        'wind_kmh': round(wind),
        'gust_kmh': round(gust),
        'temperature_c': round(_number(current.get('temperature_2m')), 1),
        'weather_code': code,
        'precipitation_mm': round(max(0, _number(current.get('precipitation'))), 2),
    }


def fetch_weather():
    location = get_location()
    url = 'https://api.open-meteo.com/v1/forecast?' + urlencode({
        'latitude': location['latitude'], 'longitude': location['longitude'],
        'current': ','.join(CURRENT_FIELDS), 'timezone': location['timezone'],
        'forecast_days': 1,
    })
    request = Request(url, headers={
        'User-Agent': 'SeasonalOmarchy/1.0 (local desktop weather)',
        'Accept': 'application/json',
    })
    with urlopen(request, timeout=8) as response:
        if response.status != 200:
            raise ValueError(f'Weather provider returned status {response.status}')
        payload = response.read(128_000)
    raw = json.loads(payload)
    current = raw.get('current')
    parsed = interpret(current)
    parsed['location'] = location['name']
    parsed['observed_at'] = current.get('time')
    return parsed


def failure_reason(exc):
    """Give the portal a safe, non-sensitive failure category."""
    if isinstance(exc, HTTPError):
        return f'Open-Meteo HTTP {exc.code}'
    if isinstance(exc, ssl.SSLCertVerificationError):
        return 'HTTPS certificate verification failed'
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return 'Weather request timed out'
    if isinstance(exc, socket.gaierror):
        return 'DNS lookup failed'
    if isinstance(exc, URLError):
        reason = exc.reason
        if isinstance(reason, ssl.SSLCertVerificationError):
            return 'HTTPS certificate verification failed'
        if isinstance(reason, socket.gaierror):
            return 'DNS lookup failed'
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return 'Weather request timed out'
        return 'Weather network request failed'
    if isinstance(exc, (ValueError, KeyError, TypeError, json.JSONDecodeError)):
        return 'Unexpected weather provider response'
    if isinstance(exc, OSError):
        return 'Weather network request failed'
    return 'Weather refresh failed'


class WeatherCache:
    """Non-blocking reads; 12-minute success interval and 45-second failure retries."""
    def __init__(self, fetcher=fetch_weather, clock=lambda: datetime.now(UTC)):
        self.fetcher = fetcher
        self.clock = clock
        self.lock = RLock()
        self.value = None
        self.updated_at = None
        self.last_attempt_at = None
        self.last_error = None
        self.stop_event = Event()
        self.worker = None

    def update_once(self):
        with self.lock:
            self.last_attempt_at = self.clock()
        try:
            result = self.fetcher()
            if not isinstance(result, dict) or result.get('condition') not in (
                'clear', 'partly-cloudy', 'cloudy', 'fog', 'rain', 'snow', 'storm'
            ):
                raise ValueError('Unexpected weather response')
            with self.lock:
                self.value = result
                self.updated_at = self.clock()
                self.last_error = None
            return True
        except Exception as exc:
            with self.lock:
                self.last_error = failure_reason(exc)
            logging.warning('Weather refresh failed: %s', exc)
            return False

    def snapshot(self):
        with self.lock:
            age = (self.clock() - self.updated_at).total_seconds() if self.updated_at else None
            if age is None or age > STALE_SECONDS or age < -60:
                return {
                    'available': False,
                    'source': 'Open-Meteo',
                    'location': get_location()['name'],
                    'error': self.last_error or 'Waiting for weather data',
                    'last_attempt_at': self.last_attempt_at.isoformat() if self.last_attempt_at else None,
                }
            return {
                'available': True, 'source': 'Open-Meteo', 'location': get_location()['name'],
                'updated_at': self.updated_at.isoformat(),
                **self.value,
            }

    def start(self):
        def run():
            while not self.stop_event.is_set():
                succeeded = self.update_once()
                delay = REFRESH_SECONDS if succeeded else RETRY_SECONDS
                if self.stop_event.wait(delay):
                    return
        self.worker = Thread(target=run, name='weather-refresh', daemon=True)
        self.worker.start()

    def stop(self):
        self.stop_event.set()
        if self.worker:
            self.worker.join(timeout=2)
