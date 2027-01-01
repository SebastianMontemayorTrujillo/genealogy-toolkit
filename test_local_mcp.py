import sys
import tempfile
import unittest
from pathlib import Path


class LocalServerTest(unittest.IsolatedAsyncioTestCase):
    def test_film_numbers_keep_leading_zeros_and_use_zero_based_links(self):
        from research import film_images

        self.assertEqual(film_images({"locator": "000000001_00001, 000000001_00002",
                                      "alternate_urls": "https://example.org/000000001_00001"}), [
            {"film": "000000001", "image": i, "url": f"https://www.familysearch.org/search/film/000000001?i={i-1}"}
            for i in (1, 2)])
        self.assertEqual(film_images({"url": "000000001_00000 000000000_00001 0000000001_00001 000000001_000012",
                                      "person": "000000001_00001"}), [])

    def test_dgs_locator_does_not_turn_item_pages_into_film_images(self):
        from research import film_images, film_references

        record = {"locator": "DGS 001234567, image 12 of 100, dgs: 7654321, imagen 8/50",
                  "url": "urn:test:001234567_00012"}
        self.assertEqual([(r["film"], r["image"]) for r in film_images(record)],
                         [("001234567", 12), ("007654321", 8)])
        for suffix in ("", ", item 2, image 8", ", image 0", ", image 1,234", ", image 123456"):
            partial = {"locator": "DGS 1234567" + suffix}
            self.assertEqual(list(film_references(partial)), [("001234567", None)])
            self.assertEqual(film_images(partial), [])
        self.assertFalse(list(film_references({"locator": "DGS 0000000, image 8. DGS 1234567890, image 9",
                                              "observation": "DGS 1234567, image 1"})))

    def test_journal_rejects_missing_citations_and_unordered_dates(self):
        from local_mcp import journal_entries

        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / "journal.csv"
            for day, key in [("2019-01-01", "R1"), ("2020-02-31", "R1"), ("2020-02-01", "R2")]:
                journal.write_text("date,topic,person_id,evidence_ids,finding,next_step\n"
                                   "2020-01-01,Wedding,C1,R1,Index,Read book\n"
                                   f"{day},Wedding,C1,{key},Entry,Check names\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    journal_entries(journal, {"r1": {}})

    def test_paged_search_filters_fields_before_matching(self):
        from local_mcp import search, searchable

        rows = [{"id": str(i), "name": "Éxample", "secret": "hidden"} for i in range(21)]
        entries = searchable(rows, ("id", "name"))
        self.assertTrue(search(entries, "example")["truncated"])
        self.assertEqual(search(entries, "example", 20),
                         {"matches": [{"id": "20", "name": "Éxample"}], "truncated": False})
        self.assertFalse(search(entries, "hidden")["matches"])
        with self.assertRaises(ValueError):
            search(entries, "example", -1)

    def test_full_text_link_requires_each_phrase_and_keeps_the_scope(self):
        from urllib.parse import parse_qs, urlsplit
        from research import full_text_link

        link = full_text_link([" Niño Ágil ", "Río & Mar"], "001234567")
        parts = urlsplit(link["url"])
        self.assertEqual(parts.netloc, "www.familysearch.org")
        self.assertEqual(parse_qs(parts.query), {"q.groupName": ["1234567"],
                                                  "q.text": ['+"Niño Ágil" +"Río & Mar"']})
        for phrases, dgs in [([], ""), (["  "], ""), (['A"B'], ""), (["ab*"], ""), (["A"], "0"),
                             (["A"], "1&x=2"), (["A"], "1234567890")]:
            with self.assertRaises(ValueError):
                full_text_link(phrases, dgs)

    def test_record_link_keeps_relative_roles_and_encodes_names(self):
        from urllib.parse import parse_qs, urlsplit
        from research import record_link

        link = record_link(" Ábc ", "Person One", spouse_surname="Río & Mar", spouse_given="O'Neil",
                           film="001234567", exact_surnames=True)
        parts = urlsplit(link["url"])
        self.assertEqual((parts.scheme, parts.netloc, parts.path),
                         ("https", "www.familysearch.org", "/en/search/record/results"))
        self.assertEqual(parse_qs(parts.query), {
            "q.surname": ["Ábc"], "q.givenName": ["Person One"], "q.surname.exact": ["on"],
            "q.spouseSurname": ["Río & Mar"], "q.spouseGivenName": ["O'Neil"],
            "q.spouseSurname.exact": ["on"], "q.filmNumber": ["1234567"]})
        for kwargs in ({}, {"given": " "}, {"film": "123"}, {"surname": "Example", "film": "0"},
                       {"surname": "Example", "film": "1&x"}):
            with self.assertRaises(ValueError):
                record_link(**kwargs)

    def test_sibling_search_keeps_child_and_bounds_without_guessing_surnames(self):
        from urllib.parse import parse_qs, urlsplit
        from research import record_link

        links = record_link("Example", "Child", spouse_given="Other", father_given="Ari",
                            father_surname="One", mother_given="Bea", mother_surname="Two",
                            birth_place=" Río & Mar ", birth_from=1800, birth_to=1810,
                            film="001234567", exact_surnames=True, parent_fallbacks=True)
        child = {"q.surname": ["Example"], "q.surname.exact": ["on"], "q.givenName": ["Child"],
                 "q.filmNumber": ["1234567"], "q.birthLikePlace": ["Río & Mar"],
                 "q.birthLikeDate.from": ["1800"], "q.birthLikeDate.to": ["1810"]}
        for role, name in (("father", "Ari"), ("mother", "Bea")):
            self.assertEqual(parse_qs(urlsplit(links[role + "_url"]).query),
                             {**child, "q." + role + "GivenName": [name]})
        self.assertIn("q.motherSurname.exact=on", links["url"])
        for args in ({"father_surname": "One", "mother_given": "Bea"},
                     {"surname": "Example", "mother_given": "Bea"}):
            self.assertEqual(record_link(**args, parent_fallbacks=True), record_link(**args))
        for args in ({"birth_from": 0}, {"birth_to": 10000}, {"birth_from": True},
                     {"birth_from": 1800, "birth_to": 1799}):
            with self.assertRaises(ValueError):
                record_link(surname="Example", **args)
        with self.assertRaises(ValueError):
            record_link(birth_place="Town", birth_from=1800)

    def test_life_event_filters_survive_relative_searches(self):
        from urllib.parse import parse_qs, urlsplit
        from research import record_link

        links = record_link("Example", father_given="Ari", mother_given="Bea", parent_fallbacks=True,
                            birth_place="North", birth_to=1810, death_place=" Río & Mar ",
                            death_from=1860, death_to=1899, exact_death_place=True, exact_years=True)
        for url in links.values():
            params = parse_qs(urlsplit(url).query)
            self.assertNotIn("q.birthLikePlace.exact", params)
            self.assertEqual(params["q.birthLikeDate.exact"], ["on"])
            self.assertEqual(params["q.deathLikePlace"], ["Río & Mar"])
            self.assertEqual(params["q.deathLikePlace.exact"], ["on"])
            self.assertEqual(params["q.deathLikeDate.from"], ["1860"])
            self.assertEqual(params["q.deathLikeDate.to"], ["1899"])
            self.assertEqual(params["q.deathLikeDate.exact"], ["on"])
        url = record_link("Example", birth_place="East", exact_birth_place=True, death_from=1860)["url"]
        self.assertIn("q.birthLikePlace.exact=on", url)
        self.assertNotIn("LikeDate.exact", url)
        for args in ({"death_from": True}, {"death_to": 10000}, {"death_from": 0},
                     {"death_from": 1860, "death_to": 1859}, {"exact_birth_place": True},
                     {"exact_death_place": True, "death_place": " "}, {"exact_years": True}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                record_link("Example", **args)

    async def test_private_snapshot_over_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with tempfile.TemporaryDirectory() as folder:
            links = Path(folder) / "links.csv"
            ledger = Path(folder) / "ledger.csv"
            links.write_text("child_id,child_name,parent_name,parent_id,verification_status,evidence_ids\n"
                             "C1,Child,Éxample,P1,uncertain,R1\n"
                             "C2,Sibling,Éxample,P1,reported,R2\n", encoding="utf-8")
            ledger.write_text("id,person,url,observation,private\n"
                              "R1,Éxample,urn:test:1,Index,hidden\n"
                              "R2,Other,urn:test:2/000000003_00009,Compare R1,hidden\n", encoding="utf-8")
            script = Path(__file__).with_name("local_mcp.py")
            params = StdioServerParameters(command=sys.executable,
                                           args=[str(script), str(links), str(ledger)])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                self.assertNotIn("resume_research", {t.name for t in (await client.list_tools()).tools})
                result = await client.call_tool("record_link", {"mother_surname": "One", "father_given": "Two"})
                self.assertEqual(result.structured_content["url"],
                                 "https://www.familysearch.org/en/search/record/results?"
                                 "q.fatherGivenName=Two&q.motherSurname=One")
                result = await client.call_tool("record_link", {"surname": "Example", "father_given": "Ari",
                                                "mother_given": "Bea", "birth_to": 1810, "parent_fallbacks": True})
                self.assertTrue(result.structured_content["father_url"].endswith(
                    "?q.surname=Example&q.fatherGivenName=Ari&q.birthLikeDate.to=1810"))
                result = await client.call_tool("record_link", {"given": "Example", "death_from": 1882,
                                                "death_place": "Bay", "exact_death_place": True})
                self.assertTrue(result.structured_content["url"].endswith(
                    "q.deathLikePlace=Bay&q.deathLikePlace.exact=on&q.deathLikeDate.from=1882"))
                result = await client.call_tool("full_text_link", {"phrases": ["Pine Hill", "Lake"]})
                self.assertEqual(result.structured_content["url"],
                                 "https://www.familysearch.org/en/search/full-text/results?"
                                 "q.text=%2B%22Pine%20Hill%22%20%2B%22Lake%22")
                result = await client.call_tool("locate_film", {"evidence_id": "r1"})
                self.assertEqual(result.structured_content, {"id": "R1", "candidates": []})
                self.assertTrue((await client.call_tool("locate_film", {"evidence_id": "X"})).is_error)
                result = await client.call_tool("find_evidence", {"query": "r1"})
                self.assertEqual(result.structured_content["matches"], [
                    {"id": "R1", "person": "Éxample", "url": "urn:test:1", "observation": "Index"}])
                window = await client.call_tool("birth_window", {"event_ages": {"2000-02-29": 1}})
                self.assertEqual(window.structured_content, {"conflict": False, "earliest": "1998-03-01",
                                                            "latest": "1999-02-28"})
                result = await client.call_tool("find_relationships", {"query": "example R1 P1"})
                self.assertEqual(result.structured_content["matches"][0]["verification_status"], "uncertain")
                blank = await client.call_tool("find_evidence", {"query": " "})
                self.assertTrue(blank.is_error)
                self.assertIn("nonnegative offset", blank.content[0].text)
                sources = await client.call_tool("find_sources", {"query": "nuevo leon"})
                self.assertIn("parish_nl", {r["key"] for r in sources.structured_content["matches"]})
                shared = await client.call_tool("common_ancestors", {"left_id": "C1", "right_id": "C2"})
                hit, = shared.structured_content["matches"]
                self.assertEqual(hit["left_id"], "P1")
                self.assertEqual(hit["left_path"][0]["verification_status"], "uncertain")
                self.assertNotIn("svg", shared.structured_content)
                cut = await client.call_tool("common_ancestors", {
                    "left_id": "C1", "right_id": "C2", "stop_at": ["C1"], "include_svg": True})
                self.assertEqual(cut.structured_content["matches"], [])
                self.assertNotIn("svg", cut.structured_content)

            references = Path(folder) / "references.csv"
            header = "id,person,url,evidence_ids,alternate_urls,private\n"
            references.write_text(header + "R1,Example,urn:test:1,R1 R2,urn:test:2,hidden\n", encoding="utf-8")
            params.args.extend(["--references", str(references)])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                ids = {"ids": ["R1", "r2"]}
                docs = await client.call_tool("get_evidence", ids)
                doc, = docs.structured_content["matches"]
                self.assertEqual((doc["id"], doc["alternate_urls"]), ("R1", "urn:test:2"))
                self.assertNotIn("private", doc)
                match = await client.call_tool("find_evidence", {"query": "Compare"})
                self.assertEqual(match.structured_content["matches"], [doc])
                film = await client.call_tool("locate_film", {"evidence_id": "R1"})
                self.assertEqual(film.structured_content["candidates"][0]["image"], 9)
                pages = await client.call_tool("get_evidence", dict(ids, individual=True))
                self.assertEqual([r["id"] for r in pages.structured_content["matches"]], ["R1", "R2"])
                references.write_text(header + "R2,Other,urn:test:2,R1,,hidden\n", encoding="utf-8")
                film = await client.call_tool("locate_film", {"evidence_id": "R1"})
                self.assertEqual(film.structured_content["id"], "R2")
                self.assertEqual([p["image"] for p in film.structured_content["candidates"]], [9])
                references.write_text(header + "R1,Example,urn:test:1,R1 R9,,hidden\n", encoding="utf-8")
                self.assertTrue((await client.call_tool("get_evidence", ids)).is_error)
                references.write_text(header, encoding="utf-8")
                ungrouped = await client.call_tool("get_evidence", ids)
                self.assertEqual(ungrouped.structured_content, pages.structured_content)
            del params.args[-2:]
            ledger.write_text("id,person,url,evidence_ids,authority,collection,alternate_urls,observation,private,locator\n"
                              "R1,Example,urn:test:1,R1 R3,Archive,Marriages,urn:test:3/000000001_00025,Index,hidden,\n"
                              'R2,Other,urn:test:2,R2,Archive,Births,,Compare R3,hidden,"DGS 1234567, item 2, image 8"\n',
                              encoding="utf-8")
            other = Path(folder) / "other.csv"
            other.write_text("child_id,child_name,parent_id,parent_name\nC1,Other,X,Example\n", encoding="utf-8")
            pairs = Path(folder) / "pairs.csv"
            pairs.write_text("left_id,right_id\nP1,X\n", encoding="utf-8")
            journal = Path(folder) / "journal.csv"
            journal.write_text("date,topic,person_id,evidence_ids,finding,next_step,private\n"
                               "2020-01-01,Birth,C1,R1,Index,Check original,hidden\n"
                               "2020-01-01,Birth,C2,R2,Two entries,Check date,hidden\n"
                               "2020-01-02,birth,C1,R3,Éxample,Check witnesses,hidden\n", encoding="utf-8")
            params.args.extend(["--other", str(other), "--pairs", str(pairs), "--journal", str(journal)])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                result = await client.call_tool("resume_research", {})
                notes = result.structured_content["matches"]
                self.assertEqual([r["evidence_ids"] for r in notes], ["R3", "R2"])
                self.assertNotIn("private", notes[0])
                result = await client.call_tool("resume_research", {"query": "C1", "history": True})
                self.assertEqual([r["evidence_ids"] for r in result.structured_content["matches"]], ["R3", "R1"])
                result = await client.call_tool("resume_research", {"query": "Index"})
                self.assertEqual(result.structured_content["matches"], [])
                result = await client.call_tool("find_evidence", {"query": "r3"})
                hit, = result.structured_content["matches"]
                self.assertEqual((hit["id"], hit["alternate_urls"]), ("R1", "urn:test:3/000000001_00025"))
                film = await client.call_tool("locate_film", {"evidence_id": "r3"})
                self.assertEqual(film.structured_content["id"], "R1")
                self.assertEqual(film.structured_content["candidates"][0]["image"], 25)
                self.assertEqual(film.structured_content["searches"], [{
                    "film": "000000001",
                    "catalog": "https://www.familysearch.org/en/search/catalog/results?q.filmNumber=1",
                    "records": "https://www.familysearch.org/en/search/record/results?q.filmNumber=1",
                    "full_text": "https://www.familysearch.org/en/search/full-text/results?q.groupName=1&openEdit",
                }])
                partial = await client.call_tool("locate_film", {"evidence_id": "R2"})
                self.assertEqual(partial.structured_content["candidates"], [])
                self.assertEqual(partial.structured_content["searches"][0]["film"], "001234567")
                for query, expected in (("DGS 1 marriages", ["R1"]), ("DGS 001234567", ["R2"]),
                                        ("dgs 1234567 births", ["R2"]), ("DGS 1234567 marriages", [])):
                    result = await client.call_tool("find_evidence", {"query": query})
                    self.assertEqual([r["id"] for r in result.structured_content["matches"]], expected, query)
                self.assertNotIn("private", hit)
                result = await client.call_tool("find_evidence", {"query": "archive marriages"})
                self.assertEqual(result.structured_content["matches"], [hit])
                shared = await client.call_tool("common_ancestors",
                                                {"left_id": "C1", "right_id": "C1", "include_svg": True})
                hit, = shared.structured_content["matches"]
                self.assertEqual((hit["left_id"], hit["right_id"]), ("P1", "X"))
                svg = shared.structured_content["svg"]
                for text in ("Éxample", "Example", "Child", "Other", "R1"):
                    self.assertIn(text, svg)
                self.assertNotIn("hidden", svg)
                lineage = await client.call_tool("trace_ancestry",
                                                 {"person_id": "C1", "ancestor_id": "P1"})
                self.assertEqual(lineage.structured_content["path_count"], 1)
                self.assertEqual(lineage.structured_content["missing_evidence_ids"], [])
                filtered = await client.call_tool("trace_ancestry", {
                    "person_id": "C1", "ancestor_id": "P1", "statuses": ["reported"]})
                self.assertEqual(filtered.structured_content["path_count"], 0)
                filtered = await client.call_tool("common_ancestors", {
                    "left_id": "C1", "right_id": "C1", "include_svg": True, "statuses": ["reported"]})
                self.assertEqual(filtered.structured_content, {"matches": [], "separate_trees": True})
                refs = await client.call_tool("get_evidence", {"ids": ["R1", "r3", "R9"]})
                self.assertEqual([r["id"] for r in refs.structured_content["matches"]], ["R1"])
                self.assertEqual(refs.structured_content["missing_evidence_ids"], ["R9"])
                self.assertNotIn("private", refs.structured_content["matches"][0])

                # A journal entry saved before its citation must not return stale results.
                with journal.open("a", encoding="utf-8") as stream:
                    stream.write("2020-01-03,Birth,C1,R4,Read original,Check copy,hidden\n")
                self.assertTrue((await client.call_tool("resume_research", {})).is_error)
                with ledger.open("a", encoding="utf-8") as stream:
                    stream.write("R4,Example,urn:test:4,R4,Archive,Births,,Original,hidden,\n")
                resume = await client.call_tool("resume_research", {})
                self.assertEqual(resume.structured_content["matches"][0]["evidence_ids"], "R4")
                refs = await client.call_tool("get_evidence", {"ids": ["R4"]})
                self.assertEqual(refs.structured_content["matches"][0]["observation"], "Original")
                self.assertNotIn("private", refs.structured_content["matches"][0])

                replacement = Path(folder) / "new.csv"
                replacement.write_text("left_id,right_id\n", encoding="utf-8")
                replacement.replace(pairs)
                shared = await client.call_tool("common_ancestors", {"left_id": "C1", "right_id": "C1"})
                self.assertEqual(shared.structured_content["matches"], [])
                pairs.rename(replacement)
                pairs.symlink_to(replacement)
                self.assertTrue((await client.call_tool("resume_research", {})).is_error)
