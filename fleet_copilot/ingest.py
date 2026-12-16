"""Data ingestion, validation, and built-in Surabaya fleet demo dataset."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import ShipmentRecord, TelemetryPing


def _parse_optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _parse_bool(value: Any, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return default


def shipment_from_dict(raw: dict[str, Any]) -> ShipmentRecord:
    """Convert a dictionary into a validated ShipmentRecord."""
    return ShipmentRecord(
        shipment_id=str(raw["shipment_id"]),
        vehicle_id=str(raw["vehicle_id"]),
        route_id=str(raw["route_id"]),
        origin=str(raw["origin"]),
        destination=str(raw["destination"]),
        planned_distance_km=float(raw["planned_distance_km"]),
        planned_duration_hours=float(raw["planned_duration_hours"]),
        sla_deadline=str(raw["sla_deadline"]),
        actual_arrival=str(raw["actual_arrival"]) if raw.get("actual_arrival") else None,
        status=str(raw.get("status", "in_transit")),
        cargo_type=str(raw.get("cargo_type", "general")),
        target_temp_min_c=_parse_optional_float(raw.get("target_temp_min_c")),
        target_temp_max_c=_parse_optional_float(raw.get("target_temp_max_c")),
        expected_km_per_liter=float(raw.get("expected_km_per_liter", 3.2)),
        speed_limit_kmh=float(raw.get("speed_limit_kmh", 75.0)),
        corridor_radius_km=float(raw.get("corridor_radius_km", 3.0)),
        cargo_units_ordered=int(raw.get("cargo_units_ordered", 100)),
        cargo_units_delivered=int(raw.get("cargo_units_delivered", raw.get("cargo_units_ordered", 100))),
        damage_free=_parse_bool(raw.get("damage_free"), True),
        fuel_cost_per_liter_idr=float(raw.get("fuel_cost_per_liter_idr", 13950.0)),
        operating_cost_idr=float(raw.get("operating_cost_idr", 0.0)),
    )


def ping_from_dict(raw: dict[str, Any]) -> TelemetryPing:
    """Convert a dictionary into a validated TelemetryPing."""
    return TelemetryPing(
        vehicle_id=str(raw["vehicle_id"]),
        shipment_id=str(raw["shipment_id"]),
        timestamp=str(raw["timestamp"]),
        lat=float(raw["lat"]),
        lon=float(raw["lon"]),
        speed_kmh=float(raw["speed_kmh"]),
        fuel_liters_remaining=float(raw["fuel_liters_remaining"]),
        engine_on=_parse_bool(raw.get("engine_on"), True),
        cargo_temp_c=_parse_optional_float(raw.get("cargo_temp_c")),
        corridor_deviation_km=float(raw.get("corridor_deviation_km", 0.0)),
        dwell_zone=str(raw.get("dwell_zone", "")),
    )


def load_shipments_json(path: str | Path) -> list[ShipmentRecord]:
    """Load shipment records from a JSON file (list or {'shipments': [...]})"""
    content = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = content["shipments"] if isinstance(content, dict) and "shipments" in content else content
    if not isinstance(rows, list):
        raise ValueError("Shipments JSON must be a list or contain a 'shipments' list.")
    return [shipment_from_dict(item) for item in rows]


def load_telemetry_json(path: str | Path) -> list[TelemetryPing]:
    """Load telemetry pings from a JSON file (list or {'pings': [...]})"""
    content = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = content["pings"] if isinstance(content, dict) and "pings" in content else content
    if not isinstance(rows, list):
        raise ValueError("Telemetry JSON must be a list or contain a 'pings' list.")
    return [ping_from_dict(item) for item in rows]


def load_telemetry_csv(path: str | Path) -> list[TelemetryPing]:
    """Load telemetry pings from a CSV file."""
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [ping_from_dict(row) for row in reader]


def build_surabaya_demo_dataset() -> tuple[list[ShipmentRecord], list[TelemetryPing]]:
    """Build a realistic East Java / Surabaya port-to-industrial-park demo dataset."""
    shipments = [
        ShipmentRecord(
            shipment_id="SHP-SBY-101",
            vehicle_id="TRK-PERAK-01",
            route_id="PERAK-SIER",
            origin="Pelabuhan Tanjung Perak",
            destination="Kawasan Industri Rungkut (SIER)",
            planned_distance_km=24.0,
            planned_duration_hours=1.5,
            sla_deadline="2026-12-16T09:30:00+07:00",
            actual_arrival="2026-12-16T09:20:00+07:00",
            status="delivered",
            cargo_type="container",
            expected_km_per_liter=3.1,
            speed_limit_kmh=65.0,
            corridor_radius_km=2.0,
            cargo_units_ordered=120,
            cargo_units_delivered=120,
            damage_free=True,
            operating_cost_idr=650000.0,
        ),
        ShipmentRecord(
            shipment_id="SHP-SBY-102",
            vehicle_id="TRK-COLD-04",
            route_id="PERAK-PASURUAN",
            origin="Pelabuhan Tanjung Perak",
            destination="PIER Pasuruan Cold Hub",
            planned_distance_km=62.0,
            planned_duration_hours=2.0,
            sla_deadline="2026-12-16T10:00:00+07:00",
            actual_arrival="2026-12-16T10:55:00+07:00",
            status="delayed",
            cargo_type="cold_chain",
            target_temp_min_c=-4.0,
            target_temp_max_c=2.0,
            expected_km_per_liter=3.4,
            speed_limit_kmh=80.0,
            corridor_radius_km=2.5,
            cargo_units_ordered=80,
            cargo_units_delivered=78,
            damage_free=False,
            operating_cost_idr=1280000.0,
        ),
        ShipmentRecord(
            shipment_id="SHP-SBY-103",
            vehicle_id="TRK-GRESIK-07",
            route_id="PERAK-GRESIK",
            origin="Pelabuhan Tanjung Perak",
            destination="Kawasan Industri Gresik (KIG)",
            planned_distance_km=28.0,
            planned_duration_hours=1.5,
            sla_deadline="2026-12-16T11:30:00+07:00",
            actual_arrival="2026-12-16T12:15:00+07:00",
            status="delayed",
            cargo_type="general",
            expected_km_per_liter=3.0,
            speed_limit_kmh=70.0,
            corridor_radius_km=2.0,
            cargo_units_ordered=150,
            cargo_units_delivered=150,
            damage_free=True,
            operating_cost_idr=720000.0,
        ),
        ShipmentRecord(
            shipment_id="SHP-SBY-104",
            vehicle_id="TRK-WARU-12",
            route_id="WARU-MALANG",
            origin="Gudang Waru Sidoarjo",
            destination="Depo Distribusi Malang",
            planned_distance_km=78.0,
            planned_duration_hours=2.2,
            sla_deadline="2026-12-16T13:00:00+07:00",
            actual_arrival="2026-12-16T12:48:00+07:00",
            status="delivered",
            cargo_type="fmcg",
            expected_km_per_liter=3.6,
            speed_limit_kmh=80.0,
            corridor_radius_km=3.0,
            cargo_units_ordered=200,
            cargo_units_delivered=200,
            damage_free=True,
            operating_cost_idr=1150000.0,
        ),
        ShipmentRecord(
            shipment_id="SHP-SBY-105",
            vehicle_id="TRK-SIER-09",
            route_id="SIER-SIDOARJO",
            origin="Kawasan Industri Rungkut (SIER)",
            destination="Pusat Logistik Sidoarjo",
            planned_distance_km=19.0,
            planned_duration_hours=1.0,
            sla_deadline="2026-12-16T14:00:00+07:00",
            actual_arrival="2026-12-16T13:45:00+07:00",
            status="delivered",
            cargo_type="fmcg",
            expected_km_per_liter=3.5,
            speed_limit_kmh=65.0,
            corridor_radius_km=2.0,
            cargo_units_ordered=90,
            cargo_units_delivered=90,
            damage_free=True,
            operating_cost_idr=480000.0,
        ),
    ]

    pings = [
        # SHP-SBY-101: Smooth container run Tanjung Perak -> Rungkut SIER
        TelemetryPing("TRK-PERAK-01", "SHP-SBY-101", "2026-12-16T08:00:00+07:00", -7.2015, 112.7340, 0.0, 120.0, True, None, 0.1, "Tanjung Perak Gate"),
        TelemetryPing("TRK-PERAK-01", "SHP-SBY-101", "2026-12-16T08:20:00+07:00", -7.2450, 112.7480, 44.0, 117.4, True, None, 0.3, ""),
        TelemetryPing("TRK-PERAK-01", "SHP-SBY-101", "2026-12-16T08:45:00+07:00", -7.2980, 112.7610, 52.0, 114.6, True, None, 0.2, ""),
        TelemetryPing("TRK-PERAK-01", "SHP-SBY-101", "2026-12-16T09:15:00+07:00", -7.3310, 112.7685, 36.0, 112.2, True, None, 0.1, "SIER Gate"),

        # SHP-SBY-102: Cold-chain excursion + route deviation + fuel drop + delay
        TelemetryPing("TRK-COLD-04", "SHP-SBY-102", "2026-12-16T08:00:00+07:00", -7.2020, 112.7350, 0.0, 160.0, True, -1.8, 0.0, "Tanjung Perak Gate"),
        TelemetryPing("TRK-COLD-04", "SHP-SBY-102", "2026-12-16T08:30:00+07:00", -7.3200, 112.7550, 62.0, 154.0, True, 0.5, 0.4, ""),
        TelemetryPing("TRK-COLD-04", "SHP-SBY-102", "2026-12-16T09:10:00+07:00", -7.4500, 112.7900, 88.0, 140.0, True, 5.4, 4.6, ""),
        TelemetryPing("TRK-COLD-04", "SHP-SBY-102", "2026-12-16T09:50:00+07:00", -7.5600, 112.8250, 22.0, 129.0, True, 6.8, 3.8, ""),
        TelemetryPing("TRK-COLD-04", "SHP-SBY-102", "2026-12-16T10:45:00+07:00", -7.6240, 112.8520, 48.0, 121.0, True, 3.1, 0.5, "PIER Gate"),

        # SHP-SBY-103: Excessive unscheduled idle + fuel waste + delay on Perak -> Gresik
        TelemetryPing("TRK-GRESIK-07", "SHP-SBY-103", "2026-12-16T10:00:00+07:00", -7.2010, 112.7330, 0.0, 110.0, True, None, 0.0, "Tanjung Perak Gate"),
        TelemetryPing("TRK-GRESIK-07", "SHP-SBY-103", "2026-12-16T10:25:00+07:00", -7.2110, 112.6950, 1.0, 107.2, True, None, 0.4, ""),
        TelemetryPing("TRK-GRESIK-07", "SHP-SBY-103", "2026-12-16T11:05:00+07:00", -7.2112, 112.6948, 0.5, 104.5, True, None, 0.5, ""),
        TelemetryPing("TRK-GRESIK-07", "SHP-SBY-103", "2026-12-16T11:45:00+07:00", -7.1750, 112.6520, 42.0, 100.8, True, None, 0.3, ""),
        TelemetryPing("TRK-GRESIK-07", "SHP-SBY-103", "2026-12-16T12:10:00+07:00", -7.1610, 112.6340, 31.0, 98.4, True, None, 0.1, "KIG Gresik"),

        # SHP-SBY-104: Waru -> Malang fast toll run with brief overspeed alert
        TelemetryPing("TRK-WARU-12", "SHP-SBY-104", "2026-12-16T10:30:00+07:00", -7.3560, 112.7280, 0.0, 150.0, True, None, 0.0, "Waru Hub"),
        TelemetryPing("TRK-WARU-12", "SHP-SBY-104", "2026-12-16T11:10:00+07:00", -7.5600, 112.6900, 94.0, 141.5, True, None, 0.4, ""),
        TelemetryPing("TRK-WARU-12", "SHP-SBY-104", "2026-12-16T11:55:00+07:00", -7.7800, 112.6650, 74.0, 134.0, True, None, 0.3, ""),
        TelemetryPing("TRK-WARU-12", "SHP-SBY-104", "2026-12-16T12:40:00+07:00", -7.9550, 112.6350, 46.0, 128.0, True, None, 0.2, "Malang Depot"),

        # SHP-SBY-105: Clean short-haul SIER -> Sidoarjo
        TelemetryPing("TRK-SIER-09", "SHP-SBY-105", "2026-12-16T12:45:00+07:00", -7.3315, 112.7690, 0.0, 95.0, True, None, 0.0, "SIER Gate"),
        TelemetryPing("TRK-SIER-09", "SHP-SBY-105", "2026-12-16T13:15:00+07:00", -7.4020, 112.7420, 48.0, 92.2, True, None, 0.2, ""),
        TelemetryPing("TRK-SIER-09", "SHP-SBY-105", "2026-12-16T13:42:00+07:00", -7.4480, 112.7190, 35.0, 89.6, True, None, 0.1, "Sidoarjo Hub"),
    ]
    return shipments, pings
