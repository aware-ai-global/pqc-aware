# Enforce a PQC policy in CI

The checker decides whether **supplied evidence** satisfies a versioned policy for an independently declared scope. It does not verify the truth or freshness of a log or attestation. A reviewed Terraform plan describes intended state; it is not a measurement of the deployed service.

## Install the checker (not needed for the advisory skill)

From a reviewed checkout with Python 3.10+:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
pqc-aware check examples/inventory.json --scope examples/scope.json
```

The included example intentionally returns exit 1: plaintext origin traffic and RSA backup key wrapping violate the enterprise baseline. No agent, credentials or live network access is needed to run `check`.

## Define scope independently of collection

A trusted owner lists the expected assets, hops, cryptographic purposes, and required evidence bases in the [scope](../examples/scope.json). Keep it in a protected policy repository or independently reviewed path. Never generate scope by selecting just the assets a collector happened to recognize. A missing required asset must remain visible.

The [inventory](../examples/inventory.json) has `schema_version: 1` and an `assets` array. Give each asset a stable `id`, a `surface`, and a `uses` array. Each use requires a `purpose`, a case-sensitive `scheme` from the [catalog](../skills/pqc-aware/references/policy.json), a `basis`, and an `evidence` reference (or `null` if missing). Include **every allowed fallback**. Give distinct peers, trust boundaries and client classes separate IDs when they have different requirements.

| Evidence basis | What it establishes |
|---|---|
| `configured` | A setting permits a scheme. Identify whether the setting is proposed or effective. |
| `observed` | A specific connection or operation used the scheme. Not proof that other clients cannot fall back. |
| `attested` | A supplier or operator identifies the scheme used by this deployment for this purpose. |
| `supported` / `unknown` | Capability only, or no usable evidence. Neither can satisfy a required basis. |

Require both configured and observed evidence where appropriate. Separate bulk encryption from key wrapping, key exchange from authentication, and the listener from its backend. For signing, include the verifier. The checker evaluates all supplied uses, not just the required ones. Generate evidence in a trusted job, retain dated supporting records privately, and never include private keys, raw traffic, or sensitive plan files in reports.

## Import evidence

```sh
terraform show -json saved.tfplan > protected.tfplan.json
pqc-aware collect-tfplan protected.tfplan.json > inventory.json
pqc-aware check inventory.json --scope scope.json --format json
```

Handle Terraform JSON in a protected work directory. The collector requires a complete plan, not a state dump. It rejects partial/deferred plans and plans without `complete: true`. Reconcile `coverage.skipped_addresses` with your asset register. For runtime observations, `pqc-aware collect-tls examples/on-prem-tls.txt --asset dc1/ingress` imports one saved TLS diagnostic without opening a connection. See the [platform guide](platforms.md) for worked examples and gaps.

## Interpret the exit code

| Exit | Result | Meaning |
|---|---|---|
| `0` | `pass` or `waived` | Meets the scoped policy, or relies on an explicit current exception. Preserve that distinction in reports. |
| `1` | `fail` | At least one known violation. Other findings can still be unknown. |
| `2` | Input or invocation error | The check did not complete. Fix the inputs or job. |
| `3` | `unknown` | Missing asset, missing evidence basis, or unmodeled scheme. Obtain evidence or review the policy. |

### Grant a temporary exception

Add an entry to the `exceptions` array in the **trusted scope**, not the inventory under review:

```json
{"asset":"data/customer-backup","purpose":"key-wrap","scheme":"RSA-OAEP","owner":"storage team","reason":"legacy recovery appliance","control":"isolate and monitor restore access","until":"2027-01-31"}
```

The asset and purpose must already be required. The exception is limited to that asset, purpose and scheme; the end date is inclusive in UTC. A waiver never supplies missing evidence. Use separately protected scopes for environments or profiles with different exception policies.

## Require the check

Any CI runner can invoke `pqc-aware check` and propagate the exit status. The [GitHub composite action](../action.yml) accepts `inventory`, `scope` and optional `profile` on a Linux runner with Python 3.10+ and venv. Paths are relative to the job workspace. Pin the action to a reviewed full commit SHA from `aware-ai-global/pqc-aware`. For offline jobs, install a reviewed wheel from your artifact store with `pip install --no-index --no-deps ./dist/*.whl`; building from source needs a build backend.

Protect the checker, scope, collectors and exception policy from changes made by the PR being checked. Do not run untrusted code with production credentials. Start in report-only mode to identify gaps, then require the check in branch or deployment rules. A missing checker must fail the job, not fall back to an agent's opinion.

## Maintain the policy

`enterprise` is this project's migration baseline. `nss` is a narrower, partial algorithm screen informed by CNSA 2.0, not NSA approval or certification. Consult the [NSA migration announcement](https://www.nsa.gov/Press-Room/Press-Releases-Statements/Press-Release-View/Article/4662430/nsa-advises-immediate-transition-to-post-quantum-cryptography-to-protect-nation/), [NIST PQC standards](https://www.nist.gov/pqcrypto) and [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html) for their respective scopes.

Change the catalog, cite the authority, add a decision test, and release the skill and CLI together. Compare old and new verdicts on representative inventory before changing an enforced pin. Policy is not downloaded at runtime. From an installed checkout, run `python -m unittest discover -s tests -v`.
