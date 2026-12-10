"""Plan (dry-run) and apply logic. Pure functions where possible, so they are testable."""
import json
from datetime import datetime, timezone
from pathlib import Path


def utc_stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def clamp_description(text, max_chars):
    text = " ".join((text or "").split())
    if len(text) <= max_chars:
        return text
    cut = text[: max_chars - 1]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:-—।") + "…"


def validate(proposal, existing_labels, cfg):
    """Return (new_labels, description, warnings). new_labels only contains taxonomy labels."""
    warnings = []
    raw = proposal.get("labels") or []
    if isinstance(raw, str):
        raw = [raw]
    chosen = []
    for label in raw:
        label = str(label).strip()
        if label not in cfg.taxonomy:
            warnings.append(f"dropped label outside taxonomy: {label!r}")
            continue
        if label not in chosen and label not in existing_labels:
            chosen.append(label)
    chosen = chosen[: cfg.max_labels]
    has_taxonomy = any(l in cfg.taxonomy for l in existing_labels)
    if not chosen and not has_taxonomy:
        warnings.append("no valid taxonomy label proposed; post will be skipped")
    desc = clamp_description(proposal.get("search_description", ""), cfg.desc_max_chars)
    if not desc:
        warnings.append("empty search description")
    return chosen, desc, warnings


def needs_work(post, cfg, include_all=False):
    if include_all:
        return True
    return not any(l in cfg.taxonomy for l in post.get("labels", []) or [])


def build_plan(client, proposer, cfg, include_all=False, limit=None, overrides=None):
    """`proposer` may be a zero-argument factory; it is only created for posts without an override,
    so a blog fully covered by hand-written SEO needs no Gemini key."""
    overrides = overrides or {}
    items = []
    for post in client.list_posts(cfg.blog_id):
        if not needs_work(post, cfg, include_all):
            continue
        if limit and len(items) >= limit:
            break
        current = post.get("labels", []) or []
        ov = overrides.get(post.get("url", ""))
        if ov and ov.get("skip"):
            continue
        try:
            if ov:
                proposal, reason = ov, "hand-written (seo/overrides.yaml)"
            else:
                if callable(proposer) and not hasattr(proposer, "propose"):
                    proposer = proposer()
                proposal = proposer.propose(cfg, post["title"], post.get("content", ""))
                reason = proposal.get("reason", "")
            new_labels, desc, warnings = validate(proposal, current, cfg)
        except Exception as exc:  # one bad post must not kill the run
            new_labels, desc, warnings, reason = [], "", [f"model error: {exc}"], ""
        items.append({
            "post_id": post["id"],
            "title": post["title"],
            "url": post.get("url", ""),
            "updated": post.get("updated", ""),
            "current_labels": current,
            "new_labels": new_labels,
            "search_description": desc,
            "reason": reason,
            "warnings": warnings,
            "approve": bool(new_labels),
        })
    return {
        "generated_at": utc_stamp(),
        "blog_id": cfg.blog_id,
        "model": cfg.model,
        "note": "Review, edit new_labels / set approve=false where needed, then run apply with this file.",
        "items": items,
    }


def render_report(plan):
    lines = [
        f"# SEO plan — {plan['generated_at']}",
        "",
        f"Blog `{plan['blog_id']}` · model `{plan['model']}` · {len(plan['items'])} posts",
        "",
        "Labels are applied automatically by `apply`. Blogger's API cannot write the *Search description*,",
        "so paste those by hand (Post editor → Post settings → Search description) or use the theme fallback in docs/.",
        "",
        "| ✔ | Post | Current labels | New labels | Search description | Warnings |",
        "|---|---|---|---|---|---|",
    ]
    for it in plan["items"]:
        esc = lambda s: str(s).replace("|", "\\|")
        lines.append(
            f"| {'✅' if it['approve'] else '⛔'} | [{esc(it['title'])}]({it['url']}) | "
            f"{esc(', '.join(it['current_labels']) or '—')} | {esc(', '.join(it['new_labels']) or '—')} | "
            f"{esc(it['search_description'])} | {esc('; '.join(it['warnings']))} |"
        )
    return "\n".join(lines) + "\n"


def pending_items(plan):
    return [i for i in plan["items"] if i.get("approve") and i.get("new_labels") and not i.get("done")]


def save_plan(plan, out_dir):
    """Write plan-<stamp>.json/.md. Replace latest.* only if there is no unfinished latest plan,
    so a scheduled run can never overwrite a plan you are still reviewing."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = plan["generated_at"]
    body = json.dumps(plan, ensure_ascii=False, indent=2)
    report = render_report(plan)
    (out / f"plan-{stamp}.json").write_text(body, encoding="utf-8")
    (out / f"plan-{stamp}.md").write_text(report, encoding="utf-8")
    latest = out / "latest.json"
    replace = True
    if latest.exists():
        current = json.loads(latest.read_text(encoding="utf-8"))
        replace = not pending_items(current)
    if replace:
        latest.write_text(body, encoding="utf-8")
        (out / "latest.md").write_text(report, encoding="utf-8")
    return out / f"plan-{stamp}.json", replace


def apply_plan(client, cfg, plan, backup_dir, keep_existing=True, limit=None):
    """Apply approved label changes. Marks finished items done=True in `plan` (caller saves it).
    Returns a log dict. Writes a backup before any change."""
    if str(plan["blog_id"]) != str(cfg.blog_id):
        raise ValueError("Plan blog_id does not match config blog_id")
    approved = pending_items(plan)
    if limit:
        approved = approved[:limit]
    if len(approved) > cfg.max_posts_per_apply:
        raise ValueError(f"{len(approved)} posts exceeds safety.max_posts_per_apply={cfg.max_posts_per_apply}")

    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = utc_stamp()
    backup, log = [], {"applied_at": stamp, "results": []}

    for it in approved:
        bad = [l for l in it["new_labels"] if l not in cfg.taxonomy]
        if bad:
            it["done"] = True
            log["results"].append({"post_id": it["post_id"], "status": "skipped", "why": f"non-taxonomy labels {bad}"})
            continue
        live = client.get_post(cfg.blog_id, it["post_id"])
        live_labels = live.get("labels", []) or []
        if sorted(live_labels) != sorted(it["current_labels"]):
            it["done"] = True
            log["results"].append({"post_id": it["post_id"], "status": "skipped",
                                   "why": "labels changed since plan; re-run plan"})
            continue
        backup.append({"post_id": it["post_id"], "title": live.get("title"), "labels": live_labels,
                       "updated": live.get("updated")})
        (backup_dir / f"backup-{stamp}.json").write_text(
            json.dumps(backup, ensure_ascii=False, indent=2), encoding="utf-8")
        merged = (live_labels if keep_existing else []) + [l for l in it["new_labels"] if l not in live_labels]
        result = client.patch_labels(cfg.blog_id, it["post_id"], merged)
        ok = sorted(result.get("labels", []) or []) == sorted(merged)
        it["done"] = ok
        log["results"].append({"post_id": it["post_id"], "title": it["title"],
                               "status": "applied" if ok else "mismatch", "labels": merged})
    if not pending_items(plan):
        plan["applied_at"] = stamp
    return log
