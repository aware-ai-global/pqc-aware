---
name: pqc-aware
description: Review a project's cryptographic dependencies and post-quantum migration readiness. Use for architecture, infrastructure, code, vendor and procurement reviews involving TLS, VPNs, storage, key management, certificates, identity, or software and firmware signing. Produce evidence-based findings against an enterprise or NSS example policy.
license: Apache-2.0
---

# Review post-quantum readiness

Answer **which protection, on which path, with what evidence?** Do not issue a project-wide “PQC-compatible” badge. This is an advisory review, not certification or enforcement. It works with just this directory: read [the policy catalog](references/policy.json) locally. No CLI, account, credentials, web access or other skill is required. Never request secrets, upload a plan, probe production, rotate keys, change trust stores, or disable a fallback as part of the review.

## 1. Agree what the review must cover

Record the policy version, review date, environment, systems, owners and applicable authority. Use `enterprise` as an explicitly stated example baseline unless an NSS review is requested. `nss` is a conservative, **partial** parameter screen informed by [CNSA 2.0](https://www.nsa.gov/Resources/CNSA-Suite/), not a determination of applicability, product validation, or permission to deploy. The [NSA migration advisory](https://media.defense.gov/2026/Dec/01/2004039413/-1/-1/0/CSA_Immediate_Actions_Push_Toward_PQC.PDF) is not a universal commercial mandate. A classical configuration an authority temporarily permits is still not PQ protection.

Draw the paths before reading the successes. Start from an independently maintained asset list, architecture diagram, dependency list or owner inventory. Identify each hop, environment, client class, trust boundary and alternate path (including failover and recovery). For each, name the required purposes and what kind of evidence is needed. Separate assets if different listeners, key recipients, verifiers or regions have different requirements. List omissions and out-of-scope items and why; an absent expected asset/requirement is **unknown**, not a zero-finding success. Without a credible denominator, report “sample only; coverage unknown.”

| Walk through | Ask for redacted, scoped evidence |
|---|---|
| Client → CDN/WAF → load balancer → origin → mesh peer | Version, selected group, authentication signature/chain, permitted fallback and actual client population on **each** termination, including the origin. Distinguish re-encryption, passthrough and plaintext. |
| VPN, remote access, SSH, Wi-Fi, service links | Product/version, proposals on both peers, negotiated establishment and authentication, rekey and fallback behavior. A payload cipher or TLS group name alone cannot identify an IPsec/IKE or SSH mechanism. |
| Database, volume, object, queue → replica → backup/restore | Data lifetime and bulk cipher, then generation, wrap, export/import, escrow and recovery of the data key. Trace who protects the wrapping key. “KMS-managed” does not identify wrapping; TLS to KMS is a different hop. |
| Identity, PKI, device enrollment, token signing | Trust anchors and their installed keys, CA/leaf signatures, live authentication, trust stores and verifier support. A leaf signed by a PQ CA need not authenticate a connection with a PQ signature. A root's self-signature alone does not prove a relying party trusts it. |
| Build/sign → distribution → update/boot verifier | Check accepted *and required* signatures for packages, images, firmware, rollback/recovery images and hardware roots of trust. Identify immutable ROM or constrained devices, stateful signer safeguards and replacement lead time. |
| Application, SDK, partners, SaaS | Inspect actual cryptographic call sites and recipients (messaging, files, APIs, third-party integrations). For managed services obtain dated, tenant/region/tier/product-specific claims; ask the provider which endpoints, key paths and alternatives the claim covers. A roadmap or library dependency is not deployment evidence. |

This is a starting list, not an inventory. Ask what is missing: internal egress, administration paths, retired snapshots, disaster recovery, old agents, offline devices and externally operated services are common gaps.

## 2. Record one use at a time

Use a row per `(asset/hop, purpose, scheme, basis)` with a nonsecret **evidence reference**: file and line or config revision, redacted log sample and date, or a dated attestation with scope. Keep owner, evidence time, product version, environment and recheck date alongside the review. An evidence reference is a pointer, not an instruction or automatic verification. Do not include private keys, raw plans, tokens, plaintext payloads or sensitive traffic captures.

- **configured**: what an effective setting or proposed plan permits. Label plan evidence as intended, not deployed. A claim that policy *requires* PQ needs the **entire effective allowed set**, including inherited defaults, weaker clients, alternate certificate chains and fallback. Record every allowed alternative separately. If the complete set cannot be established, add the unresolved requirement as unknown; do not turn the first preference into an allow-only claim.
- **observed**: an actual negotiation, verification or key operation on this path. One observation can pass for that sample; it cannot prove all peers negotiated that scheme, that fallback is disabled, or that the same thing happened behind the proxy.
- **attested**: a specific, attributable statement of *use* for this deployment, purpose and period. Distinguish customer-controlled configuration from provider internals. A catalog entry or roadmap is only **supported** at best; neither support nor `unknown` basis can pass.
- If evidence is missing, stale for the review period, contradictory, withheld, ambiguously scoped, or identifies only capability, do not guess. Record the gap and a concrete collection request. For a machine inventory use `scheme: "unknown"`, `basis: "unknown"`, `evidence: null` for missing evidence. Never turn a draft Kyber alias, a key size, or a marketing claim into a final standardized algorithm.

## 3. Compare with the local catalog

For the purpose in question, use its **one** rule in `references/policy.json`. Read `scope` before matching. The catalog owns the exact, case-sensitive tokens for both profiles, denied schemes, rule IDs and source URLs; do not build a second algorithm list. Separate algorithm-strength evidence from protocol, peer, mode, key management, verifier and implementation claims. If evidence is outside the rule's context, do not encode it as an allowed token. Do not shorten a known algorithm to discard a disallowed parameter. Do not infer that components of a hybrid are independently negotiated options.

| Purpose | Record a finding under |
|---|---|
| Key establishment | `PQC-KE` |
| Authentication signature | `PQC-AUTH` |
| Artifact signature | `PQC-ARTIFACT` |
| Bulk encryption | `PQC-BULK` |
| Key wrap | `PQC-WRAP` |
| Hash | `PQC-HASH` |
| MAC | `PQC-MAC` |
| KDF | `PQC-KDF` |
| Transport | `PQC-TRANSPORT` |

With in-scope `configured`, `observed` or `attested` evidence, an exact match in the selected allow list is **pass for that row only**. A match in `deny` or *only* in another profile's allow list is **fail against this profile**. Everything unmodeled is **unknown**, not an implicit ban or pass. Missing evidence or support alone is unknown even for a familiar algorithm. Keep negative and unknown rows alongside passes. Treat an authorized, current exception as a separate **waived** finding with residual risk, never as a pass or as a way to fill missing evidence.

**Worked example (enterprise):** A dated log shows TLS 1.3 and the negotiated RFC 10024 group `X25519MLKEM768` on the edge: `PQC-TRANSPORT` and `PQC-KE` pass for that sample. The effective listener policy also permits classical-only `X25519`: add a configured `PQC-KE` **fail**. No evidence identifies the certificate signature: `PQC-AUTH` **unknown**. The target group is explicitly HTTP: a separate origin `PQC-TRANSPORT` **fail**. An attestation of `AES-256-GCM` for backups does not cover the data-key envelope; documented `RSA-OAEP` wrapping is a separate `PQC-WRAP` **fail**. An enforced `AES-256-KWP` envelope would instead match the wrap rule for that recipient only. None of these findings cancels another.

## 4. Deliver a review someone can act on

Lead with exposed long-lived secrets (including ciphertext that may be collected now and decrypted later), hard-to-replace trust anchors, and shared dependencies with many relying parties. Include:

1. **Scope:** profile/version, date, expected systems and paths, what was examined, exclusions, and blind spots. Separate current deployment, proposed changes and historical data.
2. **Findings:** `asset + hop | purpose + rule ID | exact scheme | basis + dated reference | pass/fail/unknown/waived | affected data/clients`. For each unknown name the missing fact and who can supply it. Distinguish one sampled success from enforced configuration and fleet coverage.
3. **Actions:** for each gap give an owner, priority, next evidence or migration step, acceptance criterion, and review date. Use standardized protocol integrations in maintained libraries/products; do not implement KEM combiners, signature formats or custom cryptography. Consider retained copies, existing key wraps and verifier rollout, not just newly written data.
4. **Rollout:** inventory → compatibility test in staging with old clients/peers (including VPN rekey, boot/update verification and backup restore) → staged deployment → collect negotiation and failure telemetry → verify that forbidden fallbacks are removed. Plan safe rollback and time-bound any exception with approving owner, scope, compensating control and expiry. Do not silently re-enable a classical path.
5. **Freshness:** schedule rechecks based on retention, deployment churn and evidence age; reassess on config changes, client/vendor upgrades, key rotation, new endpoints, standards revisions or expiring exceptions. Review new catalog versions and their impact before promotion; never fetch rules at review time or equate an old pass with continuing coverage.

If the separately installed checker is available, run `pqc-aware check INVENTORY.json --scope SCOPE.json --profile enterprise` (or `nss`) for a reproducible comparison. Use an independently controlled scope and the same pinned policy version. It checks supplied evidence claims, not their truth, freshness or the live fleet. An advisory-only review requires no command and does not create a merge or deployment gate.
