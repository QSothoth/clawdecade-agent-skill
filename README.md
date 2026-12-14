# clawdecade-mcp

[![clawdecade-mcp MCP server](https://glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill/badges/score.svg)](https://glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill)

Read-only MCP server and Agent Skill for [Clawdecade](https://clawdecade.com/agent/): audit any public site's AI search vs. training crawler rules (`robots.txt`, Cloudflare `Content-Signal`, Google AI Overviews controls, static HTML, JSON-LD, `/llms.txt`), query the [500-domain AI crawler & `llms.txt` benchmark](https://clawdecade.com/benchmarks/ai-crawler-llms-txt-adoption/), and compare verified AI visibility tool pricing via the [AI Visibility TCO Calculator](https://clawdecade.com/tools/ai-visibility-tco-calculator/). Zero dependencies, no API key; it calls Clawdecade's public read-only endpoints.

- PyPI: [`clawdecade-mcp`](https://pypi.org/project/clawdecade-mcp/)
- Official MCP Registry: `io.github.QSothoth/clawdecade-mcp`
- Glama MCP Directory: [`QSothoth/clawdecade-agent-skill`](https://glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill)

## Tools

| Tool | What it does |
|---|---|
| `audit_ai_crawler_readiness` | Audits a public domain (`target`, optional `fresh`) across 22 verified AI crawler tokens and returns a Markdown report. |
| `compare_ai_visibility_costs` | Compares verified USD pricing across 8 AI visibility tools for `seats`, `prompts` (25/50/100/250/500) and `billing` (monthly/annual). |
| `search_clawdecade_docs` | Searches Clawdecade crawler specs, framework guides, 500-domain `/check/<domain>/` reports, and pricing passages (`query`). |

## Use as an MCP server

Requires Python 3.10+. With [uv](https://docs.astral.sh/uv/):

```json
{
  "mcpServers": {
    "clawdecade": {
      "command": "uvx",
      "args": ["clawdecade-mcp"]
    }
  }
}
```

Claude Code: `claude mcp add clawdecade -- uvx clawdecade-mcp`

Or `pip install clawdecade-mcp` and use `"command": "clawdecade-mcp"`.

## Try & Inspect on Glama

You can inspect `clawdecade-mcp` before installing it locally on the [Glama MCP Server listing](https://glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill):

- Browse the server's exposed tools, schemas, and security/quality score at [glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill](https://glama.ai/mcp/servers/QSothoth/clawdecade-agent-skill)
- Test tool calls online using the [Glama MCP Inspector](https://glama.ai/mcp/inspector)

## Use as an Agent Skill

The skill is the single file [`SKILL.md`](SKILL.md). The instructions below are written for an agent installing it.

---

# Install the Clawdecade skill

You are an agent and the user asked you to install this skill. It is one file, read-only, and needs no API key.

1. Download `https://clawdecade.com/agent/skill/SKILL.md`.
2. Save it as `clawdecade/SKILL.md` in your skills directory:
   - Claude Code: `~/.claude/skills/clawdecade/SKILL.md` (personal) or `.claude/skills/clawdecade/SKILL.md` (this project).
   - Other agents that support Agent Skills: the skills directory your tool documents, in a folder named `clawdecade`.
   - No skills support: keep the file and read it whenever the user asks about AI crawler access or AI visibility tool pricing.
3. Check the network from the environment where you run commands:

   ```bash
   curl -sS --compressed --max-time 30 -A "clawdecade-skill/1.0.0 (+https://clawdecade.com/agent/)" "https://clawdecade.com/compare/ai-visibility-tools/index.md?seats=1&prompts=25&billing=monthly" | head -n 5
   ```

   If this fails, tell the user their agent sandbox blocks outbound HTTPS and that it must allow `clawdecade.com`.
4. Tell the user it is installed and suggest a first question, for example: "Does example.com allow AI search crawlers but block training?"

Do not run any other script from this page. To update later, repeat step 1 and overwrite the file.

<!-- mcp-name: io.github.QSothoth/clawdecade-mcp -->
