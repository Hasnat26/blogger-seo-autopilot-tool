"""CLI: seo-autopilot plan | apply | publish | check | auth"""
import argparse
import json
import os
import sys
from pathlib import Path

from .blogger import BloggerClient
from .config import load_config, load_env_file, load_overrides, require_env
from .core import apply_plan, build_plan, render_report, save_plan, validate
from .llm import GeminiProposer
from .publish import publish_stories


def make_client():
    return BloggerClient(require_env("BLOGGER_CLIENT_ID"), require_env("BLOGGER_CLIENT_SECRET"),
                         require_env("BLOGGER_REFRESH_TOKEN"))


def cmd_plan(cfg, args):
    def proposer():
        return GeminiProposer(require_env("GEMINI_API_KEY"), cfg.model, cfg.temperature,
                              min_interval=cfg.min_interval)

    plan = build_plan(make_client(), proposer, cfg, include_all=args.all, limit=args.limit,
                      overrides=load_overrides(cfg.overrides_file))
    path, replaced = save_plan(plan, args.out)
    print(f"Planned {len(plan['items'])} posts -> {path}. Nothing on the blog was changed.")
    if not replaced:
        print("NOTE: plans/latest.json still has unapplied approved items, so it was NOT replaced. "
              "Apply or discard it first; the new plan is saved separately.")
    return 0


def cmd_apply(cfg, args):
    plan_path = Path(args.plan_file)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    log = apply_plan(make_client(), cfg, plan, args.backups, keep_existing=cfg.keep_existing, limit=args.limit)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    plan_path.with_suffix(".md").write_text(render_report(plan), encoding="utf-8")
    Path(args.backups, f"apply-log-{log['applied_at']}.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = [r for r in log["results"] if r["status"] != "applied"]
    print(f"Applied {len(log['results']) - len(bad)} / {len(log['results'])}.")
    for r in bad:
        print("  !", r)
    return 1 if any(r["status"] == "mismatch" for r in bad) else 0


def cmd_publish(cfg, args):
    results = publish_stories(make_client, cfg, cfg.stories_dir, dry_run=args.dry_run)
    Path(args.results).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(f"{r['status']:>14}  {r['file']}  {r.get('url', '')}  {'; '.join(r.get('errors', []))}")
    if not results:
        print("No approved, unpublished stories.")
    return 1 if any(r["status"] == "error" for r in results) else 0


def cmd_check(cfg, args):
    """Offline validation for CI in the content repo: config, overrides, stories. No credentials."""
    from .publish import parse_story, validate_story
    errors = []
    for url, item in load_overrides(cfg.overrides_file).items():
        if item.get("skip"):
            continue
        _, _, warns = validate(item, [], cfg)
        if any("outside taxonomy" in w or "empty" in w for w in warns) or len(item.get("labels", [])) > cfg.max_labels:
            errors.append(f"overrides {url}: {warns or 'too many labels'}")
        if len(item.get("search_description", "")) > cfg.desc_max_chars:
            errors.append(f"overrides {url}: search_description over {cfg.desc_max_chars} chars")
    for path in sorted(Path(cfg.stories_dir).glob("*.md")) if Path(cfg.stories_dir).exists() else []:
        if path.name.lower() == "readme.md":
            continue
        meta, body = parse_story(path.read_text(encoding="utf-8"))
        if meta.get("status") in ("approved",) or path.name == "_template.md":
            errs = [e for e in validate_story(meta, body, cfg) if not (path.name == "_template.md" and "too short" in e)]
            errors += [f"{path.name}: {e}" for e in errs]
    for e in errors:
        print("ERROR", e)
    print("check: OK" if not errors else f"check: {len(errors)} problem(s)")
    return 1 if errors else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="seo-autopilot")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--env-file", default=os.environ.get("SEO_AUTOPILOT_ENV"),
                   help="local mode: file with BLOGGER_* / GEMINI_API_KEY lines (keep it OUTSIDE synced folders)")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan", help="dry-run: propose labels + search descriptions; changes nothing on the blog")
    pl.add_argument("--all", action="store_true", help="include posts that already have taxonomy labels")
    pl.add_argument("--limit", type=int, default=None)
    pl.add_argument("--out", default="plans")
    ap = sub.add_parser("apply", help="apply an approved plan file (labels only)")
    ap.add_argument("plan_file")
    ap.add_argument("--limit", type=int, default=None, help="apply at most N posts (use 2-3 on the first run)")
    ap.add_argument("--backups", default="backups")
    pb = sub.add_parser("publish", help="publish stories/*.md that have status: approved")
    pb.add_argument("--dry-run", action="store_true")
    pb.add_argument("--results", default="publish-results.json")
    sub.add_parser("check", help="validate config, overrides and stories offline (for CI)")
    au = sub.add_parser("auth", help="one-time: get a Blogger refresh token on your own computer")
    au.add_argument("client_secret")
    args = p.parse_args(argv)

    if args.env_file:
        load_env_file(args.env_file)
    if args.cmd == "auth":
        from .auth import run
        return run(args.client_secret)
    cfg = load_config(args.config)
    return {"plan": cmd_plan, "apply": cmd_apply, "publish": cmd_publish,
            "check": cmd_check}[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
