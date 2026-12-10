from pathlib import Path

from seo_autopilot.config import load_config
from seo_autopilot.core import build_plan

from .test_core import FakeClient

ROOT = Path(__file__).resolve().parents[1]


def test_template_content_repo_passes_check(capsys):
    from seo_autopilot.__main__ import main
    assert main(["--config", str(ROOT / "templates" / "content-repo" / "config.yaml"), "check"]) == 0
    assert "check: OK" in capsys.readouterr().out


def test_paths_resolve_relative_to_config(tmp_path):
    (tmp_path / "c").mkdir()
    cfg_text = (ROOT / "examples" / "config.example.yaml").read_text(encoding="utf-8")
    (tmp_path / "c" / "config.yaml").write_text(cfg_text, encoding="utf-8")
    cfg = load_config(tmp_path / "c" / "config.yaml")
    assert cfg.overrides_file == str(tmp_path / "c" / "seo" / "overrides.yaml")
    assert cfg.stories_dir == str(tmp_path / "c" / "stories")


def test_check_flags_bad_override(tmp_path, capsys):
    from seo_autopilot.__main__ import main
    cfg_text = (ROOT / "examples" / "config.example.yaml").read_text(encoding="utf-8")
    (tmp_path / "config.yaml").write_text(cfg_text, encoding="utf-8")
    (tmp_path / "seo").mkdir()
    (tmp_path / "seo" / "overrides.yaml").write_text(
        '"https://x/1": {labels: ["nope"], search_description: "d"}\n', encoding="utf-8")
    assert main(["--config", str(tmp_path / "config.yaml"), "check"]) == 1


def test_overrides_bypass_gemini_and_skip_works():
    cfg = load_config(ROOT / "examples" / "config.example.yaml")
    posts = [{"id": "1", "url": "u1", "title": "a", "labels": [], "content": ""},
             {"id": "2", "url": "u2", "title": "b", "labels": [], "content": ""}]
    ov = {"u1": {"labels": ["ছোট গল্প"], "search_description": "হাতে লেখা বর্ণনা"}, "u2": {"skip": "thin"}}

    def factory():
        raise AssertionError("Gemini must not be needed")

    plan = build_plan(FakeClient(posts), factory, cfg, overrides=ov)
    assert [i["post_id"] for i in plan["items"]] == ["1"]
    assert plan["items"][0]["new_labels"] == ["ছোট গল্প"] and plan["items"][0]["approve"]


def test_env_file_loads_without_overriding(tmp_path, monkeypatch):
    from seo_autopilot.config import load_env_file
    f = tmp_path / "x.env"
    f.write_text('# comment\nBLOGGER_CLIENT_ID="abc"\nGEMINI_API_KEY=keep-me\n', encoding="utf-8")
    monkeypatch.delenv("BLOGGER_CLIENT_ID", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "already")
    assert load_env_file(f) == 1
    import os
    assert os.environ["BLOGGER_CLIENT_ID"] == "abc" and os.environ["GEMINI_API_KEY"] == "already"
