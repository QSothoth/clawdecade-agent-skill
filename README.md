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
