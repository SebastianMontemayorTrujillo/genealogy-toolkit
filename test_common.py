import unittest

from common import compare


def edge(a, b, **extra):
    return dict(child_id=a, child_name="Person " + a, parent_id=b, parent_name="Person " + b, **extra)


class CommonTest(unittest.TestCase):
    def test_shared_couple_and_shortcut_to_an_older_ancestor(self):
        tree = [edge("a", "c"), edge("a", "d"), edge("b", "c"), edge("b", "d"),
                edge("c", "e"), edge("d", "x"), edge("x", "e"), edge("d", "e")]
        hits = compare(tree, "a", tree, "b")
        self.assertEqual([r["left_id"] for r in hits], ["c", "d"])
        self.assertEqual(compare(tree, "a", tree, "e")[0]["left_distance"], 2)
        self.assertEqual(compare(tree, "a", tree, "e")[0]["right_path"], [])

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
