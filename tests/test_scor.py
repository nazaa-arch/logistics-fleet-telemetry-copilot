import unittest

from fleet_copilot.anomaly_detector import detect_shipment_anomalies
from fleet_copilot.ingest import build_surabaya_demo_dataset
from fleet_copilot.route_analytics import analyze_routes
from fleet_copilot.scor import CopilotAdvisor, compute_scor_summary


class TestScorAndCopilot(unittest.TestCase):
    def test_scor_summary_metrics_and_copilot_qa(self) -> None:
        shipments, pings = build_surabaya_demo_dataset()
        routes = analyze_routes(shipments, pings)
        anomalies = detect_shipment_anomalies(shipments, pings)
        scor = compute_scor_summary(shipments, pings, routes, anomalies)

        self.assertEqual(scor.total_shipments, 5)
        self.assertEqual(scor.perfect_order_fulfillment_pct, 60.0)
        self.assertEqual(scor.on_time_in_full_pct, 60.0)
        self.assertEqual(scor.damage_free_delivery_pct, 80.0)
        self.assertGreater(scor.overall_scor_index, 0.0)
        self.assertLessEqual(scor.overall_scor_index, 100.0)

        advisor = CopilotAdvisor(routes, anomalies, scor)
        briefing = advisor.generate_briefing()
        self.assertIn("SCOR Index", briefing.headline)
        self.assertGreater(len(briefing.top_priorities), 0)

        fuel_answer = advisor.ask("Which route has the highest idle fuel waste?")
        self.assertIn("PERAK-GRESIK", fuel_answer)

        cold_answer = advisor.ask("Show critical cold-chain alerts")
        self.assertIn("SHP-SBY-102", cold_answer)

        scor_answer = advisor.ask("Summarize SCOR performance")
        self.assertIn("Overall Index", scor_answer)

    def test_empty_shipments_scor_returns_zeros(self) -> None:
        scor = compute_scor_summary([], [], [], [])
        self.assertEqual(scor.total_shipments, 0)
        self.assertEqual(scor.overall_scor_index, 0.0)


if __name__ == "__main__":
    unittest.main()
