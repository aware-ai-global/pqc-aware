# Platform coverage and worked examples

Use **Review** for an architecture, code or operations assessment. Use **Check** when you have an inventory and an independently owned scope. The policy is organized by cryptographic purpose, not cloud brand. You can put a Google Cloud ingress, Azure backend, AWS archive and on-premises VPN into the same inventory. Automatic extraction is intentionally narrower than policy coverage.

| Environment | Built-in offline evidence extraction | What you still need from the operator |
|---|---|---|
| AWS | Terraform: ELBv2 listeners and target groups (`aws_lb_*` / `aws_alb_*` listener and target-group types), standalone `aws_ebs_volume.encrypted`. Explicit HTTP is plaintext. Encrypted EBS supports a configured AES-256 strength finding. | Connection logs for negotiated groups; origin, VPN-peer and KMS/backup evidence. A plan cannot tell you what is actually running. [ELB policies](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/describe-ssl-policies.html) · [EBS encryption](https://docs.aws.amazon.com/ebs/latest/userguide/how-ebs-encryption-works.html) |
| Google Cloud | Terraform: global `google_compute_target_http_proxy` and `google_compute_target_https_proxy`. An HTTP proxy describes plaintext at that termination; HTTPS alone does not identify its version or key exchange. | Forwarding-rule attachment, effective frontend SSL policy, origin protocol, Cloud VPN peer negotiation and Cloud KMS key protection. A proxy type is not evidence of reachability. [Google Cloud target proxies](https://cloud.google.com/load-balancing/docs/target-proxies) |
| Microsoft Azure | Terraform: `azurerm_storage_account.https_traffic_only_enabled`. Explicit `false` permits HTTP for the storage REST endpoint. `true` does not identify a PQ handshake, payload cipher or wrapping algorithm. | Application Gateway/Front Door frontend and backend configuration, Key Vault or Managed HSM key operations, disk/backup protection and VPN Gateway peer evidence. Do not infer SMB or NFS settings from the REST control. [Azure secure transfer](https://learn.microsoft.com/en-us/azure/storage/common/storage-require-secure-transfer) |
| On-premises / private cloud | A saved OpenSSL brief diagnostic from an authorized TLS connection, using `collect-tls`. Works with a local reverse proxy, appliance or service; also works for a cloud endpoint. No inbound access or cloud identity required. | Effective proxy/listener configuration, both sides of VPNs, application crypto, PKI, SAN/volume encryption, HSMs, offline backups, boot/update verifiers. There is no appliance login, network discovery, packet capture or non-TLS VPN parser. |
| Other clouds, Kubernetes, SaaS, embedded | Same skill and inventory schema. TLS import where applicable. No dedicated provider or cluster collector. | Identify service, product version, region/tenant and observation date. Use redacted exports or specific attestations. A provider roadmap is capability, not evidence of deployed use. |

## Try a three-cloud infrastructure plan

The following runs from the project checkout after installing the CLI. [The sample plan](../examples/multicloud-plan.json) and all evidence examples are illustrative and contain no production records.

```sh
pqc-aware collect-tfplan examples/multicloud-plan.json > inventory.json
pqc-aware check inventory.json --scope examples/multicloud-scope.json --profile enterprise
```

**Expected: exit 1.** The Google HTTP proxy and Azure account allowing HTTP both violate the transport target. Neither finding claims traffic was actually sent. The AWS volume matches the enterprise bulk algorithm-strength rule; its key wrapping remains unknown. Correcting the two HTTP settings does not automatically turn the report green: HTTPS still needs usable evidence and the backup key still needs an owner.

Use full resource addresses (including module paths) as plan inventory IDs. Supported provider/resource pairs are explicit; a resource of the same type from another provider is not assumed equivalent. Partial/deferred plans, absent `complete: true` and state-only exports are not accepted. Computed or masked configuration values do not establish a setting. Check the `coverage.skipped_addresses` list and reconcile it with the service inventory; do not define scope by deleting everything the collector skipped.

## Try an on-premises TLS observation

```sh
pqc-aware collect-tls examples/on-prem-tls.txt --asset dc1/ingress > ingress.json
pqc-aware check ingress.json --scope examples/on-prem-scope.json
```

**Expected: exit 3, not a pass.** One sample matches the enterprise transport and key-establishment rules. It does not show that all client classes are required to use a PQ group, how the endpoint authenticates, or what happens after TLS termination. The independently authored scope asks those questions.

For actual use, import one clean [`openssl s_client -brief`](https://docs.openssl.org/3.5/man1/openssl-s_client/) diagnostic from your approved validation process. Keep stderr separate from application output. Record the target identity/hostname verification, client class, time and capture provenance outside the transcript. The reader expects a successful certificate-verified summary and uses the exact negotiated-group field when recognized; offered groups and a cipher-suite name are not evidence of the selected group. Unsupported output and certificate errors must not become passes. Label the correct physical hop: a public frontend sample says nothing about its backend.

## Where there is no collector: VPN and backup walkthrough

1. **Scope the two peers**, not just “VPN enabled.” For a branch tunnel ask for both ends' effective allowed key exchanges and authentication methods, and a redacted observation from establishment and rekey. Record a failover peer under another asset ID if its configuration differs. Do not attach PSKs, private keys, full device configs or payloads.
2. **Attribute evidence to the correct purpose.** `AES-256-GCM` in an IPsec security association describes bulk encryption, not how IKE established keys. Require `key-establishment` and the applicable authentication evidence separately. If authentication uses a non-signature method not covered by a current rule, do not label it a signature to force a match: report the coverage gap. Do not substitute a TLS group name for an IKE or SSH mechanism.
3. **Follow the backup key to recovery.** Record the data cipher, every wrapped-key recipient and the key protection used by off-site restore. A KMS key ID does not identify the wrapping scheme. Use `attested` only for an attributable, deployment-specific statement; a vendor features page is `supported`. Keep old retained copies in scope after changing the writer.
4. **Resolve an unknown, do not just suppress it.** Replace an unresolved row only when stronger evidence answers that exact question. Keep alternative paths, fallback schemes and conflicting evidence visible. Run `check` again. If there is no trusted evidence, the right result remains unknown.

[Example inventory](../examples/inventory.json) and [scope](../examples/scope.json) show how this looks end to end. If you operate in a disconnected environment, import a reviewed wheel and these files; neither collector nor the checker calls a provider, contacts an endpoint or downloads policy.
