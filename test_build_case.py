import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import build_case


class CaseTest(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.base = Path(private.name)
        self.links = self.base / "links.csv"
        self.links.write_text(
            "child_id,child_name,parent_id,parent_name,verification_status,evidence_ids\n"
            "A,Example,B,Left,family_reported,a1\n"
            "A,Example,C,Right,candidate,unknown\n"
            "B,Left,D,Shared,documented,A2\n"
            "C,Right,D,Shared,candidate,\n"
            "X,Other,Y,Unrelated,candidate,\n", encoding="utf-8")
        self.ledger = self.base / "ledger.csv"
        self.ledger.write_text("id,person,url,evidence_ids\nR,Shared,urn:test,A1 A2\n", encoding="utf-8")
        self.out = self.base / "result"

    @patch("build_case.shutil.which", return_value=None)
    def test_private_views_and_checks(self, _):
        plan = self.base / "plan.csv"
        plan.write_text("child_name,parent_name,parent_given_names,parent_first_surname\n"
                        "Example,Test Person,Test,Person\n", encoding="utf-8")
        result = build_case.build(self.links, self.ledger, "A", self.out, ancestor="D", search_input=plan)
        self.assertEqual(result, {"links": 4, "citation_issues": 2, "routes": 2, "png": False})
        self.assertEqual({p.name for p in self.out.iterdir()},
                         {"checks.csv", "tree.svg", "close.svg", "routes.csv", "routes.svg", "queue.csv"})
        with (self.out / "checks.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["citation_check"] for r in rows], ["resolved", "missing", "resolved", "uncited"])
        self.assertEqual(rows[1]["missing_ids"], "unknown")
        self.assertEqual(rows[1]["verification_status"], "candidate")
        for svg in self.out.glob("*.svg"):
            self.assertEqual(len(ElementTree.parse(svg).findall(".//{*}g[@data-person]")), 5)
        for path in [self.out, *self.out.iterdir()]:
            self.assertFalse(path.stat().st_mode & 0o077)
        with self.assertRaises(FileExistsError):
            build_case.build(self.links, self.ledger, "A", self.out)

    def test_no_false_route_or_git_output(self):
        with self.assertRaisesRegex(ValueError, "distinct ancestor"):
            build_case.build(self.links, self.ledger, "A", self.out, ancestor="Y")
        self.assertFalse(self.out.exists())
        dest = self.base / "in-repo"
        dest.mkdir()
        (dest / ".git").touch()
        self.out.symlink_to(dest, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Git"):
            build_case.build(self.links, self.ledger, "A", self.out / "case")
        self.assertFalse((dest / "case").exists())
