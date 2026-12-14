"""Location configuration and opt-in city lookup (no automatic IP geolocation)."""
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CONFIG = Path(os.getenv('XDG_CONFIG_HOME', Path.home() / '.config')) / 'omarchy-seasonal' / 'config.json'
DEFAULT = {'name': 'Utrecht', 'latitude': 52.0907, 'longitude': 5.1214,
           'timezone': 'Europe/Amsterdam'}


def validate(location):
    if not isinstance(location, dict):
        raise ValueError('location must be an object')
    name = location.get('name')
    lat = location.get('latitude')
    lon = location.get('longitude')
    zone = location.get('timezone')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError('location.name must be 1–80 characters')
    if not isinstance(lat, (float, int)) or isinstance(lat, bool) or not -90 <= lat <= 90:
        raise ValueError('latitude must be between -90 and 90')
    if not isinstance(lon, (float, int)) or isinstance(lon, bool) or not -180 <= lon <= 180:
        raise ValueError('longitude must be between -180 and 180')
    try:
        ZoneInfo(zone)
    except (TypeError, KeyError, ZoneInfoNotFoundError) as exc:
        raise ValueError('Invalid IANA timezone') from exc
    return {'name': name.strip(), 'latitude': float(lat), 'longitude': float(lon), 'timezone': zone}


def get_location():
    if not CONFIG.exists():
        return dict(DEFAULT)
    data = json.loads(CONFIG.read_text('utf-8'))
    return validate(data.get('location', DEFAULT))


def set_location(location):
    location = validate(location)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(CONFIG.read_text('utf-8')) if CONFIG.exists() else {}
    data['location'] = location
    temp = CONFIG.with_suffix('.new')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    os.replace(temp, CONFIG)
    return location


def lookup_city(query):
    if not 2 <= len(query.strip()) <= 100:
        raise ValueError('Supply a city name of 2–100 characters')
    url = 'https://geocoding-api.open-meteo.com/v1/search?' + urlencode({
        'name': query, 'count': 5, 'language': 'en', 'format': 'json'})
    with urlopen(Request(url, headers={'User-Agent': 'SeasonalOmarchy/1.0'}), timeout=10) as response:
        results = json.load(response).get('results') or []
    if not results:
        raise ValueError('City not found; try "City, Country" or use coordinates in config.json')
    # Caller is responsible for selecting a candidate when several match.
    return [{'name': f"{x['name']}, {x.get('country','')}".strip(', '),
             'latitude': x['latitude'], 'longitude': x['longitude'],
             'timezone': x['timezone']} for x in results if all(k in x for k in ('name','latitude','longitude','timezone'))]


def cli():
    import sys
    args = sys.argv[1:]
    if not args:
        print(json.dumps(get_location(), indent=2))
        return
    if args[0] != 'set' or len(args) < 2:
        raise SystemExit('Usage: seasonal-wallpaper location [set "City name"]')
    results = lookup_city(' '.join(args[1:]))
    if not results:
        raise SystemExit('No matching city with timezone found')
    if len(results) > 1 and sys.stdin.isatty():
        for idx, place in enumerate(results, 1):
            print(f'{idx}. {place["name"]} ({place["latitude"]:.3f}, {place["longitude"]:.3f}; {place["timezone"]})')
        raw = input(f'Choose a location [1-{len(results)}] (default 1): ').strip() or '1'
        try:
            selected = results[int(raw)-1]
        except (ValueError, IndexError):
            raise SystemExit('Invalid selection')
    else:
        selected = results[0]
        if len(results) > 1:
            print('Non-interactive mode: using first match', file=sys.stderr)
    print('Selected location:', json.dumps(set_location(selected)))

if __name__ == '__main__':
    cli()
