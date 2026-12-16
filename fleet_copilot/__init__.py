"""Logistics & Fleet Telemetry AI Copilot package."""

from .anomaly_detector import AnomalyDetector, detect_shipment_anomalies
from .ingest import (
    build_surabaya_demo_dataset,
    load_shipments_json,
    load_telemetry_csv,
    load_telemetry_json,
)
from .models import (
    AnomalyAlert,
    CopilotBriefing,
    RouteMetrics,
    ScorSummary,
    ShipmentRecord,
    TelemetryPing,
)
from .route_analytics import analyze_routes, haversine_km
from .scor import CopilotAdvisor, compute_scor_summary

__all__ = [
    "AnomalyAlert",
    "AnomalyDetector",
    "CopilotAdvisor",
    "CopilotBriefing",
    "RouteMetrics",
    "ScorSummary",
    "ShipmentRecord",
    "TelemetryPing",
    "analyze_routes",
    "build_surabaya_demo_dataset",
    "compute_scor_summary",
    "detect_shipment_anomalies",
    "haversine_km",
    "load_shipments_json",
    "load_telemetry_csv",
    "load_telemetry_json",
]

__version__ = "0.1.0"
