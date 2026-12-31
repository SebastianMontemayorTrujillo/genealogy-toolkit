import io
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import monterrey


class ArchiveTest(unittest.TestCase):
    def lookup(self, status, rows=""):
        page = f'<input id="Msj" value="{status}"><tbody id="bodytable">{rows}</tbody>'
        with patch("public_http.urlopen", return_value=io.BytesIO(page.encode())) as send:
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
        with patch("public_http.urlopen") as send:
            for keyword in [" ", "a" * 101]:
                with self.assertRaises(ValueError):
                    monterrey.search(keyword)
            send.assert_not_called()

    def test_read_one_description_at_the_fixed_archive_endpoint(self):
        payload = {"Coleccion": "Books", "Volumen": "  2", "Expediente": "1", "Folio": "3 V",
                   "Descripcion": "  Público ", "Anio": "1820", "Fojas": "2", "Unused": "hidden"}
        with patch("public_http.urlopen") as request:
            request.return_value = io.BytesIO(json.dumps(payload).encode())
            hit = monterrey.read_record("7", "2", "1", "3 V")
            self.assertEqual(hit["description"], "Público")
            self.assertEqual(hit["year"], "1820")
            self.assertNotIn("Unused", hit)
            self.assertTrue(hit["url"].startswith(monterrey.BASE + "Busqueda/GetExpediente?"))
            self.assertEqual(request.call_args.args[0].full_url, hit["url"])
            self.assertEqual(parse_qs(urlsplit(hit["url"]).query)["Folio"], ["3 V"])
            request.reset_mock()
            for invalid in ["", "+1", "bad\nrow"]:
                with self.assertRaises(ValueError):
                    monterrey.read_record("7", "2", "1", invalid)
            request.assert_not_called()
            for body in [[], {}, dict(payload, Folio="4"), dict(payload, Descripcion=None)]:
                request.return_value = io.BytesIO(json.dumps(body).encode())
                with self.assertRaises(ValueError):
                    monterrey.read_record("7", "2", "1", "3 V")
