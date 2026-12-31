import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

import pedigree
from common import compare
from test_common import edge


class PedigreeTest(unittest.TestCase):
    def test_two_lineages_group_only_identical_routes(self):
        rows = [edge("a", "b", verification_status="family_confirmed", evidence_ids="R1"),
                edge("b", "x", verification_status="verified", evidence_ids="R2"),
                edge("c", "x", secret="hidden"), edge("b", "y"), edge("c", "y"),
                edge("a", "z"), edge("c", "z"), edge("x", "older")]
        svg = pedigree.render_kinship(compare(rows, "a", rows, "c"))
        doc = ET.fromstring(svg)
        self.assertEqual(len(doc.findall(".//{*}g[@data-route]")), 2)
        self.assertEqual(len(doc.findall(".//{*}path")), 7)
        self.assertEqual(sorted(n.get("data-person") for n in doc.findall(".//{*}g[@data-person]")),
                         sorted("abcxyacz"))
        self.assertEqual({x.get("class") for x in doc.findall(".//{*}path")}, {"record", "family", "review"})
        for item in ("R1", "R2", "family_confirmed"):
            self.assertIn(item, svg)
        for item in ("hidden", "older"):
            self.assertNotIn(item, svg)

    def test_kinship_handles_direct_descent_and_unsafe_labels(self):
        rows = [edge("a", "b")]
        for start, count in (("a", 0), ("b", 1)):
            svg = pedigree.render_kinship(compare(rows, start, rows, "a"))
            self.assertEqual(len(ET.fromstring(svg).findall(".//{*}path")), count)
        rows[0]["child_name"] = "A & <script>"
        self.assertNotIn("<script>", pedigree.render_kinship(compare(rows, "a", rows, "b")))
        rows[0]["child_name"] = "bad\x00name"
        with self.assertRaises(ValueError):
            pedigree.render_kinship(compare(rows, "a", rows, "b"))
        with self.assertRaises(ValueError):
            pedigree.render_kinship([])

    def test_unmapped_namesakes_are_distinct_across_files(self):
        left, right = [edge("a", "b")], [edge("a", "b")]
        hits = compare(left, "a", right, "a", [dict(left_id="b", right_id="b")])
        svg = pedigree.render_kinship(hits)
        self.assertIn("Person a [1]", svg)
        self.assertIn("Person a [2]", svg)

    def test_order_repeated_paths_and_link_quality(self):
        rows = [edge("a", "b", verification_status="family_confirmed"),
                edge("a", "c", verification_status="documented_parents", evidence_ids="R1 R2"),
                edge("b", "d"), edge("c", "d", verification_status="compiled_candidate"),
                edge("d", "e"), edge("unrelated", "other")]
        doc = ET.fromstring(pedigree.render(rows, "a", highlights=["d"]))
        nodes = doc.findall(".//{*}g[@data-person]")
        self.assertEqual([n.get("data-person") for n in nodes], list("abcddee"))
        self.assertEqual(len(doc.findall(".//{*}path")), len(nodes) - 1)
        self.assertEqual([n.get("class") for n in nodes[:4]], ["root", "family", "record", "review"])
        self.assertIn("R1 R2", nodes[2].find("{*}title").text)
        self.assertEqual(nodes[3].find("{*}rect").get("fill"), pedigree.INK)
        self.assertEqual(nodes[4].find("{*}rect").get("fill"), pedigree.INK)
        self.assertNotIn("unrelated", "".join(doc.itertext()))

    def test_limits_and_invalid_graph(self):
        rows = [edge("a", "b"), edge("a", "c"), edge("b", "d")]
        short = ET.fromstring(pedigree.render(rows, "a", generations=2))
        self.assertEqual(len(short.findall(".//{*}g[@data-person]")), 3)
        for extra in [[edge("b", "a")], [edge("a", "d")], [edge("a", "b")]]:
            with self.assertRaises(ValueError):
                pedigree.render(rows + extra, "a")
        with self.assertRaises(ValueError):
            pedigree.render(rows, "z")
        with self.assertRaises(ValueError):
            pedigree.render(rows, "a", generations=0)
        with self.assertRaises(ValueError):
            pedigree.render(rows, "a", highlights=["z"])

    def test_repeated_branches_are_bounded_and_remain_ordered(self):
        rows = [edge(f"{i}{side}", f"{i+1}{parent}")
                for i in range(12) for side in "xy" for parent in "xy"]
        with self.assertRaisesRegex(ValueError, "4096"):
            pedigree.render(rows, "0x")
        doc = ET.fromstring(pedigree.render(rows, "0x", generations=6))
        right = {}
        colors = set()
        for group in doc.findall(".//{*}g[@data-person]"):
            x, y = map(int, group.get("transform")[10:-1].split())
            card = group.find("{*}rect")
            half = int(card.get("width")) / 2
            self.assertGreater(x - half, right.get(y, 0))
            right[y] = x + half
            if group.get("data-person").startswith("5"):
                colors.add(card.get("fill"))
        self.assertEqual(len(colors), 4)
        self.assertEqual(len(right), 6)
        with self.assertRaises(ValueError):
            pedigree.render([edge("a", "b", evidence_ids="bad\x00value")], "a")

    def test_safe_text_and_private_file(self):
        with tempfile.TemporaryDirectory() as folder:
            source, dest = Path(folder) / "tree.csv", Path(folder) / "chart.svg"
            source.write_text("child_id,child_name,parent_id,parent_name,secret\n"
                              "a,Zoë & <script>,b,Éxample,hidden\n"
                              "a,Zoë & <script>,c,Éxample,hidden\n", encoding="utf-8")
            pedigree.run(source, "a", dest)
            self.assertEqual(dest.stat().st_mode & 0o077, 0)
            doc = ET.parse(dest)
            self.assertIn("Zoë & <script>", doc.find("{*}title").text)
            self.assertIsNone(doc.find(".//{*}script"))
            text = " ".join(n.text for n in doc.findall(".//{*}text"))
            self.assertIn("Éxample [1]", text)
            self.assertIn("Éxample [2]", text)
            self.assertNotIn("hidden", dest.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                pedigree.run(source, "a", dest)
            (Path(folder) / ".git").mkdir()
            with self.assertRaises(ValueError):
                pedigree.run(source, "a", dest)
