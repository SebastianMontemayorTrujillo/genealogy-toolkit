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
            links.write_text("child_name,parent_name,parent_id,verification_status,evidence_ids\n"
                             "Child,Éxample,P1,uncertain,R1\n", encoding="utf-8")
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
