[![AwareAI Open Source](docs/assets/awareai-open-source.svg)](https://awareai.io/)

# pqc-aware

**Find out which systems use post-quantum cryptography and where you still need evidence.** Use the agent skill for a read-only review, or the standalone checker to enforce the same policy in CI.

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

## Supported environments

You can review a mixed estate in one inventory. The built-in collectors read local Terraform plans and saved TLS diagnostics. They do not sign in to cloud accounts or scan networks.

| Environment | What pqc-aware can assess |
|---|---|
| **AWS** | Reads ELBv2 listener and target-group protocols separately, so an HTTPS frontend cannot hide a plaintext origin. Reads the encryption setting on standalone EBS volumes; key wrapping needs separate evidence. |
| **Google Cloud** | Identifies global HTTP and HTTPS target proxies in Terraform. An HTTP proxy establishes a plaintext termination point; an HTTPS proxy alone does not establish which key exchange clients negotiate. |
| **Microsoft Azure** | Checks whether a Storage Account permits HTTP on its REST endpoint. Requiring HTTPS does not identify the TLS group or the algorithm used to encrypt stored data. |
| **On-premises and private cloud** | Imports a saved OpenSSL `s_client -brief` diagnostic from a proxy, appliance, or service. Reports the TLS version and recognized negotiated group for that connection, not every client or backend hop. |
| **Kubernetes, SaaS, and other environments** | Accepts operator-supplied configuration, observations, and deployment-specific attestations in the same inventory format. No dedicated cluster or SaaS collector is included. |

### What the policy checks

- **Connections and identity:** Evaluate transport, key establishment, and authentication signatures separately. For a site-to-site VPN, supply evidence from both peers; the TLS collector does not parse IPsec negotiations.
- **Stored data and recovery:** Check the cipher protecting a volume or backup and the scheme wrapping its data key. A backup encrypted with AES can still depend on an RSA-wrapped key for recovery.
- **Software and firmware:** Review artifact signatures and the algorithms an update or secure-boot verifier accepts. The catalog also covers hashes, message authentication codes, and key derivation.

See the [platform guide](docs/platforms.md) for runnable multicloud and on-premises examples and a VPN evidence checklist.

## Make it a required CI check

The optional Python CLI runs without an agent. Give it an inventory and an independently maintained list of what must be assessed:

```sh
pqc-aware check inventory.json --scope scope.json --profile enterprise
```

The checker blocks on known violations **and** missing evidence. Use `--format json` to retain findings by asset and rule. A time-limited exception can waive a named violation, but it cannot turn missing evidence into a pass.

The `enterprise` and `nss` profiles are migration checks, not certifications. See [CLI installation, policies and CI setup](docs/policy-and-ci.md) or inspect the [rule catalog](skills/pqc-aware/references/policy.json).

---

Created by [John Cattrall](https://github.com/johncattrall) at [AwareAI](https://awareai.io/). Licensed under [Apache-2.0](LICENSE) · [Attribution](NOTICE).
