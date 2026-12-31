import csv
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import research


class PlannerTest(unittest.TestCase):
    def test_age_intersection(self):
        self.assertEqual(research.birth_window({"2004-12-31": 4, "2006-02-01": 5}),
                         {"conflict": False, "earliest": "2000-02-02", "latest": "2000-12-31"})
        self.assertTrue(research.birth_window({"2001-01-01": 6, "2002-01-01": 2})["conflict"])
        for bad in ({}, {"2000-01-01": -1}, {"20000101": 2}, {"1900-02-29": 0}):
            with self.assertRaises(ValueError):
                research.birth_window(bad)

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
        self.assertEqual(research.run(self.people, self.out, evidence), 10)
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

    def test_rejects_symlink_into_git_and_toolkit_paths(self):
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
        self.assertEqual(research.run(self.people, self.out), 4)
        self.assertNotIn("spouse=", self.out.read_text(encoding="utf-8"))

    def test_parish_search_omits_child_surname_and_uses_declared_roles(self):
        self.people.write_text(
            "child_name,parent_name,parent_given_names,parent_first_surname,"
            "child_birth_country,child_birth_state,parent_role,child_given_names\n"
            "Eva Example,Person One Ábc,Person One,Ábc,México,Nuevo León,mother,Eva\n"
            "Eva Example,Other Example,Other,Example,Mexico,Nuevo Leon,father,Eva\n",
            encoding="utf-8")
        ledger = self.base / "evidence.csv"
        ledger.write_text("id,person,relative,url\nP,Sibling,Person One Ábc Other Example,urn:p\n",
                          encoding="utf-8")
        research.run(self.people, self.out, ledger)
        with self.out.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        parish = [r for r in rows if r["source"] == "parish_nl"]
        fs, = [r for r in rows if r["source"] == "fs_records"]
        self.assertEqual(fs["prior_leads"], "P")
        self.assertEqual(parse_qs(urlsplit(fs["url"]).query), {
            "q.fatherGivenName": ["Other"], "q.fatherSurname": ["Example"],
            "q.motherGivenName": ["Person One"], "q.motherSurname": ["Ábc"]})
        self.assertEqual([r["prior_leads"] for r in parish], ["P", ""])
        queries = [parse_qs(urlsplit(r["url"]).query) for r in parish]
        parents = {"father": ["Other_Example"], "mother": ["Person One_Ábc"]}
        self.assertEqual(queries, [parents, dict(parents, name=["Eva"])])

    def test_no_parent_query_for_ambiguous_roles_or_geography(self):
        with self.people.open(encoding="utf-8") as stream:
            rows = [dict(r, child_birth_country="Mexico", child_birth_state="Nuevo León")
                    for r in csv.DictReader(stream)]
        sources = {"catalog": "x", "border_mx": "y", "parish_nl": "z"}
        self.assertFalse(any(r[3] in {"parish_nl", "fs_records"} for r in research.plan(rows, {}, sources)))
        rows[0].update(parent_role="father")
        rows[1].update(parent_role="mother", child_birth_state="Another state")
        self.assertFalse(any(r[3] == "parish_nl" for r in research.plan(rows, {}, sources)))

    def test_compound_names_and_collection_limits(self):
        self.assertEqual(list(research.given_variants("María de la Luz")),
                         ["María de la Luz", "María", "Luz"])
        self.assertEqual(list(research.given_variants("Jean-Paul Jean")),
                         ["Jean-Paul Jean", "Jean", "Paul"])
        with self.people.open(encoding="utf-8") as stream:
            rows = [dict(r, child_birth_country="México", child_birth_state="Coahuila",
                         child_given_names="Eva Luz", child_birth_year="1928",
                         parent_role=role) for role, r in zip(("mother", "father"), csv.DictReader(stream))]
        sources = {r["key"]: r["url"] for r in research.read_csv(research.ROOT / "sources.csv", ("key", "url"))}
        jobs = list(research.plan(rows, {}, sources))
        self.assertEqual([parse_qs(urlsplit(r[4]).query).get("name") for r in jobs
                          if r[3] == "civil_coah_birth"], [None, ["Eva Luz"], ["Eva"], ["Luz"]])
        marriage, = [r for r in jobs if r[3] == "civil_coah_marriage"]
        self.assertEqual(parse_qs(urlsplit(marriage[4]).query), {"name": ["_Example"], "spouse": ["_Ábc"]})
        rows[0]["child_birth_year"] = "1951"
        with self.assertRaisesRegex(ValueError, "year"):
            list(research.plan(rows, {}, sources))
        rows[1]["child_birth_year"] = "1951"
        self.assertNotIn("civil_coah_birth", {r[3] for r in research.plan(rows, {}, sources)})

        for year in (1859, 1860, 1948, 1949):
            for r, state in zip(rows, ("San Luis Potosí", "San Luis Potosi")):
                r.update(child_birth_year=str(year), child_birth_state=state)
            keys = {job[3] for job in research.plan(rows, {}, sources)}
            self.assertIn("parish_slp", keys)
            self.assertEqual("civil_slp_birth" in keys, 1860 <= year <= 1948)
            self.assertEqual("civil_slp_marriage" in keys, year >= 1860)

    def test_conflicting_countries_and_evidence_aliases_fail_before_write(self):
        rows = [dict(child_name="C", parent_name=country, child_birth_country=country)
                for country in ["Colombia", "México"]]
        for ordered in [rows, rows[::-1]]:
            with self.assertRaisesRegex(ValueError, "country"):
                list(research.plan(ordered, {}, {}))
        ledger = self.base / "evidence.csv"
        ledger.write_text("id,person,url,evidence_ids\nA,One,urn:a,A B\nb,Two,urn:b,b\n",
                          encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate evidence"):
            research.run(self.people, self.out, ledger)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
