import csv
import io
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


def run_planner(sites, assignments):
    return subprocess.run(
        [sys.executable, str(ROOT / "planner.py"), str(sites), str(assignments)],
        capture_output=True, text=True,
    )


class PlannerTests(unittest.TestCase):
    def test_two_site_example(self):
        result = run_planner(ROOT / "examples/sites.csv", ROOT / "examples/assignments.csv")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stderr, "")
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(
            [(r["device"], r["old_ip"], r["new_ip"], r["status"], r["issues"]) for r in rows],
            [
                ("east-access-01", "192.0.2.20", "198.51.100.20", "ready", ""),
                ("east-core-01", "192.0.2.12", "198.51.100.12", "blocked", "collision"),
                ("east-gateway", "192.0.2.1", "198.51.100.1", "blocked", "reserved_destination"),
                ("east-sensor", "192.0.2.63", "198.51.100.63", "blocked", "reserved_destination"),
                ("east-camera", "192.0.2.80", "", "blocked", "does_not_fit"),
                ("west-core-01", "203.0.113.12", "198.51.100.12", "blocked", "collision"),
                ("west-access-01", "203.0.113.30", "198.51.100.30", "ready", ""),
            ],
        )

    def run_fixture(self, sites, assignments):
        with TemporaryDirectory() as directory:
            site_path = Path(directory) / "sites.csv"
            inventory = Path(directory) / "inventory.csv"
            site_path.write_text("site,old_subnet,new_subnet,reserved_ips\n" + sites, encoding="utf-8")
            inventory.write_text("site,device,old_ip\n" + assignments, encoding="utf-8")
            return run_planner(site_path, inventory)

    def test_point_to_point_and_host_routes(self):
        result = self.run_fixture(
            "link,192.0.2.0/31,198.51.100.0/31,\nhost,192.0.2.3/32,203.0.113.9/32,\n",
            "link,router-a,192.0.2.0\nlink,router-b,192.0.2.1\nhost,lo0,192.0.2.3\n",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual([r["new_ip"] for r in rows], ["198.51.100.0", "198.51.100.1", "203.0.113.9"])
        self.assertTrue(all(r["status"] == "ready" for r in rows))

    def test_collision_and_reservation_can_both_apply(self):
        result = self.run_fixture(
            "east,192.0.2.0/24,198.51.100.0/26,198.51.100.5\n",
            "east,a,192.0.2.5\neast,b,192.0.2.5\neast,c,192.0.2.0\neast,d,203.0.113.5\n",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(
            [r["issues"] for r in rows],
            ["reserved_destination;collision", "reserved_destination;collision", "reserved_source", "outside_source"],
        )

    def test_invalid_plan_leaves_stdout_empty(self):
        result = self.run_fixture(
            "east,192.0.2.0/24,198.51.100.0/26,198.51.100.70\n",
            "east,a,192.0.2.5\n",
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("sites.csv:2: reserved addresses must be inside", result.stderr)

    def test_unknown_site_leaves_stdout_empty(self):
        result = self.run_fixture(
            "east,192.0.2.0/24,198.51.100.0/26,\n",
            "east,a,192.0.2.5\nwest,b,192.0.2.6\n",
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("inventory.csv:3: unknown site 'west'", result.stderr)

    def test_malformed_assignment_csv_reports_input_error(self):
        cases = (
            (b"wrong,device,old_ip\n", "expected columns site, device, old_ip"),
            (b"site,device,old_ip\n\n", "no data rows found"),
            (b"site,device,old_ip\neast,router\n", ":2: expected 3 fields, found 2"),
            (b'site,device,old_ip\neast,"router\n', ":2: invalid CSV"),
            (b"site,device,old_ip\neast,router\xff,192.0.2.5\n", "expected UTF-8 CSV"),
            (b"site,device,old_ip\nlab-east,,192.0.2.5\n", ":2: device is required"),
        )
        with TemporaryDirectory() as directory:
            assignments = Path(directory) / "assignments.csv"
            for contents, diagnostic in cases:
                with self.subTest(diagnostic=diagnostic):
                    assignments.write_bytes(contents)
                    result = run_planner(ROOT / "examples/sites.csv", assignments)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(diagnostic, result.stderr)

    def test_missing_and_duplicate_site_names(self):
        cases = (
            (",192.0.2.0/24,198.51.100.0/26,\n", ":2: site is required"),
            ("east,192.0.2.0/24,198.51.100.0/26,\n"
             "east,203.0.113.0/24,198.51.100.64/26,\n", ":3: duplicate site 'east'"),
        )
        for sites, diagnostic in cases:
            with self.subTest(diagnostic=diagnostic):
                result = self.run_fixture(sites, "east,router,192.0.2.5\n")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(diagnostic, result.stderr)
