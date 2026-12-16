"""Route-level GPS distance, speed, idle fuel waste, and efficiency analytics."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime
from typing import Iterable

from .models import RouteMetrics, ShipmentRecord, TelemetryPing

EARTH_RADIUS_KM = 6371.0088
IDLE_SPEED_THRESHOLD_KMH = 2.0
DEFAULT_IDLE_BURN_LITERS_PER_HOUR = 2.4


def parse_iso_timestamp(value: str) -> datetime:
    """Parse an ISO-8601 timestamp string (supporting trailing Z)."""
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    return datetime.fromisoformat(normalized)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two WGS-84 coordinates in km."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def is_shipment_on_time(shipment: ShipmentRecord) -> bool:
    """Determine whether a shipment arrived within its SLA deadline."""
    if not shipment.actual_arrival:
        return shipment.status != "delayed"
    return parse_iso_timestamp(shipment.actual_arrival) <= parse_iso_timestamp(
        shipment.sla_deadline
    )


def _compute_shipment_telemetry_stats(
    pings: list[TelemetryPing],
    idle_burn_lph: float = DEFAULT_IDLE_BURN_LITERS_PER_HOUR,
) -> dict[str, float]:
    """Compute distance, active/idle hours, dwell hours, and fuel burn for one shipment."""
    if not pings:
        return {
            "distance_km": 0.0,
            "active_hours": 0.0,
            "idle_hours": 0.0,
            "dwell_hours": 0.0,
            "fuel_consumed_liters": 0.0,
            "idle_fuel_waste_liters": 0.0,
            "avg_speed_kmh": 0.0,
            "max_speed_kmh": 0.0,
        }

    ordered = sorted(pings, key=lambda p: parse_iso_timestamp(p.timestamp))
    distance_km = 0.0
    active_hours = 0.0
    idle_hours = 0.0
    dwell_hours = 0.0
    fuel_consumed_liters = 0.0
    speeds = [p.speed_kmh for p in ordered if p.speed_kmh > 0]
    max_speed_kmh = max((p.speed_kmh for p in ordered), default=0.0)

    for prev, curr in zip(ordered, ordered[1:]):
        dt_hours = max(
            0.0,
            (
                parse_iso_timestamp(curr.timestamp)
                - parse_iso_timestamp(prev.timestamp)
            ).total_seconds()
            / 3600.0,
        )
        segment_km = haversine_km(prev.lat, prev.lon, curr.lat, curr.lon)
        distance_km += segment_km

        fuel_drop = prev.fuel_liters_remaining - curr.fuel_liters_remaining
        if fuel_drop > 0:
            fuel_consumed_liters += fuel_drop

        is_idle = curr.engine_on and curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH
        if is_idle:
            idle_hours += dt_hours
        elif curr.engine_on:
            active_hours += dt_hours

        if prev.dwell_zone or curr.dwell_zone:
            if curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH:
                dwell_hours += dt_hours

    # If the initial ping sits in a dwell zone with subsequent movement, give minimal gate dwell credit if zero
    if dwell_hours == 0.0 and any(p.dwell_zone for p in ordered) and len(ordered) >= 2:
        first_dt = max(
            0.0,
            (
                parse_iso_timestamp(ordered[1].timestamp)
                - parse_iso_timestamp(ordered[0].timestamp)
            ).total_seconds()
            / 3600.0,
        )
        if ordered[0].dwell_zone and ordered[0].speed_kmh <= IDLE_SPEED_THRESHOLD_KMH:
            dwell_hours += min(0.25, first_dt * 0.5)

    avg_speed_kmh = (
        sum(speeds) / len(speeds)
        if speeds
        else (distance_km / active_hours if active_hours > 0 else 0.0)
    )
    idle_fuel_waste_liters = min(fuel_consumed_liters, idle_hours * idle_burn_lph)

    return {
        "distance_km": distance_km,
        "active_hours": active_hours,
        "idle_hours": idle_hours,
        "dwell_hours": dwell_hours,
        "fuel_consumed_liters": fuel_consumed_liters,
        "idle_fuel_waste_liters": idle_fuel_waste_liters,
        "avg_speed_kmh": avg_speed_kmh,
        "max_speed_kmh": max_speed_kmh,
    }


def analyze_routes(
    shipments: Iterable[ShipmentRecord],
    pings: Iterable[TelemetryPing],
    idle_burn_lph: float = DEFAULT_IDLE_BURN_LITERS_PER_HOUR,
) -> list[RouteMetrics]:
    """Aggregate GPS telemetry and SLA execution metrics per route corridor."""
    shipment_list = list(shipments)
    pings_by_shipment: dict[str, list[TelemetryPing]] = defaultdict(list)
    for ping in pings:
        pings_by_shipment[ping.shipment_id].append(ping)

    shipments_by_route: dict[str, list[ShipmentRecord]] = defaultdict(list)
    for shp in shipment_list:
        shipments_by_route[shp.route_id].append(shp)

    results: list[RouteMetrics] = []
    for route_id, route_shipments in sorted(shipments_by_route.items()):
        first = route_shipments[0]
        total_distance = 0.0
        planned_distance = 0.0
        active_hours = 0.0
        idle_hours = 0.0
        dwell_hours_total = 0.0
        fuel_consumed = 0.0
        idle_fuel_waste = 0.0
        idle_fuel_cost = 0.0
        speed_samples: list[float] = []
        max_speed = 0.0
        on_time_count = 0
        expected_kpl_weighted = 0.0

        for shp in route_shipments:
            planned_distance += shp.planned_distance_km
            expected_kpl_weighted += shp.expected_km_per_liter
            if is_shipment_on_time(shp):
                on_time_count += 1

            stats = _compute_shipment_telemetry_stats(
                pings_by_shipment.get(shp.shipment_id, []),
                idle_burn_lph=idle_burn_lph,
            )
            dist = stats["distance_km"] if stats["distance_km"] > 0 else shp.planned_distance_km
            total_distance += dist
            active_hours += stats["active_hours"]
            idle_hours += stats["idle_hours"]
            dwell_hours_total += stats["dwell_hours"]
            fuel_consumed += stats["fuel_consumed_liters"]
            idle_fuel_waste += stats["idle_fuel_waste_liters"]
            idle_fuel_cost += stats["idle_fuel_waste_liters"] * shp.fuel_cost_per_liter_idr
            if stats["avg_speed_kmh"] > 0:
                speed_samples.append(stats["avg_speed_kmh"])
            max_speed = max(max_speed, stats["max_speed_kmh"])

        count = len(route_shipments)
        total_hours = active_hours + idle_hours
        idle_ratio_pct = (idle_hours / total_hours * 100.0) if total_hours > 0 else 0.0
        actual_kpl = (total_distance / fuel_consumed) if fuel_consumed > 0 else 0.0
        avg_expected_kpl = expected_kpl_weighted / count if count > 0 else 3.2
        on_time_rate_pct = (on_time_count / count * 100.0) if count > 0 else 0.0
        avg_dwell = dwell_hours_total / count if count > 0 else 0.0
        avg_speed = sum(speed_samples) / len(speed_samples) if speed_samples else 0.0

        # Composite Route Efficiency Score (0-100):
        # 45% On-Time SLA + 30% Fuel Efficiency vs Baseline + 25% Low-Idle Discipline
        fuel_ratio = min(1.1, actual_kpl / avg_expected_kpl) if avg_expected_kpl > 0 else 1.0
        fuel_score = min(100.0, fuel_ratio * 100.0)
        idle_score = max(0.0, 100.0 - idle_ratio_pct * 1.5)
        efficiency_score = max(
            0.0,
            min(
                100.0,
                0.45 * on_time_rate_pct + 0.30 * fuel_score + 0.25 * idle_score,
            ),
        )

        results.append(
            RouteMetrics(
                route_id=route_id,
                origin=first.origin,
                destination=first.destination,
                shipment_count=count,
                total_distance_km=round(total_distance, 2),
                planned_distance_km=round(planned_distance, 2),
                avg_speed_kmh=round(avg_speed, 2),
                max_speed_kmh=round(max_speed, 2),
                idle_hours=round(idle_hours, 2),
                active_hours=round(active_hours, 2),
                idle_ratio_pct=round(idle_ratio_pct, 2),
                fuel_consumed_liters=round(fuel_consumed, 2),
                actual_km_per_liter=round(actual_kpl, 2),
                idle_fuel_waste_liters=round(idle_fuel_waste, 2),
                idle_fuel_cost_idr=round(idle_fuel_cost, 0),
                on_time_rate_pct=round(on_time_rate_pct, 2),
                avg_dwell_hours=round(avg_dwell, 2),
                route_efficiency_score=round(efficiency_score, 1),
            )
        )

    return results
