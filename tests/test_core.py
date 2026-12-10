import json
from pathlib import Path

import pytest

from seo_autopilot.config import load_config
from seo_autopilot.core import apply_plan, build_plan, clamp_description, render_report, validate
from seo_autopilot.llm import strip_html

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg():
    return load_config(ROOT / "examples" / "config.example.yaml")


class FakeClient:
    def __init__(self, posts):
        self.posts = {p["id"]: dict(p) for p in posts}
        self.patched = []

    def list_posts(self, blog_id, status="live"):
        yield from (dict(p) for p in self.posts.values())

    def get_post(self, blog_id, post_id):
        return dict(self.posts[post_id])

    def patch_labels(self, blog_id, post_id, labels):
        self.patched.append((post_id, labels))
        self.posts[post_id]["labels"] = labels
        return dict(self.posts[post_id])


class FakeProposer:
    def __init__(self, answer):
        self.answer = answer

    def propose(self, cfg, title, html):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_validate_drops_labels_outside_taxonomy(cfg):
    labels, desc, warnings = validate({"labels": ["ছোট গল্প", "Random", "ছোট গল্প"], "search_description": "x"}, [], cfg)
    assert labels == ["ছোট গল্প"]
    assert any("Random" in w for w in warnings)


def test_validate_caps_label_count(cfg):
    labels, _, _ = validate({"labels": cfg.taxonomy, "search_description": "x"}, [], cfg)
    assert len(labels) == cfg.max_labels


def test_clamp_description_keeps_limit():
    s = "শব্দ " * 100
    out = clamp_description(s, 150)
    assert len(out) <= 150 and out.endswith("…")


def test_strip_html():
    assert strip_html("<p>হ্যালো&nbsp;<b>বিশ্ব</b></p><script>x()</script>") == "হ্যালো বিশ্ব"


def test_plan_skips_already_labelled_and_survives_model_errors(cfg):
    posts = [
        {"id": "1", "title": "A", "labels": [], "content": "<p>a</p>"},
        {"id": "2", "title": "B", "labels": ["ছোট গল্প"], "content": "<p>b</p>"},
    ]
    plan = build_plan(FakeClient(posts), FakeProposer(RuntimeError("boom")), cfg)
    assert [i["post_id"] for i in plan["items"]] == ["1"]
    assert plan["items"][0]["approve"] is False
    assert "model error" in plan["items"][0]["warnings"][0]
    assert "| ⛔ |" in render_report(plan)


def test_plan_then_apply_only_touches_labels_and_backs_up(cfg, tmp_path):
    posts = [{"id": "1", "title": "মাটির টান", "labels": ["পুরনো"], "content": "<p>গ্রাম</p>"}]
    client = FakeClient(posts)
    plan = build_plan(client, FakeProposer({"labels": ["ছোট গল্প", "স্মৃতিকথা"], "search_description": "গ্রামে ফেরার গল্প"}), cfg)
    plan = json.loads(json.dumps(plan))  # round-trip like a file
    log = apply_plan(client, cfg, plan, tmp_path)
    assert client.patched == [("1", ["পুরনো", "ছোট গল্প", "স্মৃতিকথা"])]  # existing human label kept
    assert log["results"][0]["status"] == "applied"
    backup = json.loads(next(tmp_path.glob("backup-*.json")).read_text(encoding="utf-8"))
    assert backup[0]["labels"] == ["পুরনো"]


def test_apply_skips_when_post_changed_since_plan(cfg, tmp_path):
    client = FakeClient([{"id": "1", "title": "t", "labels": [], "content": ""}])
    plan = build_plan(client, FakeProposer({"labels": ["ছোট গল্প"], "search_description": "d"}), cfg)
    client.posts["1"]["labels"] = ["manual"]
    log = apply_plan(client, cfg, plan, tmp_path)
    assert client.patched == []
    assert log["results"][0]["status"] == "skipped"


def test_apply_refuses_edited_non_taxonomy_label(cfg, tmp_path):
    client = FakeClient([{"id": "1", "title": "t", "labels": [], "content": ""}])
    plan = build_plan(client, FakeProposer({"labels": ["ছোট গল্প"], "search_description": "d"}), cfg)
    plan["items"][0]["new_labels"] = ["spam"]
    log = apply_plan(client, cfg, plan, tmp_path)
    assert client.patched == [] and log["results"][0]["status"] == "skipped"


def test_apply_rejects_wrong_blog(cfg, tmp_path):
    with pytest.raises(ValueError):
        apply_plan(FakeClient([]), cfg, {"blog_id": "999", "items": []}, tmp_path)
