"""CLI: python -m mind_collector.vibe_search "<topic>"

Flags:
    --apply        Write stub notes to mind-vault and POST sources to mind-loop
    --vault PATH   Vault dir (else uses mind_vault default)
    --loop URL     Mind-loop base URL (else uses $MIND_LOOP_URL)
    --out FILE     Write the plan's markdown to FILE (else stdout)
    --json         Emit JSON instead of markdown
"""

import argparse
import dataclasses
import json
import logging
import sys

from mind_collector.vibe_search import apply_plan, discover


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vibe-search")
    parser.add_argument("topic", help="Topic name, e.g. 'quantitative trading'")
    parser.add_argument("--apply", action="store_true", help="Write notes and submit URLs")
    parser.add_argument("--vault", default=None, help="Vault directory (mind-vault)")
    parser.add_argument("--loop", default=None, help="Mind-loop base URL")
    parser.add_argument("--out", default=None, help="Write plan to file instead of stdout")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of markdown")
    parser.add_argument("--max-top", type=int, default=12)
    parser.add_argument("--max-sub", type=int, default=3)
    parser.add_argument("--per-leaf", type=int, default=3)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    plan = discover(
        args.topic,
        max_top_topics=args.max_top,
        max_subtopics=args.max_sub,
        sources_per_leaf=args.per_leaf,
    )

    if args.json:
        rendered = json.dumps(dataclasses.asdict(plan), indent=2)
    else:
        rendered = plan.to_markdown()

    if args.out:
        with open(args.out, "w") as f:
            f.write(rendered)
        print(f"Wrote plan to {args.out} ({plan.url_count()} URLs)", file=sys.stderr)
    else:
        print(rendered)

    if args.apply:
        vault = None
        if args.vault is not None:
            from mind_vault import Vault  # noqa: PLC0415
            vault = Vault(args.vault)
        elif _has_mind_vault():
            from mind_vault import Vault  # noqa: PLC0415
            vault = Vault()
        report = apply_plan(plan, vault=vault, mind_loop_url=args.loop)
        print(
            f"Applied: {report.notes_written} notes, "
            f"{report.urls_submitted} URLs submitted, {report.urls_failed} failed",
            file=sys.stderr,
        )
        if report.vault_errors:
            print(f"Vault errors: {report.vault_errors[:5]}", file=sys.stderr)
        if report.loop_errors:
            print(f"Loop errors: {report.loop_errors[:5]}", file=sys.stderr)
    return 0


def _has_mind_vault() -> bool:
    try:
        import mind_vault  # noqa: F401, PLC0415
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
