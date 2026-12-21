"""Haversine distance calculation and transparent estimated delivery ETA."""

from __future__ import annotations

import math

# Representative city centroids derived directly from official dataset lat/lng ranges.
CITY_CENTROIDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.97146, 77.58770),
    "chennai": (13.08131, 80.28217),
    "delhi": (28.61817, 77.20768),
    "hyderabad": (17.39148, 78.48703),
    "mumbai": (19.07072, 72.87960),
    "pune": (18.52122, 73.86615),
}

EARTH_RADIUS_KM = 6371.0
ROAD_DISTANCE_FACTOR = 1.3  # Approximate urban road curvature multiplier
AVG_SPEED_KMH = 25.0        # Typical urban delivery rider speed
PICKUP_BUFFER_MIN = 3       # Fixed pickup/handoff estimate


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance between two WGS84 points in kilometers."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def resolve_user_coords(
    *,
    user_lat: float | None,
    user_lng: float | None,
    city: str | None,
    fallback_lat: float,
    fallback_lng: float,
) -> tuple[float, float, str]:
    """Resolve user coordinates cleanly and declare the source transparently."""
    if user_lat is not None and user_lng is not None:
        return user_lat, user_lng, "estimated_haversine_user_coords"
    if city:
        centroid = CITY_CENTROIDS.get(city.strip().lower())
        if centroid:
            return centroid[0], centroid[1], "estimated_haversine_city_centroid"
    return fallback_lat, fallback_lng, "estimated_prep_only"


def estimate_delivery_eta(
    *,
    prep_minutes: int,
    rest_lat: float,
    rest_lng: float,
    user_lat: float | None,
    user_lng: float | None,
    user_city: str | None,
) -> dict[str, object]:
    """Return transparent ETA estimate: prep_minutes + road-adjusted travel time + pickup buffer."""
    u_lat, u_lng, source = resolve_user_coords(
        user_lat=user_lat,
        user_lng=user_lng,
        city=user_city,
        fallback_lat=rest_lat,
        fallback_lng=rest_lng,
    )
    if source == "estimated_prep_only":
        return {
            "distance_km": 0.0,
            "travel_minutes": PICKUP_BUFFER_MIN,
            "prep_minutes": int(prep_minutes),
            "eta_minutes": int(prep_minutes) + PICKUP_BUFFER_MIN,
            "eta_source": source,
        }

    raw_km = haversine_km(rest_lat, rest_lng, u_lat, u_lng)
    # Cross-city sanity cap for display transparency (actual delivery isn't realistic across cities)
    road_km = raw_km * ROAD_DISTANCE_FACTOR
    travel_min = math.ceil((road_km / AVG_SPEED_KMH) * 60.0) + PICKUP_BUFFER_MIN
    return {
        "distance_km": round(raw_km, 2),
        "travel_minutes": int(travel_min),
        "prep_minutes": int(prep_minutes),
        "eta_minutes": int(prep_minutes) + int(travel_min),
        "eta_source": source,
    }
