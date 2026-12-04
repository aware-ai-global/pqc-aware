import argparse
from datetime import datetime, timezone
from importlib.resources import files
import json
from pathlib import Path
import sys

from .checker import check
from .tfplan import collect
from .tls_capture import collect as collect_tls


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError(f"invalid JSON number: {value}")


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=unique_keys, parse_constant=invalid_number)


def install(root, bundle):
    dest = root / "pqc-aware"
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "references").mkdir()
    (dest / "SKILL.md").write_bytes(bundle.joinpath("SKILL.md").read_bytes())
    for item in bundle.joinpath("references").iterdir():
        if item.name.endswith((".json", ".md")) and item.is_file():
            (dest / "references" / item.name).write_bytes(item.read_bytes())
    print(dest)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pqc-aware", description="Review post-quantum readiness and enforce evidence policy.")
    commands = parser.add_subparsers(dest="command", required=True)
    gate = commands.add_parser("check", help="evaluate inventory against a separately controlled scope")
    gate.add_argument("inventory", type=Path)
    gate.add_argument("--scope", type=Path, required=True)
    gate.add_argument("--profile", default="enterprise", choices=("enterprise", "nss"))
    gate.add_argument("--format", choices=("text", "json"), default="text")
    tf = commands.add_parser("collect-tfplan", help="extract supported AWS, Google Cloud and Azure resource settings from a local Terraform plan")
    tf.add_argument("plan", type=Path)
    tls = commands.add_parser("collect-tls", help="import one saved OpenSSL s_client -brief diagnostic (no network)")
    tls.add_argument("capture", type=Path)
    tls.add_argument("--asset", required=True, help="stable ID of the peer/hop in your scope")
    skill = commands.add_parser("install-skill", help="install the bundled advisory skill in a selected skills root")
    skill.add_argument("root", type=Path, help="e.g. .agents/skills or .claude/skills")
    args = parser.parse_args(argv)
    try:
        if args.command == "collect-tfplan":
            print(json.dumps(collect(read_json(args.plan)), indent=2))
            return 0
        if args.command == "collect-tls":
            print(json.dumps(collect_tls(args.capture.read_text(encoding="utf-8"), args.asset), indent=2))
            return 0
        bundle = files("pqc_aware.skill")
        if args.command == "install-skill":
            install(args.root, bundle)
            return 0
        catalog = read_json(bundle.joinpath("references").joinpath("policy.json"))
        report = check(read_json(args.inventory), read_json(args.scope), catalog, args.profile,
                       datetime.now(timezone.utc).date())
        if args.format == "json":
            print(json.dumps(report, indent=2))
        else:
            print(f"{report['verdict'].upper()}  {args.profile} policy {report['policy_version']}  {report['as_of']} UTC")
            for f in report["findings"]:
                print(f"{f['status']:7} {f['asset']}  {f.get('rule', '-')}  {f.get('scheme', '-')} "
                      f"[{f.get('basis', '-')}]  {f['reason']}")
        return {"pass": 0, "waived": 0, "fail": 1, "unknown": 3}[report["verdict"]]
    except (ValueError, OSError) as exc:
        print(f"pqc-aware: {exc}", file=sys.stderr)
        return 2
