import json
import tempfile
import unittest
from pathlib import Path

from fleet_copilot.ingest import (
    build_surabaya_demo_dataset,
    load_shipments_json,
    load_telemetry_csv,
    load_telemetry_json,
)


class TestIngest(unittest.TestCase):
    def test_demo_dataset_contains_expected_surabaya_corridors(self) -> None:
        shipments, pings = build_surabaya_demo_dataset()
        self.assertEqual(len(shipments), 5)
        self.assertGreaterEqual(len(pings), 20)
        route_ids = {s.route_id for s in shipments}
        self.assertIn("PERAK-SIER", route_ids)
        self.assertIn("PERAK-PASURUAN", route_ids)
        self.assertIn("PERAK-GRESIK", route_ids)

    def test_load_shipments_and_telemetry_json_and_csv(self) -> None:
        shipments, pings = build_surabaya_demo_dataset()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            shp_file = tmp / "shipments.json"
            shp_file.write_text(
                json.dumps({"shipments": [s.to_dict() for s in shipments]}),
                encoding="utf-8",
            )
            loaded_shp = load_shipments_json(shp_file)
            self.assertEqual(len(loaded_shp), len(shipments))
            self.assertEqual(loaded_shp[0].shipment_id, shipments[0].shipment_id)

            tel_json = tmp / "telemetry.json"
            tel_json.write_text(
                json.dumps([p.to_dict() for p in pings]),
                encoding="utf-8",
            )
            loaded_pings = load_telemetry_json(tel_json)
            self.assertEqual(len(loaded_pings), len(pings))

            tel_csv = tmp / "telemetry.csv"
            headers = "vehicle_id,shipment_id,timestamp,lat,lon,speed_kmh,fuel_liters_remaining,engine_on,cargo_temp_c,corridor_deviation_km,dwell_zone\n"
            row = "TRK-01,SHP-1,2026-12-16T08:00:00+07:00,-7.2015,112.7340,42.5,100.0,true,,0.2,\n"
            tel_csv.write_text(headers + row, encoding="utf-8")
            csv_pings = load_telemetry_csv(tel_csv)
            self.assertEqual(len(csv_pings), 1)
            self.assertTrue(csv_pings[0].engine_on)
            self.assertIsNone(csv_pings[0].cargo_temp_c)

    def test_invalid_json_shape_raises_value_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad = Path(tmpdir) / "bad.json"
            bad.write_text('{"unexpected": 123}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_shipments_json(bad)
            with self.assertRaises(ValueError):
                load_telemetry_json(bad)


if __name__ == "__main__":
    unittest.main()
