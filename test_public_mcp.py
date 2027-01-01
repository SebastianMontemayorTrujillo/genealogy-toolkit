import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import banrep
import dataviva
import guadalajara
import news_archive
import popayan
import rosario
import uanl


class NewsArchiveTest(unittest.TestCase):
    @patch("news_archive.read_public")
    def test_dates_gaps_and_links(self, read):
        nid = "Test_1234-ab"
        base = f"https://news.google.com/newspapers?nid={nid}&dat="
        link = base + "19040229&printsec=frontpage&hl=en"
        first = {"start_date": "19040201", "end_date": "19040228", "num_res": 0}
        second = {"start_date": "19040229", "end_date": "19040229", "num_res": 1,
                  "editions": [{"href_url": link}]}
        def page(*rows):
            obj = {"name": "Gazette", "summary_data": rows, "b_mode": 0}
            return f"<script>_OC_RunBrowse({json.dumps(obj)});</script>".encode()

        find = news_archive.find_newspaper_issues
        for key, day in [("bad&nid=1234", "1904-01-01"), (nid, "1904-1-01"), (nid, "1903-02-29")]:
            with self.assertRaises(ValueError):
                find(key, day)
        read.assert_not_called()
        read.return_value = page(first, second)
        result = find(nid, "1904-02-20")
        read.assert_called_once_with(base + "19040220&b_mode=0", limit=1_000_000)
        self.assertEqual(result["status"], "gap")
        self.assertEqual(result["gap"], {"from": "1904-02-01", "to": "1904-02-28"})
        self.assertEqual(result["issues"], [{"date": "1904-02-29", "count": 1, "url": link}])
        self.assertEqual(find(nid, "1904-02-29")["status"], "listed")
        self.assertEqual(find(nid, "1904-03-01")["status"], "unknown")
        for bad in (b"<html>consent</html>", page(first, first), page(dict(second, editions=[])),
                    page(dict(second, editions=[{"href_url": "https://example.org/"}]))):
            read.return_value = bad
            with self.assertRaisesRegex(ValueError, "calendar"):
                find(nid, "1904-02-20")


class GuadalajaraTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(guadalajara.volumes.cache_clear)
        self.addCleanup(guadalajara.lines.cache_clear)
        self.url = f"https://{guadalajara.SITE}/2020/01/02/matrimonios-1700-1705-1708-1710/"
        self.catalog = {"found": 1, "posts": [{"title": "Matrimonios 1700–1705, 1708, 1710", "URL": self.url}]}

    @patch("guadalajara.read_public")
    def test_ranges_entries_and_local_query(self, read):
        content = "<p>0001 <em>R&iacute;o</em> Verde &amp; Sol<br/>0002 Pinar</p>" * 21
        read.side_effect = [json.dumps(self.catalog), json.dumps({"URL": self.url, "content": content})]
        find = guadalajara.search_guadalajara
        for year in ("1706", "1709"):
            self.assertEqual(find(year)["matches"], [])
        item, = find("1703 matrimonios")["matches"]
        with self.assertRaisesRegex(ValueError, "exact volume"):
            find("verde", "../verde")
        result = find("sol rio", item["volume"])
        self.assertTrue(result["truncated"])
        self.assertEqual(result["url"], self.url)
        self.assertEqual(find("verde", item["volume"], 20)["matches"], [{"text": "0001 Río Verde & Sol"}])
        self.assertEqual(find("sol pinar", item["volume"])["matches"], [])
        self.assertEqual(read.call_count, 2)
        self.assertNotIn("verde", str(read.call_args_list))

    @patch("guadalajara.read_public")
    def test_catalog_pages(self, read):
        posts = [{"title": "Ordenes 1790", "URL": f"{self.url[:-1]}-{i}/"} for i in range(100)]
        read.side_effect = [json.dumps({"found": 101, "posts": posts}), json.dumps(dict(self.catalog, found=101))]
        self.assertEqual(guadalajara.search_guadalajara("1703")["matches"][0]["url"], self.url)
        self.assertIn("page=2", read.call_args.args[0])

    @patch("guadalajara.read_public")
    def test_incomplete_or_misdirected_provider_response(self, read):
        find = guadalajara.search_guadalajara
        read.side_effect = map(json.dumps, [dict(self.catalog, found=2), self.catalog,
                                           {"URL": "https://example.org/", "content": "text"},
                                           {"URL": self.url, "content": "<p></p>"}])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            find("1701")
        item, = find("1701")["matches"]
        for message in ("volume", "Empty"):
            with self.assertRaisesRegex(ValueError, message):
                find("test", item["volume"])


class PopayanTest(unittest.TestCase):
    def test_inventory_fields_and_multiple_pages(self):
        text = ("ARCHIVO GENERAL DE LA NACION MFN......: 0001\nLEGAJO....: 00012 ROLLO No.: 007\n"
                "LUGAR Y FECHAS.: 1720\fDESCRIPCION....: Ejemplo de Río Verde.\nTEMAS...: TIERRAS.\n"
                "SOPORTE....: Microfilme\nARCHIVO GENERAL DE LA NACION MFN......: 0002\n"
                "LEGAJO....: 0012A ROLLO No.:\nLUGAR Y FECHAS.: 1721\n")
        first, other = popayan.records(text)
        self.assertEqual((first["legajo"], first["rollo"], first["fecha"], first["pagina"]),
                         ("00012", "007", "1720", "2"))
        self.assertEqual(first["candidate_signatura"], "CO.AGN.AP.APO..12")
        self.assertEqual(first["descripcion"], "Ejemplo de Río Verde.")
        self.assertEqual(first["temas"], "TIERRAS.")
        self.assertFalse(other["candidate_signatura"] or other["rollo"] or other["descripcion"])
        with self.assertRaises(ValueError):
            list(popayan.records(text.replace("0002", "0003")))
        with patch("popayan.inventory", return_value=popayan.searchable([first] * 21, popayan.COLUMNS)):
            result = popayan.search_popayan("verde rio 1720")
            self.assertTrue(result["truncated"])
            item, = popayan.search_popayan("RÍO", 20)["matches"]
            self.assertEqual(item["url"], popayan.URL + "#page=2")
            self.assertFalse(popayan.search_popayan("Río 1721")["matches"])

    @patch("public_http.urlopen")
    def test_validate_before_extracting(self, send):
        popayan.inventory.cache_clear()
        for query, offset in [("...", 0), ("x" * 101, 0), ("Example", -1)]:
            with self.assertRaises(ValueError):
                popayan.search_popayan(query, offset)
        send.assert_not_called()
        send.return_value = io.BytesIO(b"not the catalog")
        with self.assertRaisesRegex(ValueError, "inventory changed"):
            popayan.search_popayan("Example")
        self.assertEqual(send.call_args.args[0].full_url, popayan.URL)
        send.return_value = io.BytesIO(b"1234")
        with self.assertRaisesRegex(ValueError, "too large"):
            popayan.read_public(popayan.URL, limit=3)


class BanrepTest(unittest.TestCase):
    @patch("banrep.read_public")
    def test_exact_phrase_page_and_checked_locators(self, get):
        for query, offset in [(" ", 0), ("a!b", 0), ("a/b", 0), ("a^b", 0), ("Test", -1)]:
            with self.assertRaises(ValueError):
                banrep.search_banrep(query, offset)
        get.assert_not_called()
        row = {"collection": "/p17054coll26", "pointer": 123, "title": "Diario", "date": "1901-03-04"}

        def response(total, records):
            return json.dumps({"pager": {"start": "21", "total": total}, "records": records})

        get.return_value = response(22, [row, dict(row, pointer=124)])
        result = banrep.search_banrep("  Río   del Valle  ", 20)
        query = parse_qs(urlsplit(get.call_args.args[0]).query)["q"][0]
        self.assertIn("/CISOSEARCHALL^Río del Valle^exact^and/title!date/nosort/20/21/", query)
        self.assertEqual(result["total"], 22)
        self.assertTrue(result["matches"][0]["url"].endswith("/p17054coll26/id/123"))
        get.return_value = response(0, [])
        self.assertEqual(banrep.search_banrep("Unknown", 20)["matches"], [])
        for bad in ("[]", response(21, [dict(row, pointer="../")]),
                    response(21, [dict(row, collection="/other")]), response(21, [])):
            get.return_value = bad
            with self.assertRaises(ValueError):
                banrep.search_banrep("Test", 20)


class DataVivaTest(unittest.TestCase):
    @patch("dataviva.read_public")
    def test_call_number_and_public_scans(self, get):
        key = "EXAMPLE.SC.1,2,D.3"
        row = {"url": {"url": dataviva.ARCHIVE + "/detail/" + "b" * 24},
               "signatura_codificacion": key, "acceso": "Público", "cantidad_imagenes": "8"}
        get.return_value = json.dumps([row])
        item, = dataviva.search_dataviva(key, exact_call_number=True)["matches"]
        params = parse_qs(urlsplit(get.call_args.args[0]).query)
        self.assertEqual(params["signatura_codificacion"], [key])
        self.assertNotIn("$q", params)
        self.assertEqual(item["cantidad_imagenes"], "8")
        self.assertEqual(item["gallery_url"], "https://dataviva.archivogeneral.gov.co/gallery/" + "b" * 24)
        with self.assertRaisesRegex(ValueError, "different call number"):
            dataviva.search_dataviva(key + "0", exact_call_number=True)
        get.return_value = json.dumps([dict(row, cantidad_imagenes="0"), dict(row, acceso="Restringido"),
                                       dict(row, cantidad_imagenes="unknown")])
        for item in dataviva.search_dataviva("Example")["matches"]:
            self.assertNotIn("gallery_url", item)

    @patch("dataviva.read_public")
    def test_window_and_links(self, get):
        with self.assertRaises(ValueError):
            dataviva.search_dataviva("Test", -1)
        get.assert_not_called()
        url = dataviva.ARCHIVE + "/detail/" + "a" * 24
        row = {"url": {"url": url}, "t_tulos": "Example"}
        get.return_value = json.dumps([row] * 21)
        result = dataviva.search_dataviva("Río & Valle", 20)
        params = parse_qs(urlsplit(get.call_args.args[0]).query)
        self.assertEqual(params["$offset"], ["20"])
        self.assertEqual(params["$q"], ["Río & Valle"])
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["matches"]), 20)
        self.assertEqual(result["matches"][0]["url"], url)
        for bad in ({}, [{}], [{"url": {"url": "https://example.org/"}}]):
            get.return_value = json.dumps(bad)
            with self.assertRaises(ValueError):
                dataviva.search_dataviva("Example")


class RosarioTest(unittest.TestCase):
    @patch("public_http.urlopen")
    def test_order_encoding_and_missing_results(self, send):
        with self.assertRaises(ValueError):
            rosario.search_rosario("http://example.org")
        send.assert_not_called()
        page = """1/1<br><table width=100% class=registro>
        <tr><td class=td1>No. de registro:</font></td><td class=td2><b>00001</td></tr>
        </table><table border=1 class=registro>
        <tr><td class=td1>Lugar:</td><td class=td2>Río &amp; Valle</td></tr>
        <tr><td class=td1>Lugar:</td><td class=td2>Otra<br>villa</td></tr></table>"""
        send.return_value = io.BytesIO(page.encode("latin1"))
        hit = rosario.search_rosario("Río Ejemplo")
        self.assertIn("R%EDo+Ejemplo", hit["url"])
        entry, = hit["matches"]
        self.assertEqual(entry["id"], "00001")
        self.assertEqual([f["value"] for f in entry["fields"]], ["Río & Valle", "Otra villa"])
        page2 = page.replace("1/1", "1/2") + page.replace("1/1", "2/2").replace("00001", "00002")
        send.return_value = io.BytesIO(page2.encode("latin1"))
        self.assertEqual([m["id"] for m in rosario.search_rosario("Ejemplo")["matches"]], ["00001", "00002"])
        for notice in ("No se encontraron registros en el catálogo",
                       "<font color=red>No se encontraron registros</font> en el catálogo"):
            send.return_value = io.BytesIO(notice.encode("latin1"))
            self.assertEqual(rosario.search_rosario("Ejemplo")["total"], 0)
        for bad in ("Unavailable", page.replace("1/1", "1/2"), page.replace("00001", "x")):
            send.return_value = io.BytesIO(bad.encode("latin1"))
            with self.assertRaises(ValueError):
                rosario.search_rosario("Ejemplo")

XML = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
                     xmlns:dc="http://purl.org/dc/elements/1.1/">
<rdf:Description rdf:about="https://hemerotecadigital.uanl.mx/items/show/123">
  <dc:title>Test edition</dc:title>
  <dc:date>&lt;a href="ignored"&gt;1910-05-10&lt;/a&gt;</dc:date>
</rdf:Description></rdf:RDF>"""


class NewspaperTest(unittest.TestCase):
    @patch("public_http.urlopen")
    def test_dates_and_links(self, send):
        for value in ["1910", "1910-02-30", "1910-13", "1910-12&x=1"]:
            with self.assertRaises(ValueError):
                uanl.issues(value)
        send.assert_not_called()
        send.return_value = io.BytesIO(XML)
        result, = uanl.issues("1910-05", 2)
        self.assertEqual(result, {"title": "Test edition", "date": "1910-05-10",
                                  "url": "https://hemerotecadigital.uanl.mx/items/show/123"})
        query = parse_qs(urlsplit(send.call_args.args[0].full_url).query)
        self.assertEqual(query["page"], ["2"])
        self.assertEqual(query["advanced[0][terms]"], ["1910-05"])
        for body in [b"broken", b"<html/>", XML.replace(b"uanl.mx", b"example.com")]:
            send.return_value = io.BytesIO(body)
            with self.assertRaises(ValueError):
                uanl.issues("1910-05-10")


class PublicServerTest(unittest.IsolatedAsyncioTestCase):
    async def test_public_only_over_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        script = Path(__file__).with_name("public_mcp.py")
        params = StdioServerParameters(command=sys.executable, args=[str(script)])
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            methods = (await client.list_tools()).tools
            invalid = {"search_monterrey": {"keyword": " "},
                       "search_guadalajara": {"query": " "},
                       "search_rosario": {"query": " "},
                       "search_dataviva": {"query": " "},
                       "search_popayan": {"query": " "},
                       "search_banrep": {"query": " "},
                       "find_newspaper_issues": {"nid": "bad", "day": "1910-01-01"},
                       "read_monterrey_record": {"collection": "x", "volume": "1", "expediente": "1", "folio": "2"},
                       "wikitree_paths": {"child": "Not an ID", "ancestor": "Example-1"},
                       "find_uanl_issues": {"period": "1901"}}
            self.assertEqual(set(invalid), {tool.name for tool in methods})
            for tool in methods:
                self.assertTrue(tool.annotations.read_only_hint and tool.annotations.open_world_hint)
                result = await client.call_tool(tool.name, invalid[tool.name])
                self.assertTrue(result.is_error)
                self.assertIn({"search_monterrey": "public historical phrase",
                               "search_guadalajara": "nonnegative offset",
                               "search_rosario": "historical name",
                               "search_dataviva": "nonnegative offset",
                               "search_popayan": "nonnegative offset",
                               "search_banrep": "historical phrase",
                               "find_newspaper_issues": "12-character nid",
                               "read_monterrey_record": "archive locator",
                               "wikitree_paths": "WikiTree IDs",
                               "find_uanl_issues": "YYYY-MM"}[tool.name], result.content[0].text)

    async def test_public_lookup_output(self):
        import public_mcp

        with patch("monterrey.search", return_value=[["5", "2", "1", "3", "urn:example"]] * 21):
            result = public_mcp.search_monterrey("Example", 20)
            self.assertEqual(result["total"], 21)
            self.assertEqual(result["matches"][0]["folio"], "3")
            self.assertEqual(len(result["matches"]), 1)
        with patch("wikitree.find_paths", return_value=[[("Example-1", "mother", "Example-2")]]):
            result = public_mcp.wikitree_paths("Example-1", "Example-2")
            self.assertEqual(result["paths"][0][0]["parent_role"], "mother")
