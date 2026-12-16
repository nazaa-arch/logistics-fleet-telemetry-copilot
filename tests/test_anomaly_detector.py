import unittest

from fleet_copilot.anomaly_detector import AnomalyDetector, detect_shipment_anomalies
from fleet_copilot.ingest import build_surabaya_demo_dataset
from fleet_copilot.models import ShipmentRecord, TelemetryPing


class TestAnomalyDetector(unittest.TestCase):
    def test_demo_dataset_detects_critical_cold_chain_and_idle_anomalies(self) -> None:
        shipments, pings = build_surabaya_demo_dataset()
        alerts = detect_shipment_anomalies(shipments, pings)
        types = {a.anomaly_type for a in alerts}
        self.assertIn("cold_chain_excursion", types)
        self.assertIn("route_deviation", types)
        self.assertIn("excessive_idle", types)
        self.assertIn("overspeed", types)
        self.assertIn("sla_delay", types)
        self.assertEqual(alerts[0].severity, "critical")

    def test_clean_shipment_produces_zero_anomalies(self) -> None:
        shp = ShipmentRecord(
            shipment_id="SHP-CLEAN",
            vehicle_id="TRK-CLEAN",
            route_id="PERAK-SIER",
            origin="Tanjung Perak",
            destination="SIER",
            planned_distance_km=15.0,
            planned_duration_hours=1.0,
            sla_deadline="2026-12-16T10:00:00+07:00",
            actual_arrival="2026-12-16T09:40:00+07:00",
            status="delivered",
            expected_km_per_liter=3.0,
            speed_limit_kmh=70.0,
            corridor_radius_km=2.0,
        )
        pings = [
            TelemetryPing("TRK-CLEAN", "SHP-CLEAN", "2026-12-16T09:00:00+07:00", -7.2015, 112.7340, 45.0, 100.0, True, None, 0.1, "Gate"),
            TelemetryPing("TRK-CLEAN", "SHP-CLEAN", "2026-12-16T09:35:00+07:00", -7.3310, 112.7685, 40.0, 95.5, True, None, 0.2, "Gate"),
        ]
        alerts = AnomalyDetector().detect([shp], pings)
        self.assertEqual(alerts, [])

    def test_harsh_deceleration_and_fuel_efficiency_drop(self) -> None:
        shp = ShipmentRecord(
            shipment_id="SHP-FUEL",
            vehicle_id="TRK-FUEL",
            route_id="WARU-MALANG",
            origin="Waru",
            destination="Malang",
            planned_distance_km=20.0,
            planned_duration_hours=1.0,
            sla_deadline="2026-12-16T12:00:00+07:00",
            actual_arrival="2026-12-16T11:30:00+07:00",
            status="delivered",
            expected_km_per_liter=4.0,
            speed_limit_kmh=90.0,
        )
        pings = [
            TelemetryPing("TRK-FUEL", "SHP-FUEL", "2026-12-16T10:00:00+07:00", -7.3560, 112.7280, 75.0, 150.0, True, None, 0.1, ""),
            TelemetryPing("TRK-FUEL", "SHP-FUEL", "2026-12-16T10:30:00+07:00", -7.4560, 112.7280, 15.0, 130.0, True, None, 0.1, ""),
        ]
        alerts = AnomalyDetector().detect([shp], pings)
        types = {a.anomaly_type for a in alerts}
        self.assertIn("harsh_deceleration", types)
        self.assertIn("fuel_efficiency_drop", types)


if __name__ == "__main__":
    unittest.main()
