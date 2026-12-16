import unittest

from fleet_copilot.ingest import build_surabaya_demo_dataset
from fleet_copilot.models import ShipmentRecord
from fleet_copilot.route_analytics import analyze_routes, haversine_km


class TestRouteAnalytics(unittest.TestCase):
    def test_haversine_distance_surabaya_perak_to_sier(self) -> None:
        # Approximate straight-line distance from Tanjung Perak (-7.2015, 112.7340)
        # to Rungkut SIER (-7.3310, 112.7685) is ~14.9 km.
        dist = haversine_km(-7.2015, 112.7340, -7.3310, 112.7685)
        self.assertGreater(dist, 13.5)
        self.assertLess(dist, 16.5)

    def test_analyze_routes_on_demo_dataset(self) -> None:
        shipments, pings = build_surabaya_demo_dataset()
        routes = analyze_routes(shipments, pings)
        self.assertEqual(len(routes), 5)
        by_id = {r.route_id: r for r in routes}

        gresik = by_id["PERAK-GRESIK"]
        self.assertGreater(gresik.idle_hours, 0.5)
        self.assertGreater(gresik.idle_fuel_cost_idr, 0.0)
        self.assertEqual(gresik.on_time_rate_pct, 0.0)

        sier = by_id["PERAK-SIER"]
        self.assertEqual(sier.on_time_rate_pct, 100.0)
        self.assertGreater(sier.route_efficiency_score, gresik.route_efficiency_score)

    def test_route_analytics_without_pings_uses_planned_distance(self) -> None:
        shp = ShipmentRecord(
            shipment_id="SHP-EMPTY-1",
            vehicle_id="TRK-99",
            route_id="TEST-CORRIDOR",
            origin="Origin A",
            destination="Dest B",
            planned_distance_km=45.0,
            planned_duration_hours=1.5,
            sla_deadline="2026-12-16T12:00:00+07:00",
            actual_arrival="2026-12-16T11:50:00+07:00",
            status="delivered",
        )
        routes = analyze_routes([shp], [])
        self.assertEqual(len(routes), 1)
        self.assertEqual(routes[0].total_distance_km, 45.0)
        self.assertEqual(routes[0].fuel_consumed_liters, 0.0)


if __name__ == "__main__":
    unittest.main()
