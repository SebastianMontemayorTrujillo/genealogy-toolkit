import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import wikitree


class WikiTreeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "paths.csv"
        people = {"1": {"Name": "Synthetic-1", "Father": 2, "Mother": 3},
                  "2": {"Name": "Synthetic-2", "Father": 1, "Mother": 4},
                  "3": {"Name": "Synthetic-3", "Father": 4},
                  "4": {"Name": "Synthétic-4"}}
        payload = json.dumps([{"status": "", "people": people}]).encode()
        mock = patch("public_http.urlopen", return_value=io.BytesIO(payload))
        self.request = mock.start()
        self.addCleanup(mock.stop)

    def test_two_paths_no_cycle_and_no_target_in_request(self):
        self.assertEqual(wikitree.run("Synthetic-1", "Synthétic-4", self.out), 2)
        self.request.assert_called_once()
        query = parse_qs(urlsplit(self.request.call_args.args[0].full_url).query)
        self.assertEqual(query["keys"], ["Synthetic-1"])
        self.assertEqual(query["action"], ["getPeople"])
        self.assertEqual(query["appId"], ["GenealogyToolkit"])
        with self.out.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([(r["path"], r["parent_role"]) for r in rows],
                         [("1", "father"), ("1", "mother"), ("2", "mother"), ("2", "father")])
        self.assertTrue(rows[-1]["parent_url"].endswith("Synth%C3%A9tic-4"))
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            wikitree.run("Synthetic-1", "Synthétic-4", self.out)

    def test_bad_inputs_fail_before_network_and_no_match_creates_nothing(self):
        for child, depth in [("invalid", 1), ("Synthetic-1", 9)]:
            with self.assertRaises(ValueError):
                wikitree.run(child, "Synthétic-4", self.out, depth)
        self.request.assert_not_called()
        self.assertEqual(wikitree.run("Synthetic-1", "Synthétic-4", self.out, 1), 0)
        self.assertFalse(self.out.exists())

    def test_lookup_returns_paths_without_a_file_and_checks_response_size(self):
        self.assertEqual(len(wikitree.find_paths("Synthetic-1", "Synthétic-4")), 2)
        self.assertFalse(self.out.exists())
        self.request.return_value = io.BytesIO(b" " * 8_000_001)
        with self.assertRaisesRegex(ValueError, "large"):
            wikitree.find_paths("Synthetic-1", "Synthétic-4")
