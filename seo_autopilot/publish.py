"""Publish human-approved stories from stories/*.md to Blogger.

A story file looks like:

    ---
    title: "ঘরের মানুষ"
    status: draft            # draft -> approved (by the author) -> published (set by the bot)
    labels: ["গল্প"]
    search_description: "≤150 characters"
    ---
    Story body in Markdown...

Only files with status: approved and no post_id are published. After publishing, the bot writes
status: published, post_id, url and published_at back into the file, so a re-run never double-posts.
"""
from datetime import datetime, timezone
from pathlib import Path

import markdown
import yaml

REQUIRED = ("title", "status", "labels", "search_description")


class StoryError(ValueError):
    pass


def parse_story(text):
    if not text.startswith("---"):
        raise StoryError("missing front matter (file must start with ---)")
    try:
        _, fm, body = text.split("---", 2)
    except ValueError:
        raise StoryError("front matter is not closed with ---")
    meta = yaml.safe_load(fm) or {}
    if not isinstance(meta, dict):
        raise StoryError("front matter must be key: value pairs")
    return meta, body.lstrip("\n")


def dump_story(meta, body):
    fm = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False).strip()
    return f"---\n{fm}\n---\n\n{body}"


def validate_story(meta, body, cfg):
    errors = [f"missing field: {k}" for k in REQUIRED if k not in meta]
    labels = meta.get("labels") or []
    if not isinstance(labels, list) or not (cfg.min_labels <= len(labels) <= cfg.max_labels):
        errors.append(f"labels must be a list of {cfg.min_labels}-{cfg.max_labels} items")
    else:
        bad = [l for l in labels if l not in cfg.taxonomy]
        if bad:
            errors.append(f"labels outside taxonomy: {bad}")
    desc = str(meta.get("search_description") or "")
    if not desc or len(desc) > cfg.desc_max_chars:
        errors.append(f"search_description must be 1-{cfg.desc_max_chars} characters (has {len(desc)})")
    if len(body.split()) < 150:
        errors.append("story body looks too short (<150 words); refusing to publish")
    return errors


def to_html(body):
    return markdown.markdown(body, extensions=["extra", "sane_lists"])


def publish_stories(client, cfg, stories_dir, dry_run=False):
    """Returns list of result dicts. Never raises for one bad file; reports it instead.
    `client` may be a zero-argument callable; it is only called when something will really be posted,
    so runs with nothing approved never need credentials."""
    results = []
    for path in sorted(Path(stories_dir).glob("*.md")):
        if path.name.lower() in ("readme.md", "_template.md"):
            continue
        try:
            meta, body = parse_story(path.read_text(encoding="utf-8"))
        except StoryError as exc:
            results.append({"file": str(path), "status": "error", "errors": [str(exc)]})
            continue
        if meta.get("status") != "approved" or meta.get("post_id"):
            continue
        errors = validate_story(meta, body, cfg)
        if errors:
            results.append({"file": str(path), "status": "error", "errors": errors})
            continue
        if dry_run:
            results.append({"file": str(path), "status": "would_publish", "title": meta["title"]})
            continue
        if callable(client) and not hasattr(client, "insert_post"):
            client = client()
        post = client.insert_post(cfg.blog_id, meta["title"], to_html(body), meta["labels"],
                                  is_draft=cfg.publish_as_draft)
        meta.update({
            "status": "published" if not cfg.publish_as_draft else "blogger_draft",
            "post_id": post["id"],
            "url": post.get("url", ""),
            "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        })
        path.write_text(dump_story(meta, body), encoding="utf-8")
        results.append({"file": str(path), "status": meta["status"], "title": meta["title"],
                        "url": meta["url"], "search_description": meta["search_description"]})
    return results
