"""SCOR performance scorecard computation and natural-language AI copilot advisor."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from .models import (
    AnomalyAlert,
    CopilotBriefing,
    RouteMetrics,
    ScorSummary,
    ShipmentRecord,
    TelemetryPing,
)
from .route_analytics import is_shipment_on_time, parse_iso_timestamp


def compute_scor_summary(
    shipments: Iterable[ShipmentRecord],
    pings: Iterable[TelemetryPing],
    route_metrics: Iterable[RouteMetrics],
    anomalies: Iterable[AnomalyAlert],
) -> ScorSummary:
    """Compute SCOR Reliability, Responsiveness, Agility, Cost, and Asset Management KPIs."""
    shipment_list = list(shipments)
    route_list = list(route_metrics)
    anomaly_list = list(anomalies)
    pings_by_shipment: dict[str, list[TelemetryPing]] = defaultdict(list)
    for ping in pings:
        pings_by_shipment[ping.shipment_id].append(ping)

    total_shipments = len(shipment_list)
    if total_shipments == 0:
        return ScorSummary(
            perfect_order_fulfillment_pct=0.0,
            on_time_in_full_pct=0.0,
            damage_free_delivery_pct=0.0,
            order_fulfillment_cycle_hours=0.0,
            avg_dwell_hours=0.0,
            reroute_agility_score=0.0,
            cost_per_km_idr=0.0,
            total_fuel_cost_idr=0.0,
            idle_waste_cost_idr=0.0,
            fleet_utilization_pct=0.0,
            overall_scor_index=0.0,
            total_shipments=0,
            total_anomalies=len(anomaly_list),
            critical_anomalies=sum(1 for a in anomaly_list if a.severity == "critical"),
        )

    otif_count = 0
    damage_free_count = 0
    perfect_count = 0
    cycle_hours_list: list[float] = []
    total_operating_cost = 0.0
    total_fuel_cost = 0.0

    for shp in shipment_list:
        on_time = is_shipment_on_time(shp)
        in_full = shp.cargo_units_delivered >= shp.cargo_units_ordered
        if on_time and in_full:
            otif_count += 1
        if shp.damage_free:
            damage_free_count += 1
        if on_time and in_full and shp.damage_free:
            perfect_count += 1

        shp_pings = sorted(
            pings_by_shipment.get(shp.shipment_id, []),
            key=lambda p: parse_iso_timestamp(p.timestamp),
        )
        if shp_pings and shp.actual_arrival:
            cycle_h = max(
                0.0,
                (
                    parse_iso_timestamp(shp.actual_arrival)
                    - parse_iso_timestamp(shp_pings[0].timestamp)
                ).total_seconds()
                / 3600.0,
            )
            cycle_hours_list.append(cycle_h)
        elif len(shp_pings) >= 2:
            cycle_h = max(
                0.0,
                (
                    parse_iso_timestamp(shp_pings[-1].timestamp)
                    - parse_iso_timestamp(shp_pings[0].timestamp)
                ).total_seconds()
                / 3600.0,
            )
            cycle_hours_list.append(cycle_h)
        else:
            cycle_hours_list.append(shp.planned_duration_hours)

        total_operating_cost += shp.operating_cost_idr

    # Use route metrics for fuel, distance, utilization, dwell
    total_distance = sum(r.total_distance_km for r in route_list)
    total_active_hours = sum(r.active_hours for r in route_list)
    total_idle_hours = sum(r.idle_hours for r in route_list)
    idle_waste_cost = sum(r.idle_fuel_cost_idr for r in route_list)

    # Fuel cost from route fuel consumption weighted by average IDR/L
    avg_fuel_price = (
        sum(s.fuel_cost_per_liter_idr for s in shipment_list) / total_shipments
    )
    total_fuel_cost = sum(r.fuel_consumed_liters for r in route_list) * avg_fuel_price
    if total_operating_cost == 0.0:
        total_operating_cost = total_fuel_cost

    pof_pct = (perfect_count / total_shipments) * 100.0
    otif_pct = (otif_count / total_shipments) * 100.0
    damage_free_pct = (damage_free_count / total_shipments) * 100.0
    avg_cycle_hours = (
        sum(cycle_hours_list) / len(cycle_hours_list) if cycle_hours_list else 0.0
    )
    avg_dwell = (
        sum(r.avg_dwell_hours * r.shipment_count for r in route_list) / total_shipments
        if route_list
        else 0.0
    )

    total_hours = total_active_hours + total_idle_hours
    utilization_pct = (total_active_hours / total_hours * 100.0) if total_hours > 0 else 0.0
    cost_per_km = (total_operating_cost / total_distance) if total_distance > 0 else 0.0

    critical_count = sum(1 for a in anomaly_list if a.severity == "critical")
    high_count = sum(1 for a in anomaly_list if a.severity == "high")
    reroute_agility = max(
        0.0,
        min(
            100.0,
            100.0 - critical_count * 15.0 - high_count * 6.0 - (100.0 - utilization_pct) * 0.25,
        ),
    )

    # Weighted SCOR Composite Index (0-100)
    responsiveness_score = max(0.0, min(100.0, 100.0 - max(0.0, avg_cycle_hours - 1.5) * 12.0))
    cost_efficiency_score = max(
        0.0,
        min(100.0, 100.0 - ((idle_waste_cost / max(1.0, total_fuel_cost)) * 150.0)),
    )
    overall_index = (
        0.30 * pof_pct
        + 0.20 * responsiveness_score
        + 0.15 * reroute_agility
        + 0.15 * cost_efficiency_score
        + 0.20 * utilization_pct
    )

    return ScorSummary(
        perfect_order_fulfillment_pct=round(pof_pct, 1),
        on_time_in_full_pct=round(otif_pct, 1),
        damage_free_delivery_pct=round(damage_free_pct, 1),
        order_fulfillment_cycle_hours=round(avg_cycle_hours, 2),
        avg_dwell_hours=round(avg_dwell, 2),
        reroute_agility_score=round(reroute_agility, 1),
        cost_per_km_idr=round(cost_per_km, 0),
        total_fuel_cost_idr=round(total_fuel_cost, 0),
        idle_waste_cost_idr=round(idle_waste_cost, 0),
        fleet_utilization_pct=round(utilization_pct, 1),
        overall_scor_index=round(overall_index, 1),
        total_shipments=total_shipments,
        total_anomalies=len(anomaly_list),
        critical_anomalies=critical_count,
    )


class CopilotAdvisor:
    """Deterministic operational AI copilot over route metrics, anomalies, and SCOR KPIs."""

    def __init__(
        self,
        route_metrics: list[RouteMetrics],
        anomalies: list[AnomalyAlert],
        scor_summary: ScorSummary,
    ) -> None:
        self.route_metrics = route_metrics
        self.anomalies = anomalies
        self.scor_summary = scor_summary

    def generate_briefing(self) -> CopilotBriefing:
        """Produce an executive SCOR briefing and prioritized action items."""
        scor = self.scor_summary
        worst_route = (
            min(self.route_metrics, key=lambda r: r.route_efficiency_score)
            if self.route_metrics
            else None
        )
        best_route = (
            max(self.route_metrics, key=lambda r: r.route_efficiency_score)
            if self.route_metrics
            else None
        )
        highest_idle_route = (
            max(self.route_metrics, key=lambda r: r.idle_fuel_cost_idr)
            if self.route_metrics
            else None
        )

        priorities: list[str] = []
        critical_or_high = [
            a for a in self.anomalies if a.severity in {"critical", "high"}
        ]
        for alert in critical_or_high[:3]:
            priorities.append(
                f"[{alert.severity.upper()}] {alert.shipment_id} ({alert.vehicle_id}): "
                f"{alert.reason} -> {alert.recommended_action}"
            )

        if highest_idle_route and highest_idle_route.idle_fuel_cost_idr > 0:
            priorities.append(
                f"Curb idle fuel waste on {highest_idle_route.route_id} "
                f"(IDR {highest_idle_route.idle_fuel_cost_idr:,.0f} wasted across "
                f"{highest_idle_route.idle_hours:.2f} idle hrs)."
            )

        if not priorities:
            priorities.append("All corridors operating within normal telemetry and SCOR targets.")

        headline = (
            f"SCOR Index {scor.overall_scor_index}/100 | "
            f"POF {scor.perfect_order_fulfillment_pct}% | "
            f"{scor.total_anomalies} anomalies ({scor.critical_anomalies} critical)"
        )

        parts = [
            f"Fleet processed {scor.total_shipments} shipments with Perfect Order Fulfillment at "
            f"{scor.perfect_order_fulfillment_pct}% (OTIF {scor.on_time_in_full_pct}%) and "
            f"average cycle time {scor.order_fulfillment_cycle_hours:.2f} hrs.",
            f"Fleet utilization stands at {scor.fleet_utilization_pct}% with idle fuel waste costing "
            f"IDR {scor.idle_waste_cost_idr:,.0f}.",
        ]
        if worst_route and best_route and worst_route.route_id != best_route.route_id:
            parts.append(
                f"Top corridor: {best_route.route_id} ({best_route.route_efficiency_score}/100). "
                f"Priority turnaround corridor: {worst_route.route_id} ({worst_route.route_efficiency_score}/100)."
            )

        return CopilotBriefing(
            headline=headline,
            scor_summary=scor,
            route_metrics=list(self.route_metrics),
            anomalies=list(self.anomalies),
            top_priorities=priorities,
            narrative_summary=" ".join(parts),
        )

    def ask(self, question: str) -> str:
        """Answer natural-language operational questions grounded in computed telemetry."""
        q = question.strip().lower()
        if not q:
            return self.generate_briefing().narrative_summary

        if any(k in q for k in ("idle", "fuel", "waste", "solar", "bbm", "cost")):
            if not self.route_metrics:
                return "No route telemetry is available to analyze fuel or idle waste."
            worst_idle = max(self.route_metrics, key=lambda r: r.idle_fuel_cost_idr)
            return (
                f"Total fleet fuel cost is IDR {self.scor_summary.total_fuel_cost_idr:,.0f}, "
                f"with IDR {self.scor_summary.idle_waste_cost_idr:,.0f} lost to engine idling. "
                f"Highest idle waste is on {worst_idle.route_id} ({worst_idle.origin} -> {worst_idle.destination}) "
                f"at {worst_idle.idle_hours:.2f} idle hrs (IDR {worst_idle.idle_fuel_cost_idr:,.0f})."
            )

        if any(k in q for k in ("cold", "temp", "suhu", "reefer", "critical", "kritis")):
            cold_or_crit = [
                a
                for a in self.anomalies
                if a.severity == "critical" or a.anomaly_type == "cold_chain_excursion"
            ]
            if not cold_or_crit:
                return "No critical or cold-chain temperature anomalies are currently active."
            lines = [
                f"- {a.shipment_id} ({a.vehicle_id}, {a.severity.upper()}): {a.reason} Action: {a.recommended_action}"
                for a in cold_or_crit
            ]
            return "Active critical / cold-chain alerts:\n" + "\n".join(lines)

        if any(k in q for k in ("scor", "otif", "reliability", "sla", "summary", "performa")):
            s = self.scor_summary
            return (
                f"SCOR Scorecard Summary: Overall Index {s.overall_scor_index}/100 | "
                f"Perfect Order Fulfillment {s.perfect_order_fulfillment_pct}% | "
                f"OTIF {s.on_time_in_full_pct}% | Damage-Free {s.damage_free_delivery_pct}% | "
                f"Cycle Time {s.order_fulfillment_cycle_hours:.2f} hrs | "
                f"Cost/km IDR {s.cost_per_km_idr:,.0f} | Fleet Utilization {s.fleet_utilization_pct}%."
            )

        if any(k in q for k in ("route", "corridor", "rute", "best", "worst", "lambat", "delay")):
            if not self.route_metrics:
                return "No route corridors found in the dataset."
            ranked = sorted(self.route_metrics, key=lambda r: r.route_efficiency_score)
            worst = ranked[0]
            best = ranked[-1]
            return (
                f"Lowest-scoring corridor is {worst.route_id} (efficiency {worst.route_efficiency_score}/100, "
                f"on-time {worst.on_time_rate_pct}%, idle ratio {worst.idle_ratio_pct}%). "
                f"Best-performing corridor is {best.route_id} (efficiency {best.route_efficiency_score}/100, "
                f"on-time {best.on_time_rate_pct}%)."
            )

        if any(k in q for k in ("anomaly", "anomalies", "alert", "anomali")):
            if not self.anomalies:
                return "Zero anomalies detected across all monitored shipments."
            top = self.anomalies[:4]
            lines = [
                f"- [{a.severity.upper()}] {a.shipment_id} ({a.anomaly_type}): {a.reason}"
                for a in top
            ]
            return f"Detected {len(self.anomalies)} anomalies. Top alerts:\n" + "\n".join(lines)

        briefing = self.generate_briefing()
        return f"{briefing.headline}. {briefing.narrative_summary}"
