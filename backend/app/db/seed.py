"""Idempotent seed of the 12 fixed hubs."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Hub

# slug, name, city, state, lat, lon, region, county_fips, coastal(hurricane coast)
HUBS = [
    ("seattle", "Seattle Hub", "Seattle", "WA", 47.6062, -122.3321, "West", "53033", False),
    ("denver", "Denver Hub", "Denver", "CO", 39.7392, -104.9903, "Mountain", "08031", False),
    ("dallas", "Dallas Hub", "Dallas", "TX", 32.7767, -96.7970, "South", "48113", False),
    ("houston", "Houston Hub", "Houston", "TX", 29.7604, -95.3698, "South", "48201", True),
    ("miami", "Miami Hub", "Miami", "FL", 25.7617, -80.1918, "Southeast", "12086", True),
    ("atlanta", "Atlanta Hub", "Atlanta", "GA", 33.7490, -84.3880, "Southeast", "13121", False),
    ("chicago", "Chicago Hub", "Chicago", "IL", 41.8781, -87.6298, "Midwest", "17031", False),
    ("minneapolis", "Minneapolis Hub", "Minneapolis", "MN", 44.9778, -93.2650, "Midwest", "27053", False),
    ("detroit", "Detroit Hub", "Detroit", "MI", 42.3314, -83.0458, "Midwest", "26163", False),
    ("kansas-city", "Kansas City Hub", "Kansas City", "MO", 39.0997, -94.5786, "Midwest", "29095", False),
    ("new-york", "New York Hub", "New York", "NY", 40.7128, -74.0060, "Northeast", "36061", True),
    ("phoenix", "Phoenix Hub", "Phoenix", "AZ", 33.4484, -112.0740, "West", "04013", False),
]


def seed_hubs(session: Session) -> int:
    """Insert missing hubs; update existing ones in place. Returns number inserted."""
    existing = {h.slug: h for h in session.scalars(select(Hub))}
    inserted = 0
    for slug, name, city, state, lat, lon, region, fips, coastal in HUBS:
        hub = existing.get(slug)
        if hub is None:
            hub = Hub(slug=slug)
            session.add(hub)
            inserted += 1
        hub.name, hub.city, hub.state = name, city, state
        hub.lat, hub.lon, hub.region = lat, lon, region
        hub.county_fips, hub.coastal = fips, coastal
    session.commit()
    return inserted
