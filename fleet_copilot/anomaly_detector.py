"""Multi-signal shipment anomaly detector for fleet telemetry."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from .models import AnomalyAlert, ShipmentRecord, TelemetryPing
from .route_analytics import (
    IDLE_SPEED_THRESHOLD_KMH,
    haversine_km,
    is_shipment_on_time,
    parse_iso_timestamp,
)


class AnomalyDetector:
    """Detects geofence drift, speeding, cold-chain excursions, idle waste, and fuel anomalies."""

    def __init__(
        self,
        max_idle_hours: float = 0.5,
        fuel_efficiency_drop_ratio: float = 0.72,
        harsh_decel_kmh_drop: float = 45.0,
    ) -> None:
        self.max_idle_hours = max_idle_hours
        self.fuel_efficiency_drop_ratio = fuel_efficiency_drop_ratio
        self.harsh_decel_kmh_drop = harsh_decel_kmh_drop

    def detect(
        self,
        shipments: Iterable[ShipmentRecord],
        pings: Iterable[TelemetryPing],
    ) -> list[AnomalyAlert]:
        """Run all anomaly rules across shipments and return alerts sorted by severity & score."""
        pings_by_shipment: dict[str, list[TelemetryPing]] = defaultdict(list)
        for ping in pings:
            pings_by_shipment[ping.shipment_id].append(ping)

        alerts: list[AnomalyAlert] = []
        counter = 1

        def add_alert(
            shp: ShipmentRecord,
            anomaly_type: str,
            severity: str,
            score: float,
            timestamp: str,
            metric_value: float,
            threshold_value: float,
            reason: str,
            recommended_action: str,
        ) -> None:
            nonlocal counter
            alerts.append(
                AnomalyAlert(
                    alert_id=f"ANM-{counter:04d}",
                    shipment_id=shp.shipment_id,
                    vehicle_id=shp.vehicle_id,
                    route_id=shp.route_id,
                    anomaly_type=anomaly_type,
                    severity=severity,
                    score=round(min(100.0, max(0.0, score)), 1),
                    timestamp=timestamp,
                    metric_value=round(metric_value, 2),
                    threshold_value=round(threshold_value, 2),
                    reason=reason,
                    recommended_action=recommended_action,
                )
            )
            counter += 1

        for shp in shipments:
            ordered = sorted(
                pings_by_shipment.get(shp.shipment_id, []),
                key=lambda p: parse_iso_timestamp(p.timestamp),
            )
            if not ordered:
                if not is_shipment_on_time(shp):
                    add_alert(
                        shp,
                        anomaly_type="sla_delay",
                        severity="medium",
                        score=62.0,
                        timestamp=shp.actual_arrival or shp.sla_deadline,
                        metric_value=1.0,
                        threshold_value=0.0,
                        reason=f"Shipment {shp.shipment_id} breached SLA deadline without live GPS telemetry.",
                        recommended_action="Verify GPS transponder health and dispatch status with fleet supervisor.",
                    )
                continue

            # 1. Corridor / geofence deviation
            max_dev_ping = max(ordered, key=lambda p: p.corridor_deviation_km)
            if max_dev_ping.corridor_deviation_km > shp.corridor_radius_km:
                ratio = max_dev_ping.corridor_deviation_km / max(0.1, shp.corridor_radius_km)
                severity = "high" if ratio >= 1.5 else "medium"
                add_alert(
                    shp,
                    anomaly_type="route_deviation",
                    severity=severity,
                    score=min(95.0, 55.0 + (ratio - 1.0) * 35.0),
                    timestamp=max_dev_ping.timestamp,
                    metric_value=max_dev_ping.corridor_deviation_km,
                    threshold_value=shp.corridor_radius_km,
                    reason=(
                        f"Vehicle {shp.vehicle_id} drifted {max_dev_ping.corridor_deviation_km:.1f} km "
                        f"outside the {shp.corridor_radius_km:.1f} km {shp.route_id} corridor."
                    ),
                    recommended_action="Confirm toll/arterial detour with driver and re-verify ETA.",
                )

            # 2. Overspeeding
            fastest_ping = max(ordered, key=lambda p: p.speed_kmh)
            if fastest_ping.speed_kmh > shp.speed_limit_kmh:
                excess = fastest_ping.speed_kmh - shp.speed_limit_kmh
                severity = "high" if excess >= 15.0 else "medium"
                add_alert(
                    shp,
                    anomaly_type="overspeed",
                    severity=severity,
                    score=min(94.0, 52.0 + excess * 1.8),
                    timestamp=fastest_ping.timestamp,
                    metric_value=fastest_ping.speed_kmh,
                    threshold_value=shp.speed_limit_kmh,
                    reason=(
                        f"Recorded {fastest_ping.speed_kmh:.1f} km/h on {shp.route_id}, "
                        f"exceeding corridor limit of {shp.speed_limit_kmh:.1f} km/h."
                    ),
                    recommended_action="Issue in-cab speed coaching alert and review driver safety score.",
                )

            # 3. Cold-chain temperature excursion
            if (
                shp.target_temp_min_c is not None
                and shp.target_temp_max_c is not None
            ):
                excursions = [
                    p
                    for p in ordered
                    if p.cargo_temp_c is not None
                    and (
                        p.cargo_temp_c < shp.target_temp_min_c
                        or p.cargo_temp_c > shp.target_temp_max_c
                    )
                ]
                if excursions:
                    worst = max(
                        excursions,
                        key=lambda p: max(
                            (p.cargo_temp_c or 0.0) - shp.target_temp_max_c,
                            shp.target_temp_min_c - (p.cargo_temp_c or 0.0),
                        ),
                    )
                    temp = worst.cargo_temp_c if worst.cargo_temp_c is not None else 0.0
                    delta = max(
                        temp - shp.target_temp_max_c,
                        shp.target_temp_min_c - temp,
                    )
                    severity = "critical" if delta >= 2.5 else "high"
                    add_alert(
                        shp,
                        anomaly_type="cold_chain_excursion",
                        severity=severity,
                        score=min(99.0, 74.0 + delta * 5.0),
                        timestamp=worst.timestamp,
                        metric_value=temp,
                        threshold_value=shp.target_temp_max_c
                        if temp > shp.target_temp_max_c
                        else shp.target_temp_min_c,
                        reason=(
                            f"Cargo temperature reached {temp:.1f}°C outside target "
                            f"[{shp.target_temp_min_c:.1f}°C, {shp.target_temp_max_c:.1f}°C]."
                        ),
                        recommended_action="Inspect reefer compressor/door seal immediately and quarantine affected pallets on arrival.",
                    )

            # 4. Unscheduled idle dwell + harsh braking + fuel consumption anomaly
            unscheduled_idle_hours = 0.0
            idle_timestamp = ordered[0].timestamp
            total_dist_km = 0.0
            fuel_used_l = 0.0
            max_speed_drop = 0.0
            harsh_ts = ordered[0].timestamp

            for prev, curr in zip(ordered, ordered[1:]):
                dt_hours = max(
                    0.0,
                    (
                        parse_iso_timestamp(curr.timestamp)
                        - parse_iso_timestamp(prev.timestamp)
                    ).total_seconds()
                    / 3600.0,
                )
                total_dist_km += haversine_km(prev.lat, prev.lon, curr.lat, curr.lon)
                fuel_drop = prev.fuel_liters_remaining - curr.fuel_liters_remaining
                if fuel_drop > 0:
                    fuel_used_l += fuel_drop

                if (
                    curr.engine_on
                    and curr.speed_kmh <= IDLE_SPEED_THRESHOLD_KMH
                    and not curr.dwell_zone
                ):
                    unscheduled_idle_hours += dt_hours
                    idle_timestamp = curr.timestamp

                drop = prev.speed_kmh - curr.speed_kmh
                if drop > max_speed_drop:
                    max_speed_drop = drop
                    harsh_ts = curr.timestamp

            if unscheduled_idle_hours > self.max_idle_hours:
                severity = "high" if unscheduled_idle_hours >= 1.0 else "medium"
                add_alert(
                    shp,
                    anomaly_type="excessive_idle",
                    severity=severity,
                    score=min(92.0, 58.0 + unscheduled_idle_hours * 24.0),
                    timestamp=idle_timestamp,
                    metric_value=unscheduled_idle_hours,
                    threshold_value=self.max_idle_hours,
                    reason=(
                        f"Engine idled for {unscheduled_idle_hours:.2f} hrs outside authorized "
                        f"port/depot dwell zones on {shp.route_id}."
                    ),
                    recommended_action="Contact driver for congestion/staging cause and enforce engine-off idle policy.",
                )

            if max_speed_drop >= self.harsh_decel_kmh_drop:
                add_alert(
                    shp,
                    anomaly_type="harsh_deceleration",
                    severity="medium",
                    score=min(88.0, 50.0 + (max_speed_drop - self.harsh_decel_kmh_drop) * 0.9),
                    timestamp=harsh_ts,
                    metric_value=max_speed_drop,
                    threshold_value=self.harsh_decel_kmh_drop,
                    reason=(
                        f"Sharp speed drop of {max_speed_drop:.1f} km/h detected between telemetry pings."
                    ),
                    recommended_action="Check dashcam/telematics event for sudden traffic hazard or braking wear.",
                )

            if fuel_used_l > 0 and total_dist_km > 5.0:
                actual_kpl = total_dist_km / fuel_used_l
                min_acceptable_kpl = shp.expected_km_per_liter * self.fuel_efficiency_drop_ratio
                if actual_kpl < min_acceptable_kpl:
                    deficit_pct = (1.0 - actual_kpl / shp.expected_km_per_liter) * 100.0
                    severity = "high" if deficit_pct >= 40.0 else "medium"
                    add_alert(
                        shp,
                        anomaly_type="fuel_efficiency_drop",
                        severity=severity,
                        score=min(93.0, 55.0 + deficit_pct * 0.8),
                        timestamp=ordered[-1].timestamp,
                        metric_value=actual_kpl,
                        threshold_value=min_acceptable_kpl,
                        reason=(
                            f"Observed fuel economy {actual_kpl:.2f} km/L vs expected "
                            f"{shp.expected_km_per_liter:.2f} km/L ({deficit_pct:.0f}% worse)."
                        ),
                        recommended_action="Audit fuel tank receipts for siphoning/leakage and schedule injector check.",
                    )

            # 5. SLA delay / partial fulfillment
            if not is_shipment_on_time(shp):
                delay_hours = 0.0
                if shp.actual_arrival:
                    delay_hours = max(
                        0.0,
                        (
                            parse_iso_timestamp(shp.actual_arrival)
                            - parse_iso_timestamp(shp.sla_deadline)
                        ).total_seconds()
                        / 3600.0,
                    )
                severity = "high" if delay_hours >= 0.75 or not shp.damage_free else "medium"
                add_alert(
                    shp,
                    anomaly_type="sla_delay",
                    severity=severity,
                    score=min(90.0, 60.0 + delay_hours * 25.0),
                    timestamp=shp.actual_arrival or ordered[-1].timestamp,
                    metric_value=delay_hours,
                    threshold_value=0.0,
                    reason=(
                        f"Shipment arrived {delay_hours:.2f} hrs past SLA deadline "
                        f"({shp.origin} -> {shp.destination})."
                    ),
                    recommended_action="Rebalance departure dispatch buffer and review port gate congestion window.",
                )

        severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        alerts.sort(key=lambda a: (severity_rank.get(a.severity, 9), -a.score, a.alert_id))
        return alerts


def detect_shipment_anomalies(
    shipments: Iterable[ShipmentRecord],
    pings: Iterable[TelemetryPing],
) -> list[AnomalyAlert]:
    """Convenience wrapper using default AnomalyDetector thresholds."""
    return AnomalyDetector().detect(shipments, pings)
