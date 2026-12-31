import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Optional MCP SDK unavailable")
class LocalServerTest(unittest.IsolatedAsyncioTestCase):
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
                              "R2,Other,urn:test:2,Compare R1,hidden\n", encoding="utf-8")
            script = Path(__file__).with_name("local_mcp.py")
            params = StdioServerParameters(command=sys.executable,
                                           args=[str(script), str(links), str(ledger)])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                result = await client.call_tool("find_evidence", {"query": "r1"})
                self.assertEqual(result.structuredContent["matches"], [
                    {"id": "R1", "person": "Éxample", "url": "urn:test:1", "observation": "Index"}])
                result = await client.call_tool("find_relationships", {"query": "example R1 P1"})
                self.assertEqual(result.structuredContent["matches"][0]["verification_status"], "uncertain")
                blank = await client.call_tool("find_evidence", {"query": " "})
                self.assertTrue(blank.isError)
                shared = await client.call_tool("common_ancestors", {"left_id": "C1", "right_id": "C2"})
                hit, = shared.structuredContent["matches"]
                self.assertEqual(hit["left_id"], "P1")
                self.assertEqual(hit["left_path"][0]["verification_status"], "uncertain")

            ledger.write_text("id,person,url,evidence_ids,authority,collection,alternate_urls,observation,private\n"
                              "R1,Example,urn:test:1,R1 R3,Archive,Marriages,urn:test:3,Index,hidden\n"
                              "R2,Other,urn:test:2,R2,Archive,Births,,Compare R3,hidden\n", encoding="utf-8")
            other = Path(folder) / "other.csv"
            other.write_text("child_id,child_name,parent_id,parent_name\nC1,Other,X,Example\n", encoding="utf-8")
            pairs = Path(folder) / "pairs.csv"
            pairs.write_text("left_id,right_id\nP1,X\n", encoding="utf-8")
            params.args.extend(["--other", str(other), "--pairs", str(pairs)])
            async with stdio_client(params) as streams, ClientSession(*streams) as client:
                await client.initialize()
                result = await client.call_tool("find_evidence", {"query": "r3"})
                hit, = result.structuredContent["matches"]
                self.assertEqual((hit["id"], hit["alternate_urls"]), ("R1", "urn:test:3"))
                self.assertNotIn("private", hit)
                result = await client.call_tool("find_evidence", {"query": "archive marriages"})
                self.assertEqual(result.structuredContent["matches"], [hit])
                shared = await client.call_tool("common_ancestors", {"left_id": "C1", "right_id": "C1"})
                hit, = shared.structuredContent["matches"]
                self.assertEqual((hit["left_id"], hit["right_id"]), ("P1", "X"))
