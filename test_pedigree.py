import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

import pedigree
from test_common import edge


class PedigreeTest(unittest.TestCase):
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
