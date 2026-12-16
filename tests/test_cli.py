import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from fleet_copilot.cli import main


class TestCli(unittest.TestCase):
    def test_analyze_demo_json_and_export_web(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["analyze", "--demo", "--format", "json"])
        self.assertEqual(code, 0)
        payload = json.loads(buf.getvalue())
        self.assertIn("scor_summary", payload)
        self.assertEqual(len(payload["route_metrics"]), 5)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "snapshot.json"
            with redirect_stdout(io.StringIO()):
                export_code = main(["export-web", "--demo", "--out", str(out_path)])
            self.assertEqual(export_code, 0)
            self.assertTrue(out_path.exists())
            snapshot = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(len(snapshot["shipments"]), 5)

    def test_anomalies_filter_and_ask_command(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["anomalies", "--demo", "--severity", "critical", "--format", "json"])
        self.assertEqual(code, 0)
        critical = json.loads(buf.getvalue())
        self.assertTrue(all(item["severity"] == "critical" for item in critical))

        ask_buf = io.StringIO()
        with redirect_stdout(ask_buf):
            ask_code = main(["ask", "--demo", "Which corridor is worst?"])
        self.assertEqual(ask_code, 0)
        self.assertIn("Lowest-scoring corridor", ask_buf.getvalue())

    def test_missing_file_returns_nonzero_exit(self) -> None:
        code = main(["analyze", "--shipments", "missing.json", "--telemetry", "missing.csv"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
