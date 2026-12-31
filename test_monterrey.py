import io
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import monterrey


class ArchiveTest(unittest.TestCase):
    def lookup(self, status, rows=""):
        page = f'<input id="Msj" value="{status}"><tbody id="bodytable">{rows}</tbody>'
        with patch("monterrey.urlopen", return_value=io.BytesIO(page.encode())) as send:
            result = monterrey.search("Fábrica municipal")
            send.assert_called_once()
            request = send.call_args.args[0]
            self.assertEqual(request.full_url, monterrey.BASE)
            self.assertEqual(parse_qs(request.data.decode()), {"Pclave": ["Fábrica municipal"]})
            return result

    def test_links_and_accents(self):
        row, = self.lookup(1, '<tr><td style="x"><input/></td><td>9</td><td> 2 </td>'
                              '<td>3</td><td>4 &amp; 5</td></tr>')
        self.assertEqual(row[:4], ["9", "2", "3", "4 & 5"])
        self.assertEqual(parse_qs(urlsplit(row[4]).query),
                         dict(Coleccion=["9"], Volumen=["2"], Expediente=["3"], Folio=["4 & 5"]))

    def test_empty_search_is_distinct_from_failure(self):
        self.assertEqual(self.lookup(3), [])
        for status, body in [(2, ""), (1, ""), (1, "<tr><td>8</td></tr>"),
                             (1, "<tr><td>1</td><td>2</td><td>3</td><td>=4</td></tr>")]:
            with self.assertRaises(ValueError):
                self.lookup(status, body)
        with patch("monterrey.urlopen") as send:
            for keyword in [" ", "a" * 101]:
                with self.assertRaises(ValueError):
                    monterrey.search(keyword)
            send.assert_not_called()
