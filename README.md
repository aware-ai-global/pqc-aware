[![AwareAI Open Source](docs/assets/awareai-open-source.svg)](https://awareai.io/)

# pqc-aware

**Check where your systems are ready for post-quantum cryptography—and where the evidence is missing.** Use the agent skill for a read-only review, or the standalone checker to enforce the same policy in CI.

## Install the agent skill

From your project, install directly from GitHub with the [Skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add aware-ai-global/pqc-aware --skill pqc-aware
```

Choose your agent when prompted. No manual clone, file copying, Python checker, or cloud credentials. The shared installer needs Node.js 22.20+.

**Prefer to install inside your agent?**

- **Codex:** Ask `$skill-installer` to **install `skills/pqc-aware` from `aware-ai-global/pqc-aware` on GitHub**.
- **Claude Code:** Run `/plugin marketplace add aware-ai-global/pqc-aware`, then `/plugin install pqc-aware@awareai-pqc`. After loading the plugin, invoke `/pqc-aware:pqc-aware`.
- **omp, Copilot CLI, OpenCode or offline environments:** See the [harness guide](docs/harnesses.md) for discovery paths, invocation, and fallback installation.

## Try a review

> Use pqc-aware to review our load balancer, backup encryption and site-to-site VPN. Show what is configured, what was observed, and what evidence is missing. Do not change anything.

A good review separates the public listener from its backend, the backup cipher from its key wrapping, and VPN capability from negotiated protection. For example:

| Evidence | Finding |
|---|---|
| One client negotiates a permitted hybrid TLS group | **Pass** for that connection; no conclusion about fallback or backend traffic. |
| The load balancer forwards to its origin over HTTP | **Fail** for that hop, even when the frontend passes. |
| A VPN datasheet lists PQ support, but there is no tunnel evidence | **Unknown**, not a pass. |

Works with evidence from **AWS, Google Cloud, Azure, and on-premises systems**. Built-in collectors read selected Terraform resources and saved TLS diagnostics; they do not discover your entire fleet. See [exact coverage and worked examples](docs/platforms.md).

## Make it a required CI check

The optional Python CLI runs without an agent. Give it an inventory and an independently maintained list of what must be assessed:

```sh
pqc-aware check inventory.json --scope scope.json --profile enterprise
```

Missing evidence and known violations both block the gate. The `enterprise` and `nss` profiles are migration checks, not certifications. See [CLI installation, policies and CI setup](docs/policy-and-ci.md) or inspect the [rule catalog](skills/pqc-aware/references/policy.json).

---

Created by [John Cattrall](https://github.com/johncattrall) at [AwareAI](https://awareai.io/). Licensed under [Apache-2.0](LICENSE) · [Attribution](NOTICE).
