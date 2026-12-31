import csv
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import research


class PlannerTest(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.base = Path(private.name)
        self.people = self.base / "people.csv"
        self.people.write_text(
            "child_name,parent_name,parent_given_names,parent_first_surname\n"
            "Example Child,Person One Ábc,Person One,Ábc\n"
            "Example Child,Other Example,Other,Example\n", encoding="utf-8")
        self.out = self.base / "queue.csv"

    def test_both_directions_and_existing_evidence(self):
        evidence = self.base / "ledger.csv"
        evidence.write_text("id,person,relative,url\n"
                            "A,Other Example,Person One Abc,https://example.org/\n"
                            "B,Other Example,,https://example.org/b\n", encoding="utf-8")
        self.assertEqual(research.run(self.people, self.out, evidence), 8)
        with self.out.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        pairs = [r for r in rows if r["source"] == "border_mx"]
        self.assertEqual([r["prior_leads"] for r in pairs], ["A", "A"])
        a, b = [parse_qs(urlsplit(r["url"]).query) for r in pairs]
        self.assertEqual(a, {"name": ["Person One_Ábc"], "spouse": ["Other_Example"]})
        self.assertEqual(b["name"], a["spouse"])
        self.assertEqual(b["spouse"], a["name"])
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            research.run(self.people, self.out)

    def test_colombian_records_use_manual_collection_links(self):
        rows = self.people.read_text(encoding="utf-8").splitlines()
        self.people.write_text(rows[0] + ",child_birth_country\n" +
                               "".join(row + ",COLOMBIA\n" for row in rows[1:]), encoding="utf-8")
        research.run(self.people, self.out)
        with self.out.open(encoding="utf-8", newline="") as stream:
            tasks = [r for r in csv.DictReader(stream) if r["source"] != "general"]
        self.assertEqual([r["source"] for r in tasks], ["parish_co", "marriage_co"] * 2)
        for task in tasks:
            self.assertFalse(urlsplit(task["url"]).query)
            self.assertIn("Example", task["search_terms"])

    def test_rejects_symlink_into_git_and_harness_paths(self):
        repo = self.base / "tracked"
        (repo / ".git").mkdir(parents=True)
        (self.base / "alias").symlink_to(repo, target_is_directory=True)
        for path in [self.base / "alias/queue.csv", research.ROOT / "queue.csv"]:
            with self.assertRaises(ValueError):
                research.run(self.people, path)
            self.assertFalse(path.exists())

    def test_rejects_incomplete_input_before_writing(self):
        self.people.write_text("child_name,parent_name\nExample,Other\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            research.run(self.people, self.out)
        self.assertFalse(self.out.exists())

    def test_no_pair_inferred_for_one_parent(self):
        lines = self.people.read_text(encoding="utf-8").splitlines()
        self.people.write_text("\n".join(lines[:2]), encoding="utf-8")
        self.assertEqual(research.run(self.people, self.out), 2)
        self.assertNotIn("spouse=", self.out.read_text(encoding="utf-8"))

    def test_parish_search_omits_child_surname_and_uses_declared_roles(self):
        self.people.write_text(
            "child_name,parent_name,parent_given_names,parent_first_surname,"
            "child_birth_country,child_birth_state,parent_role,child_given_names\n"
            "Eva Example,Person One Ábc,Person One,Ábc,México,Nuevo León,mother,Eva\n"
            "Eva Example,Other Example,Other,Example,Mexico,Nuevo Leon,father,Eva\n",
            encoding="utf-8")
        research.run(self.people, self.out)
        with self.out.open(encoding="utf-8", newline="") as stream:
            queries = [parse_qs(urlsplit(r["url"]).query) for r in csv.DictReader(stream)
                       if r["source"] == "parish_nl"]
        parents = {"father": ["Other_Example"], "mother": ["Person One_Ábc"]}
        self.assertEqual(queries, [parents, dict(parents, name=["Eva"])])

    def test_no_parent_query_for_ambiguous_roles_or_geography(self):
        with self.people.open(encoding="utf-8") as stream:
            rows = [dict(r, child_birth_country="Mexico", child_birth_state="Nuevo León")
                    for r in csv.DictReader(stream)]
        sources = {"catalog": "x", "border_mx": "y", "parish_nl": "z"}
        self.assertFalse(any(r[3] == "parish_nl" for r in research.plan(rows, {}, sources)))
        rows[0].update(parent_role="father")
        rows[1].update(parent_role="mother", child_birth_state="Another state")
        self.assertFalse(any(r[3] == "parish_nl" for r in research.plan(rows, {}, sources)))


if __name__ == "__main__":
    unittest.main()
