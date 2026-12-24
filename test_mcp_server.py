#!/usr/bin/env python3
"""Unit and optional live smoke tests for mcp_server.py."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import mcp_server

SERVER_PATH = Path(__file__).resolve().parent / "mcp_server.py"


class McpServerUnitTests(unittest.TestCase):
	def test_tools_list_exposes_four_read_only_tools(self) -> None:
		names = [t["name"] for t in mcp_server.TOOLS]
		self.assertEqual(
			names,
			["audit_ai_crawler_readiness", "compare_ai_visibility_costs", "search_clawdecade_docs", "compare_ai_crawler_access"],
		)

	def test_audit_requires_target(self) -> None:
		res = mcp_server.call_tool("audit_ai_crawler_readiness", {"target": "   "})
		self.assertTrue(res["isError"])

	def test_second_input_checked_before_network(self) -> None:
		with mock.patch.object(mcp_server,"http_get") as get:
			for target in ("example.com", "EXAMPLE.com./page", "secret.local", "127.0.0.1",
			               "https://person:secret@public.org/", "https://public.org/?secret=test",
			               "https://public.org/#secret", "public.org:123", "internal", "file:///hidden"):
				r = mcp_server.call_tool("compare_ai_crawler_access",dict(target="example.com",peer=target))
				self.assertTrue(r["isError"])
				self.assertNotIn("secret",str(r))
			get.assert_not_called()

	def reports(self):
		return [dict(hostname=host,auditedAt="2026-12-24T16:56:00Z",httpStatus=200,
		             robotsPolicyVerified=True, crawlerMatrix=[
		                 dict(token=bot, allowed=host=="example.org" or bot!="OAI-SearchBot")
		                 for bot in (*mcp_server.SEARCH_BOTS,"GPTBot")])
		        for host in ("example.com","example.org")]

	def run_pair(self, pair, a="example.com"):
		with mock.patch.object(mcp_server,"http_get",side_effect=list(map(json.dumps,pair))) as get:
			r = mcp_server.call_tool("compare_ai_crawler_access",dict(target=a,peer="example.org"))
		self.assertEqual(get.call_count,2)
		self.assertNotIn("isError",r)
		return r["content"][0]["text"]

	def test_search_training_and_retest(self):
		reports = self.reports()
		reports[0]["crawlerMatrix"][-1]["allowed"] = False
		t = self.run_pair(reports)
		self.assertIn("Blocked on A and allowed on B: OAI-SearchBot.",t)
		self.assertIn("| GPTBot | Block | Allow |",t)
		self.assertIn("a=example.com&b=example.org#diff-workbench-heading",t)

	def test_unverified_fallback_never_becomes_allow(self):
		reports = self.reports()
		reports[1].update(robotsPolicyVerified=False, httpStatus=503, contentSignals={"search":"no"})
		t = self.run_pair(reports,"example.com/privatepath")
		self.assertIn("| OAI-SearchBot | Block | Unknown |",t)
		self.assertIn("search=no",t)
		self.assertIn("page HTTP 503",t)
		self.assertNotIn("privatepath",t)
		self.assertNotIn("Blocked on A",t)

	def test_redirect_and_incomplete_matrix(self):
		pair = self.reports()
		pair[1]["hostname"] = pair[0]["hostname"]
		pair[1]["crawlerMatrix"].pop(1)
		t = self.run_pair(pair)
		self.assertIn("same host",t)
		self.assertIn("Unknown search rules: Claude-SearchBot",t)
		self.assertNotIn("Blocked on A",t)

	def test_single_audit_does_not_share_paths(self):
		with mock.patch.object(mcp_server,"http_get",return_value="# Audit") as get:
			r = mcp_server.call_tool("audit_ai_crawler_readiness",dict(target="example.org/help",fresh=True))
			get.assert_called_once_with("/api/audit?target=https%3A%2F%2Fexample.org%2Fhelp&format=md&fresh=1")
			self.assertNotIn("/help",r["content"][0]["text"])
			self.assertIn("ref=skill",r["content"][0]["text"])

	def test_search_requires_query(self) -> None:
		res = mcp_server.call_tool("search_clawdecade_docs", {"query": ""})
		self.assertTrue(res["isError"])

	def test_compare_rounds_prompts_to_next_tier(self) -> None:
		row = dict(vendorName="Example", plan={"name":"Team"}, totalMonthlyUsd=71,
		           sourceUrl="https://example.org/pricing", verifiedDate="2026-12-16")
		data = dict(query=dict(seats=3, prompts=100, billing="annual"),
		            vendors=[row, dict(row, vendorName="Missing", totalMonthlyUsd=None, plan=None)])
		with mock.patch.object(mcp_server, "http_get", return_value=json.dumps(data)) as mocked:
			res = mcp_server.call_tool("compare_ai_visibility_costs", {"seats":3, "prompts":75, "billing":"annual"})
		mocked.assert_called_once_with("/api/tco?seats=3&prompts=100&billing=annual")
		self.assertNotIn("isError", res)
		for part in ("seats=3&prompts=100&billing=annual&ref=skill", "Requested 75", "Team", "$71/month",
		             "monthly equivalent", "Price unavailable", "2026-12-16", "https://example.org/pricing"):
			self.assertIn(part, res["content"][0]["text"])

	def test_refuses_static_empty_mismatched_or_invalid_quotes(self) -> None:
		q = dict(seats=1, prompts=25, billing="monthly")
		for response in ["# General pricing", json.dumps(dict(query=q, vendors=[])),
		                 json.dumps(dict(query=dict(q,seats=5), vendors=[{}])),
		                 json.dumps(dict(query=q, vendors=[dict(totalMonthlyUsd=-1)]))]:
			with mock.patch.object(mcp_server, "http_get", return_value=response):
				self.assertTrue(mcp_server.call_tool("compare_ai_visibility_costs", {})["isError"])

	def test_does_not_silently_downsize(self) -> None:
		with mock.patch.object(mcp_server, "http_get") as mocked:
			for args in [{"seats":101},{"prompts":501},{"billing":"weekly"},{"prompts":0},{"seats":True}]:
				self.assertTrue(mcp_server.call_tool("compare_ai_visibility_costs", args)["isError"])
			mocked.assert_not_called()

	def test_docs_use_dynamic_endpoint(self) -> None:
		for name in ("README.md", "SKILL.md"):
			doc = (SERVER_PATH.parent / name).read_text()
			self.assertIn("/api/tco?seats=", doc)
			self.assertNotIn("/compare/ai-visibility-tools/index.md?seats=", doc)

	def test_search_builds_well_known_path(self) -> None:
		with mock.patch.object(mcp_server, "http_get", return_value="# Results") as mocked:
			res = mcp_server.call_tool("search_clawdecade_docs", {"query": "peec ai pricing"})
		mocked.assert_called_once_with("/.well-known/search?q=peec%20ai%20pricing")
		self.assertNotIn("isError", res)
		self.assertIn("https://clawdecade.com/agent/?ref=mcp", res["content"][0]["text"])

	def test_server_json_manifest_valid(self) -> None:
		manifest_path = Path(__file__).resolve().parent / "server.json"
		manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
		self.assertEqual(manifest["version"], "1.0.0")
		self.assertEqual(manifest["websiteUrl"], "https://clawdecade.com/agent/")
		self.assertEqual(manifest["packages"][0]["transport"]["type"], "stdio")


def run_live_smoke() -> None:
	requests = [
		{
			"jsonrpc": "2.0",
			"id": 1,
			"method": "initialize",
			"params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1.0"}},
		},
		{"jsonrpc": "2.0", "method": "notifications/initialized"},
		{"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
		{"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_clawdecade_docs", "arguments": {"query": "peec ai pricing"}}},
		{"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "compare_ai_visibility_costs", "arguments": {"seats": 1, "prompts": 25, "billing": "monthly"}}},
	]
	payload = "\n".join(json.dumps(r) for r in requests) + "\n"
	proc = subprocess.run(
		[sys.executable, str(SERVER_PATH)],
		input=payload,
		text=True,
		capture_output=True,
		timeout=30,
		check=True,
	)
	lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
	assert len(lines) == 4, f"expected 4 JSON-RPC responses, got {len(lines)}"
	for resp in lines:
		assert "error" not in resp, f"unexpected error: {resp}"
	assert "search results" in lines[2]["result"]["content"][0]["text"].lower()
	assert "peec ai" in lines[3]["result"]["content"][0]["text"].lower()
	print("Live stdio MCP smoke test passed (4/4 responses).")


if __name__ == "__main__":
	if "--live" in sys.argv:
		sys.argv.remove("--live")
		unittest.main(exit=False)
		run_live_smoke()
	else:
		unittest.main()
