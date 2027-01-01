import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from common import COMPARISON_FIELDS, compare, comparison_rows, trace_ancestry


def edge(a, b, **extra):
    return dict(child_id=a, child_name="Person " + a, parent_id=b, parent_name="Person " + b, **extra)


class CommonTest(unittest.TestCase):
    def test_csv_preserves_zero_step_and_omits_private_fields(self):
        tree = [edge("a", "b", evidence_ids="R1", note="private")]
        rows = comparison_rows(compare(tree, "a", tree, "b"))
        left, right = [dict(zip(COMPARISON_FIELDS, r, strict=True)) for r in rows]
        self.assertEqual((left["side"], left["step"], left["evidence_ids"]), ("left", 1, "R1"))
        self.assertEqual((right["side"], right["step"], right["child_id"]), ("right", 0, ""))
        self.assertNotIn("private", left.values())
        self.assertEqual(list(comparison_rows([])), [])

    def test_svg_output_is_private_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            links, image = Path(folder) / "links.csv", Path(folder) / "pair.svg"
            links.write_text("child_id,child_name,parent_id,parent_name\n"
                             "a,One,p,Parent\nb,Two,p,Parent\nx,Other,y,Ancestor\n", encoding="utf-8")
            cmd = [sys.executable, Path(__file__).with_name("common.py"), links, "a"]
            csv = subprocess.run([*cmd, "b"], check=True, capture_output=True)
            self.assertTrue(csv.stdout.startswith(b"left_id,left_name,"))
            cut = subprocess.run([*cmd, "b", "--stop-at", "a"], check=True, capture_output=True)
            self.assertEqual(cut.stdout.splitlines(), csv.stdout.splitlines()[:1])
            for other, allowed in (("x", False), ("b", True), ("b", False)):
                result = subprocess.run([*cmd, other, "--svg", image], capture_output=True)
                self.assertEqual(result.returncode == 0, allowed)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(image.exists(), other == "b")
            self.assertEqual(image.stat().st_mode & 0o077, 0)
            self.assertIn("Parent", image.read_text(encoding="utf-8"))

    def test_lineage_preserves_all_routes_without_unrelated_links(self):
        rows = [edge("a", "b", evidence_ids="R1", secret="hidden"), edge("a", "c"),
                edge("b", "z"), edge("c", "z"), edge("z", "older"), edge("c", "other")]
        count, steps = trace_ancestry(rows, "a", "z")
        self.assertEqual(count, 2)
        self.assertEqual([(r["child_id"], r["parent_id"]) for r in steps],
                         [("a", "b"), ("a", "c"), ("b", "z"), ("c", "z")])
        self.assertEqual(steps[0]["evidence_ids"], "R1")
        self.assertNotIn("secret", steps[0])
        self.assertEqual(trace_ancestry(rows, "b", "c"), (0, []))
        self.assertEqual(trace_ancestry(rows, "a", "a"), (1, []))
        for tree, target in [(rows, "missing"), (rows + [edge("z", "a")], "z")]:
            with self.assertRaises(ValueError):
                trace_ancestry(tree, "a", target)

    def test_shared_couple_and_shortcut_to_an_older_ancestor(self):
        tree = [edge("a", "c"), edge("a", "d"), edge("b", "c"), edge("b", "d"),
                edge("c", "e"), edge("d", "x"), edge("x", "e"), edge("d", "e")]
        hits = compare(tree, "a", tree, "b")
        self.assertEqual([r["left_id"] for r in hits], ["c", "d"])
        self.assertEqual(compare(tree, "a", tree, "e")[0]["left_distance"], 2)
        self.assertEqual(compare(tree, "a", tree, "e")[0]["right_path"], [])

    def test_filter_before_finding_nearest_matches(self):
        tree = [edge("a", "p", verification_status="guess"), edge("b", "p", verification_status="seen"),
                edge("p", "g", verification_status="seen"), edge("a", "g", verification_status="seen")]
        keep = ["seen"]
        self.assertEqual(compare(tree, "a", tree, "b")[0]["left_id"], "p")
        filtered, = compare(tree, "a", tree, "b", statuses=keep)
        self.assertEqual((filtered["left_id"], filtered["right_distance"]), ("g", 2))
        self.assertEqual(trace_ancestry(tree, "a", "g", statuses=keep)[0], 1)
        self.assertEqual(trace_ancestry(tree, "a", "g", statuses=keep + ["guess"])[0], 2)
        left, right = [edge("a", "p", verification_status="seen")], [edge("b", "q")]
        pairs = [dict(left_id="p", right_id="q")]
        self.assertEqual(compare(left, "a", right, "b", pairs, statuses=keep), [])
        self.assertEqual(trace_ancestry(right, "b", "q", statuses=keep), (0, []))
        for invalid in ([], [""], "seen"):
            with self.assertRaises(ValueError):
                compare(tree, "a", tree, "b", statuses=invalid)

    def test_stop_at_reveals_a_second_route_without_editing_the_tree(self):
        tree = [edge("a", "p"), edge("p", "c"), edge("b", "c"), edge("c", "g"),
                edge("a", "d"), edge("d", "g", evidence_ids="R1")]
        older, = compare(tree, "a", tree, "b", stop_at=["p", "g"])
        self.assertEqual((older["left_id"], older["left_path"][-1]["evidence_ids"]), ("g", "R1"))
        self.assertEqual(compare(tree, "a", tree, "b")[0]["left_id"], "c")
        for bad in ([], ["missing"], "p"):
            with self.assertRaises(ValueError):
                compare(tree, "a", tree, "b", stop_at=bad)
        with self.assertRaises(ValueError):
            compare(tree, "a", tree.copy(), "b", [], stop_at=["c"])
        tree.append(edge("g", "a"))
        with self.assertRaisesRegex(ValueError, "cycle"):
            compare(tree, "a", tree, "b", stop_at=["g"])

    def test_explicit_crosswalk_only_and_no_extra_columns(self):
        a = [edge("a", "p", evidence_ids="R1", verification_status="uncertain", secret="hidden"),
             edge("p", "q")]
        b = [edge("a", "p"), edge("p", "z"), edge("a", "y")]
        self.assertEqual(compare(a, "a", b, "a", []), [])
        with self.assertRaises(ValueError):
            compare(a, "a", b, "a")
        # q is older than p even if the other tree has a shorter independent route to y.
        hits = compare(a, "a", b, "a", [dict(left_id="p", right_id="z"),
                                          dict(left_id="q", right_id="y")])
        self.assertEqual(len(hits), 1)
        hit = hits[0]
        self.assertEqual((hit["left_distance"], hit["right_distance"]), (1, 2))
        self.assertEqual([e["parent_id"] for e in hit["right_path"]], ["p", "z"])
        self.assertEqual(hit["left_path"][0]["verification_status"], "uncertain")
        self.assertEqual(hit["left_path"][0]["evidence_ids"], "R1")
        self.assertNotIn("secret", hit["left_path"][0])

    def test_invalid_trees_and_inconsistent_maps(self):
        for invalid in [edge("x", "a"), edge("a", "x"), edge("x", ""),
                        dict(edge("x", "b"), child_name="Other")]:
            tree = [edge("a", "x"), invalid]
            with self.assertRaises(ValueError):
                compare(tree, "a", tree, "x")
        a, b = [edge("a", "x")], [edge("b", "y")]
        for left, right in [("missing", "b"), ("x", "b"), ("a", "y"), ("a", "b")]:
            with self.assertRaises(ValueError):
                compare(a, "a", b, "b", [dict(left_id="x", right_id="b"),
                                          dict(left_id=left, right_id=right)])
        with self.assertRaises(ValueError):
            compare(a, "missing", a, "a")
