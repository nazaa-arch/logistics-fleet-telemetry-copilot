"""CLI entrypoint for Logistics & Fleet Telemetry AI Copilot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .anomaly_detector import detect_shipment_anomalies
from .ingest import (
    build_surabaya_demo_dataset,
    load_shipments_json,
    load_telemetry_csv,
    load_telemetry_json,
)
from .models import CopilotBriefing, ShipmentRecord, TelemetryPing
from .route_analytics import analyze_routes
from .scor import CopilotAdvisor, compute_scor_summary


def run_pipeline(
    shipments_path: str | None = None,
    telemetry_path: str | None = None,
    demo: bool = False,
) -> tuple[list[ShipmentRecord], list[TelemetryPing], CopilotBriefing, CopilotAdvisor]:
    """Load data (or demo), run route analytics + anomaly detection + SCOR summary."""
    if demo or (not shipments_path and not telemetry_path):
        shipments, pings = build_surabaya_demo_dataset()
    else:
        if not shipments_path or not telemetry_path:
            raise ValueError("Provide both --shipments and --telemetry, or pass --demo.")
        shipments = load_shipments_json(shipments_path)
        t_path = Path(telemetry_path)
        if t_path.suffix.lower() == ".csv":
            pings = load_telemetry_csv(t_path)
        else:
            pings = load_telemetry_json(t_path)

    routes = analyze_routes(shipments, pings)
    anomalies = detect_shipment_anomalies(shipments, pings)
    scor = compute_scor_summary(shipments, pings, routes, anomalies)
    advisor = CopilotAdvisor(routes, anomalies, scor)
    briefing = advisor.generate_briefing()
    return shipments, pings, briefing, advisor


def _format_text_report(briefing: CopilotBriefing) -> str:
    scor = briefing.scor_summary
    lines = [
        "=" * 72,
        "LOGISTICS & FLEET TELEMETRY AI COPILOT — EXECUTIVE BRIEFING",
        "=" * 72,
        briefing.headline,
        "",
        "SCOR PERFORMANCE SCORECARD",
        f"  Overall SCOR Index      : {scor.overall_scor_index}/100",
        f"  Perfect Order Fulfill.  : {scor.perfect_order_fulfillment_pct}% (OTIF: {scor.on_time_in_full_pct}%)",
        f"  Damage-Free Delivery    : {scor.damage_free_delivery_pct}%",
        f"  Order Cycle Time        : {scor.order_fulfillment_cycle_hours:.2f} hrs (Avg Dwell: {scor.avg_dwell_hours:.2f} hrs)",
        f"  Reroute Agility Score   : {scor.reroute_agility_score}/100",
        f"  Fleet Utilization       : {scor.fleet_utilization_pct}%",
        f"  Cost per km             : IDR {scor.cost_per_km_idr:,.0f}",
        f"  Idle Fuel Waste Cost    : IDR {scor.idle_waste_cost_idr:,.0f}",
        "",
        "ROUTE ANALYTICS",
    ]
    for r in briefing.route_metrics:
        lines.append(
            f"  - {r.route_id:<15} | Score {r.route_efficiency_score:>5.1f} | "
            f"OT {r.on_time_rate_pct:>5.1f}% | {r.actual_km_per_liter:>4.2f} km/L | "
            f"Idle {r.idle_ratio_pct:>4.1f}% (IDR {r.idle_fuel_cost_idr:,.0f})"
        )

    lines.append("")
    lines.append(f"DETECTED ANOMALIES ({len(briefing.anomalies)})")
    for a in briefing.anomalies:
        lines.append(
            f"  - [{a.severity.upper():<8}] {a.shipment_id} | {a.anomaly_type:<21} | "
            f"Score {a.score:>4.1f} | {a.reason}"
        )

    lines.append("")
    lines.append("COPILOT TOP PRIORITIES")
    for idx, item in enumerate(briefing.top_priorities, start=1):
        lines.append(f"  {idx}. {item}")
    lines.append("=" * 72)
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fleet-copilot",
        description="Logistics & Fleet Telemetry AI Copilot CLI (Route Analytics, Anomaly Detection, SCOR).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd in ("analyze", "anomalies", "scor", "export-web"):
        p = sub.add_parser(cmd)
        p.add_argument("--shipments", help="Path to shipments JSON file.")
        p.add_argument("--telemetry", help="Path to telemetry JSON or CSV file.")
        p.add_argument("--demo", action="store_true", help="Use built-in Surabaya fleet demo dataset.")
        if cmd in ("analyze", "anomalies", "scor"):
            p.add_argument("--format", choices=["text", "json"], default="text")
        if cmd == "anomalies":
            p.add_argument(
                "--severity",
                choices=["all", "critical", "high", "medium", "low"],
                default="all",
            )
        if cmd in ("analyze", "export-web"):
            p.add_argument("--out", help="Write JSON output to file path.")

    ask_p = sub.add_parser("ask", help="Ask the AI copilot a question about fleet telemetry.")
    ask_p.add_argument("question", help="Operational question in English or Indonesian.")
    ask_p.add_argument("--shipments", help="Path to shipments JSON file.")
    ask_p.add_argument("--telemetry", help="Path to telemetry JSON or CSV file.")
    ask_p.add_argument("--demo", action="store_true", help="Use built-in Surabaya fleet demo dataset.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        shipments, pings, briefing, advisor = run_pipeline(
            shipments_path=getattr(args, "shipments", None),
            telemetry_path=getattr(args, "telemetry", None),
            demo=getattr(args, "demo", False),
        )
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.command == "analyze":
        payload = briefing.to_dict()
        if args.out:
            Path(args.out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            print(_format_text_report(briefing))
        return 0

    if args.command == "anomalies":
        filtered = (
            briefing.anomalies
            if args.severity == "all"
            else [a for a in briefing.anomalies if a.severity == args.severity]
        )
        if args.format == "json":
            print(json.dumps([a.to_dict() for a in filtered], indent=2))
        else:
            if not filtered:
                print("No matching anomalies.")
            for a in filtered:
                print(
                    f"[{a.severity.upper()}] {a.alert_id} {a.shipment_id} ({a.vehicle_id}) - "
                    f"{a.anomaly_type}: {a.reason} | Action: {a.recommended_action}"
                )
        return 0

    if args.command == "scor":
        if args.format == "json":
            print(json.dumps(briefing.scor_summary.to_dict(), indent=2))
        else:
            print(_format_text_report(briefing))
        return 0

    if args.command == "ask":
        print(advisor.ask(args.question))
        return 0

    if args.command == "export-web":
        snapshot = {
            "shipments": [s.to_dict() for s in shipments],
            "pings": [p.to_dict() for p in pings],
            "briefing": briefing.to_dict(),
        }
        out_path = Path(args.out or "src/data/telemetry-snapshot.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        print(f"Exported web telemetry snapshot to {out_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
