import json
from pathlib import Path

import pytest

from seo_autopilot.config import load_config
from seo_autopilot.core import apply_plan, build_plan, pending_items, save_plan
from seo_autopilot.llm import GeminiProposer, parse_model_json
from seo_autopilot.publish import dump_story, parse_story, publish_stories, to_html

from .test_core import FakeClient, FakeProposer

ROOT = Path(__file__).resolve().parents[1]
BODY = ("সে রাতে বৃষ্টি থামেনি। " * 80).strip()


@pytest.fixture
def cfg():
    return load_config(ROOT / "examples" / "config.example.yaml")


# --- Gemini response handling -------------------------------------------------

@pytest.mark.parametrize("raw", [
    '{"labels": ["ছোট গল্প"], "search_description": "d"}',
    '```json\n{"labels": ["ছোট গল্প"], "search_description": "d"}\n```',
    'Here you go: {"labels": ["ছোট গল্প"], "search_description": "d"} thanks',
    '[{"labels": ["ছোট গল্প"], "search_description": "d"}]',
])
def test_parse_model_json_tolerates_common_shapes(raw):
    assert parse_model_json(raw)["labels"] == ["ছোট গল্প"]


def test_parse_model_json_rejects_garbage():
    with pytest.raises(ValueError):
        parse_model_json("no json here")


def test_throttle_spaces_requests():
    t = [0.0]
    slept = []
    g = GeminiProposer("k", "m", min_interval=7, clock=lambda: t[0], sleep=lambda s: slept.append(s))
    g._throttle()
    t[0] = 2.0
    g._throttle()
    assert slept == [5.0]


# --- plan files: a scheduled run must not overwrite a plan under review --------

def _plan(cfg, client, labels=("ছোট গল্প",)):
    return build_plan(client, FakeProposer({"labels": list(labels), "search_description": "d"}), cfg)


def test_save_plan_does_not_overwrite_unapplied_latest(cfg, tmp_path):
    client = FakeClient([{"id": "1", "title": "t", "labels": [], "content": ""}])
    first = _plan(cfg, client)
    save_plan(first, tmp_path)
    first_latest = (tmp_path / "latest.json").read_text(encoding="utf-8")
    second = _plan(cfg, client)
    second["generated_at"] += "-2"
    _, replaced = save_plan(second, tmp_path)
    assert replaced is False
    assert (tmp_path / "latest.json").read_text(encoding="utf-8") == first_latest
    assert (tmp_path / f"plan-{second['generated_at']}.json").exists()


def test_apply_limit_and_resume(cfg, tmp_path):
    client = FakeClient([{"id": str(i), "title": f"t{i}", "labels": [], "content": ""} for i in range(3)])
    plan = json.loads(json.dumps(_plan(cfg, client)))
    apply_plan(client, cfg, plan, tmp_path, limit=2)
    assert len(client.patched) == 2 and len(pending_items(plan)) == 1 and "applied_at" not in plan
    apply_plan(client, cfg, plan, tmp_path)
    assert len(client.patched) == 3 and not pending_items(plan) and "applied_at" in plan
    apply_plan(client, cfg, plan, tmp_path)  # re-running a finished plan posts nothing
    assert len(client.patched) == 3


# --- publishing --------------------------------------------------------------

class PubClient:
    def __init__(self):
        self.inserted = []

    def insert_post(self, blog_id, title, html, labels, is_draft=False):
        self.inserted.append((title, labels, is_draft))
        return {"id": f"p{len(self.inserted)}", "url": f"https://x/{len(self.inserted)}"}


def story(status="approved", labels=("ছোট গল্প",), desc="একটা বৃষ্টির রাতের গল্প।", body=BODY, **extra):
    meta = {"title": "বৃষ্টি", "status": status, "labels": list(labels), "search_description": desc, **extra}
    return dump_story(meta, body)


def test_story_roundtrip():
    meta, body = parse_story(story())
    assert meta["title"] == "বৃষ্টি" and body.startswith("সে রাতে")


def test_publish_only_approved_and_is_idempotent(cfg, tmp_path):
    (tmp_path / "a.md").write_text(story(), encoding="utf-8")
    (tmp_path / "b.md").write_text(story(status="draft"), encoding="utf-8")
    (tmp_path / "_template.md").write_text(story(), encoding="utf-8")
    client = PubClient()
    res = publish_stories(client, cfg, tmp_path)
    assert [r["status"] for r in res] == ["published"] and len(client.inserted) == 1
    meta, _ = parse_story((tmp_path / "a.md").read_text(encoding="utf-8"))
    assert meta["status"] == "published" and meta["post_id"] == "p1"
    assert publish_stories(client, cfg, tmp_path) == [] and len(client.inserted) == 1


@pytest.mark.parametrize("kwargs,needle", [
    ({"labels": ("spam",)}, "outside taxonomy"),
    ({"desc": "ক" * 200}, "search_description"),
    ({"body": "খুব ছোট"}, "too short"),
])
def test_publish_rejects_invalid_story(cfg, tmp_path, kwargs, needle):
    (tmp_path / "a.md").write_text(story(**kwargs), encoding="utf-8")
    client = PubClient()
    res = publish_stories(client, cfg, tmp_path)
    assert client.inserted == [] and res[0]["status"] == "error"
    assert any(needle in e for e in res[0]["errors"])


def test_dry_run_posts_nothing(cfg, tmp_path):
    (tmp_path / "a.md").write_text(story(), encoding="utf-8")
    res = publish_stories(None, cfg, tmp_path, dry_run=True)
    assert res[0]["status"] == "would_publish"
    assert parse_story((tmp_path / "a.md").read_text(encoding="utf-8"))[0]["status"] == "approved"


def test_markdown_to_html():
    assert "<h2>১</h2>" in to_html("## ১\n\nলেখা") and "<p>লেখা</p>" in to_html("লেখা")


def test_repo_template_is_valid(cfg):
    meta, _ = parse_story((ROOT / "templates" / "content-repo" / "stories" / "_template.md").read_text(encoding="utf-8"))
    assert meta["status"] == "draft" and all(l in cfg.taxonomy for l in meta["labels"])


def test_publish_needs_no_credentials_when_nothing_is_approved(cfg, tmp_path):
    (tmp_path / "a.md").write_text(story(status="draft"), encoding="utf-8")

    def factory():
        raise AssertionError("client must not be created")

    assert publish_stories(factory, cfg, tmp_path) == []


def test_publish_creates_client_lazily(cfg, tmp_path):
    (tmp_path / "a.md").write_text(story(), encoding="utf-8")
    made = []

    def factory():
        made.append(PubClient())
        return made[-1]

    publish_stories(factory, cfg, tmp_path)
    assert len(made) == 1 and len(made[0].inserted) == 1
