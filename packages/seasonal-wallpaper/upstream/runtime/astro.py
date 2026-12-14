"""Astronomical seasons and local civil dawn/dusk."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from location import get_location

UTC = timezone.utc


def _season_events(year, southern=False):
    import ephem
    origin = ephem.Date(f"{year}/01/01")
    events = [
        ("spring", ephem.next_vernal_equinox(origin)),
        ("summer", ephem.next_summer_solstice(origin)),
        ("autumn", ephem.next_autumnal_equinox(origin)),
        ("winter", ephem.next_winter_solstice(origin)),
    ]
    south = {"spring": "autumn", "summer": "winter", "autumn": "spring", "winter": "summer"}
    return [(south[name] if southern else name, d.datetime().replace(tzinfo=UTC)) for name, d in events]



def monday_on_or_after(instant, tz=None):
    """Monday on or after the local *calendar date* of an astronomical event.

    The 12-week convention uses the calendar date in the configured timezone.
    """
    event_date = instant.astimezone(tz or ZoneInfo(get_location()["timezone"])).date()
    return event_date + timedelta(days=(7 - event_date.weekday()) % 7)


def twelve_week_position(instant, events=None, tz=None):
    """12 numbered Monday-Sunday weeks; any leftover full week(s) are free.

    Each quarter is anchored to the first Monday on/after its astronomical
    event. An unnumbered interval *after* week 12 and *before* the next
    quarter's anchor is the next quarter's free week. Astronomical quarters
    have variable lengths, so the number of spare weeks is not constant;
    some transitions have no free week under the original Waybar rule.

    `events` permits deterministic tests without relying on installed ephem.
    """
    instant = instant.astimezone(UTC)
    loc = get_location()
    local_tz = tz or ZoneInfo(loc["timezone"])
    local_date = instant.astimezone(local_tz).date()
    if events is None:
        events = [event for year in range(local_date.year - 2, local_date.year + 3)
                  for event in _season_events(year, southern=loc["latitude"] < 0)]
    anchors = sorted((monday_on_or_after(moment, local_tz), season, moment)
                     for season, moment in events)
    past = [i for i, (anchor, _, _) in enumerate(anchors) if anchor <= local_date]
    if not past:
        raise ValueError('Astronomical schedule has no previous quarter')
    index = past[-1]
    anchor, active_season, _ = anchors[index]
    next_anchor, next_season, next_event = anchors[index + 1]
    elapsed_weeks = (local_date - anchor).days // 7
    free = elapsed_weeks >= 12
    week_start = local_date - timedelta(days=local_date.weekday())
    return {
        'planning_season': next_season if free else active_season,
        'week': None if free else elapsed_weeks + 1,
        'week_total': 12,
        'free_week': free,
        'week_start': week_start.isoformat(),
        'week_end': (week_start + timedelta(days=6)).isoformat(),
        'quarter_start': anchor.isoformat(),
        'next_quarter_start': next_anchor.isoformat(),
        'next_transition': next_event.astimezone(local_tz).isoformat(),
    }

def sky_for_utc(instant):
    """Topocentric apparent sun/moon positions for selected location; degrees.

    `azimuth_deg` is compass bearing measured clockwise from north;
    `altitude_deg` is apparent altitude over the local horizon.
    The renderer projects these into an intentionally schematic 2D sky.
    """
    import ephem
    from math import degrees
    obs = ephem.Observer()
    loc = get_location()
    obs.lat = str(loc["latitude"])
    obs.lon = str(loc["longitude"])
    obs.elevation = 5
    obs.date = instant.astimezone(UTC).replace(tzinfo=None)
    sun = ephem.Sun(obs)
    moon = ephem.Moon(obs)
    # Distinguish waxing/waning using the most recent syzygy.
    waxing = ephem.previous_new_moon(obs.date) > ephem.previous_full_moon(obs.date)
    def position(body):
        return {"azimuth_deg": round(degrees(float(body.az)), 2),
                "altitude_deg": round(degrees(float(body.alt)), 2)}
    return {"sun": position(sun),
            "moon": {**position(moon),
                     "illumination": round(float(moon.phase) / 100, 4),
                     "waxing": bool(waxing)}}


def get_ambient(instant=None):
    from astral import Observer
    from astral.sun import dawn, dusk, sunrise, sunset
    instant = (instant or datetime.now(UTC)).astimezone(UTC)
    loc = get_location()
    local_tz = ZoneInfo(loc["timezone"])
    local_now = instant.astimezone(local_tz)
    transitions = sorted(
        (event for year in (local_now.year - 1, local_now.year, local_now.year + 1)
         for event in _season_events(year, southern=loc["latitude"] < 0)),
        key=lambda e: e[1]
    )
    season, start = next((name, when) for name, when in reversed(transitions) if when <= instant)
    next_season, next_start = next((name, when) for name, when in transitions if when > instant)
    observer = Observer(latitude=loc["latitude"], longitude=loc["longitude"])
    first_light = dawn(observer, date=local_now.date(), tzinfo=local_tz)
    last_light = dusk(observer, date=local_now.date(), tzinfo=local_tz)
    first_sun = sunrise(observer, date=local_now.date(), tzinfo=local_tz)
    last_sun = sunset(observer, date=local_now.date(), tzinfo=local_tz)
    if first_light <= local_now < first_sun:
        phase = 'dawn'
    elif first_sun <= local_now < last_sun:
        phase = 'day'
    elif last_sun <= local_now < last_light:
        phase = 'dusk'
    else:
        phase = 'night'
    return {
        "now": local_now.isoformat(),
        "timezone": loc["timezone"],
        "location": loc["name"],
        "season": season,
        "season_started": start.astimezone(local_tz).isoformat(),
        "next_season": next_season,
        "next_season_at": next_start.astimezone(local_tz).isoformat(),
        "phase": phase,
        "sunrise": first_sun.isoformat(),
        "sunset": last_sun.isoformat(),
        "dawn": first_light.isoformat(),
        "dusk": last_light.isoformat(),
        "definition": "civil twilight, sun 6° below horizon",
        "twelve_week": twelve_week_position(instant, transitions, local_tz),
        "sky": sky_for_utc(instant),
    }
