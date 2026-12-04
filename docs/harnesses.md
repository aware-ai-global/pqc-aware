# Which harnesses can I use?

## Install from the public GitHub repo

The skill lives at `skills/pqc-aware` in `aware-ai-global/pqc-aware`. Choose **one** install route; do not install both a plugin and a second loose copy in the same harness.

| Route | What to do |
|---|---|
| [Codex skill installer](https://github.com/openai/skills/tree/main/skills/.system/skill-installer) | In Codex: `$skill-installer install skills/pqc-aware from the GitHub repo aware-ai-global/pqc-aware`. Start a fresh session if needed; select `$pqc-aware`. |
| [Claude Code plugin marketplace](https://code.claude.com/docs/en/plugin-marketplaces) | In Claude Code: `/plugin marketplace add aware-ai-global/pqc-aware`, then `/plugin install pqc-aware@awareai-pqc`. Reload plugins or restart, then run `/pqc-aware:pqc-aware`. The `/pqc-aware` spelling in the matrix below is for a loose skill, not a marketplace plugin. |
| [Shared Skills CLI](https://github.com/vercel-labs/skills) | In the consumer project: `npx skills add aware-ai-global/pqc-aware --skill pqc-aware`. Choose your agent; add `-g` for a personal install. Requires Node.js 22.20+; installs the skill, not the Python checker. |

For omp, `.agents/skills/` is a shared discovery root; select a shared-directory target such as Codex (`-a codex`) and confirm with `omp skill list`. `omp skill install @scope/name` refers to omp's **own registry**; a public GitHub repository alone does not create a registry entry. For disconnected systems, use the file-based method below.

## Discovery and invocation

**The enforcement interface is the CLI.** GitHub Actions, GitLab CI, Azure Pipelines, Cloud Build, Jenkins and an on-premises runner can all invoke the same `pqc-aware check` process wherever an appropriate Python environment is supplied. Only GitHub Actions has a bundled integration. No account with an AI provider is needed for Check.

**The advisory interface is a directory of local files** following the [Agent Skills specification](https://agentskills.io/specification). Use one copy of `pqc-aware/` immediately below a skills root. Do not install `SKILL.md` by itself: without `references/policy.json` the agent has no policy. Do not install the repository root as a skill.

| Harness / surface | Project skills root | Personal skills root | How to select it |
|---|---|---|---|
| [omp](https://omp.sh/docs/skills) | `.agents/skills/` or `.omp/skills/` | `~/.agents/skills/` or `~/.omp/agent/skills/` | `/skill:pqc-aware` followed by the review request |
| [Codex CLI / IDE](https://developers.openai.com/codex/skills) | `.agents/skills/` | `~/.agents/skills/` | Choose `pqc-aware` from `/skills` or mention `$pqc-aware` in the agent prompt |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `~/.claude/skills/` | `/pqc-aware` followed by the request |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) | `.github/skills/` or `.agents/skills/` | `~/.copilot/skills/` or `~/.agents/skills/` | `/skills reload`, then `/skills get pqc-aware`; mention `/pqc-aware` |
| [OpenCode](https://opencode.ai/docs/skills/) | `.opencode/skills/` or `.agents/skills/` | `~/.config/opencode/skills/` or `~/.agents/skills/` | Ask it to load skill `pqc-aware` by ID |

**Verification status:** In a clean consumer project, the shared installer fetched `aware-ai-global/pqc-aware` from GitHub and installed the skill for Codex. omp discovered it, and Claude Code independently installed and enabled `pqc-aware@awareai-pqc` from the public GitHub marketplace. These checks cover installation and discovery, not model behavior. Other entries describe upstream-documented interfaces. Cloud agents and containers do not inherit your laptop's home directory; install where the agent runs. Organization or workspace-trust settings can disable discovery.

## Offline install and first review

1. Choose one row and scope above. With the checker installed, for example, run `pqc-aware install-skill .claude/skills` from the **consumer** project for Claude Code. With no checker installed, copy `skills/pqc-aware/` from a reviewed release to the selected root. The destination must end in `pqc-aware/SKILL.md`; keep `references/` beside that file.
2. Open or refresh the session, select the skill, and ask: **“Review the attached load-balancer and backup configuration. Identify the hop, rule ID, evidence basis and what remains unknown. Do not change configuration or probe the network.”** Use sanitized material the harness is permitted to see; a hosted agent may send supplied context to its provider even though the skill itself needs no network.
3. Confirm the answer names the policy version and distinguishes the public listener from the origin, and the payload cipher from key wrapping. The review is advisory regardless of which agent produced it. Run the checker in a trusted job to gate a release.

**Other harness or no skill discovery?** Open `SKILL.md` and its references manually. This is manual playbook use, not native integration. If the harness has shell access it can invoke the CLI, but shell access does not imply automatic skill loading. If it has neither file access nor a shell, use the standalone CLI elsewhere.

**Wrong version or missing skill?** Check the active workspace and install scope, capitalization of `SKILL.md`, the `pqc-aware/` parent name, and duplicate personal/project copies. Inspect the effective skill path in the harness, then restart/reload. To upgrade, compare the new release and policy, replace the whole old directory, and run the [worked examples](platforms.md) before updating the CI pin. The installer does not overwrite local edits.
