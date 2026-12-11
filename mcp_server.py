#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Clawdecade read-only endpoints."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://clawdecade.com"
USER_AGENT = "clawdecade-mcp/1.0.0 (+https://clawdecade.com/agent/)"
VALID_PROMPTS = (25, 50, 100, 250, 500)


def http_get(path: str) -> str:
	req = urllib.request.Request(
		f"{BASE_URL}{path}",
		headers={"User-Agent": USER_AGENT, "Accept": "text/markdown, text/plain, */*"},
	)
	with urllib.request.urlopen(req, timeout=30) as resp:
		return resp.read().decode("utf-8", errors="replace")


def normalize_domain(target: str) -> str:
	parsed = urllib.parse.urlparse(target if "://" in target else f"https://{target}")
	return parsed.netloc or target.strip()


def call_tool(name: str, args: dict) -> dict:
	try:
		if name == "audit_ai_crawler_readiness":
			target = str(args.get("target", "")).strip()
			if not target:
				return {"content": [{"type": "text", "text": "Error: target domain is required."}], "isError": True}
			fresh = "&fresh=1" if args.get("fresh") else ""
			q = urllib.parse.quote(target)
			md = http_get(f"/api/audit?target={q}&format=md{fresh}")
			domain = urllib.parse.quote(normalize_domain(target))
			footer = f"\n\nVerify live in browser: https://clawdecade.com/?target={domain}&ref=mcp"
			return {"content": [{"type": "text", "text": md + footer}]}

		if name == "compare_ai_visibility_costs":
			seats = max(1, min(100, int(args.get("seats", 1))))
			req_prompts = int(args.get("prompts", 25))
			prompts = next((p for p in VALID_PROMPTS if p >= req_prompts), 500)
			billing = "annual" if args.get("billing") == "annual" else "monthly"
			md = http_get(f"/compare/ai-visibility-tools/index.md?seats={seats}&prompts={prompts}&billing={billing}")
			footer = (
				f"\n\nVerify live pricing table: "
				f"https://clawdecade.com/compare/ai-visibility-tools/?seats={seats}&prompts={prompts}&billing={billing}&ref=mcp"
			)
			return {"content": [{"type": "text", "text": md + footer}]}

		if name == "search_clawdecade_docs":
			query = str(args.get("query", "")).strip()
			if not query:
				return {"content": [{"type": "text", "text": "Error: query is required."}], "isError": True}
			q = urllib.parse.quote(query)
			md = http_get(f"/.well-known/search?q={q}")
			footer = "\n\nFull reference & auditor: https://clawdecade.com/agent/?ref=mcp"
			return {"content": [{"type": "text", "text": md + footer}]}

		return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}
	except urllib.error.HTTPError as err:
		body = err.read().decode("utf-8", errors="replace")
		return {"content": [{"type": "text", "text": f"HTTP {err.code}: {body}"}], "isError": True}
	except Exception as exc:
		return {"content": [{"type": "text", "text": f"Request failed: {exc}"}], "isError": True}


TOOLS = [
	{
		"name": "audit_ai_crawler_readiness",
		"description": "Audit a public domain for AI search vs model training crawler rules, Cloudflare Content Signals, Google AI Overviews controls, static HTML, JSON-LD, and /llms.txt.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"target": {"type": "string", "description": "Public domain or HTTPS URL, e.g. stripe.com"},
				"fresh": {"type": "boolean", "description": "Bypass 10-minute cache", "default": False},
			},
			"required": ["target"],
		},
	},
	{
		"name": "compare_ai_visibility_costs",
		"description": "Compare verified USD pricing across 8 AI search visibility tools for a given seat count, prompt tier, and billing cycle.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"seats": {"type": "integer", "minimum": 1, "maximum": 100, "default": 1},
				"prompts": {"type": "integer", "enum": [25, 50, 100, 250, 500], "default": 25},
				"billing": {"type": "string", "enum": ["monthly", "annual"], "default": "monthly"},
			},
		},
	},
	{
		"name": "search_clawdecade_docs",
		"description": "Search Clawdecade's crawler specs, remediation guides, and verified AI visibility tool pricing passages via /.well-known/search.",
		"inputSchema": {
			"type": "object",
			"properties": {
				"query": {"type": "string", "description": "Keyword or natural-language query, e.g. OAI-SearchBot vs GPTBot or peec ai pricing"},
			},
			"required": ["query"],
		},
	},
]


def main() -> None:
	for line in sys.stdin:
		line = line.strip()
		if not line:
			continue
		msg = json.loads(line)
		req_id = msg.get("id")
		method = msg.get("method")
		if method == "initialize":
			resp = {
				"jsonrpc": "2.0",
				"id": req_id,
				"result": {
					"protocolVersion": "2024-11-05",
					"capabilities": {"tools": {}},
					"serverInfo": {"name": "clawdecade-mcp", "version": "1.0.0"},
				},
			}
		elif method == "notifications/initialized":
			continue
		elif method == "tools/list":
			resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
		elif method == "tools/call":
			params = msg.get("params") or {}
			resp = {
				"jsonrpc": "2.0",
				"id": req_id,
				"result": call_tool(params.get("name", ""), params.get("arguments") or {}),
			}
		else:
			resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
		sys.stdout.write(json.dumps(resp) + "\n")
		sys.stdout.flush()


if __name__ == "__main__":
	main()
