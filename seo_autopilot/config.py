import os
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Config:
    blog_id: str
    language: str
    model: str
    temperature: float
    taxonomy: list
    min_labels: int
    max_labels: int
    keep_existing: bool
    desc_max_chars: int
    max_posts_per_apply: int
    min_interval: float = 0.0
    stories_dir: str = "stories"
    publish_as_draft: bool = False
    overrides_file: str = ""


def load_config(path: str | Path = "config.yaml") -> Config:
    """Relative paths inside the config (overrides_file, publish.stories_dir) resolve against the
    config file's own folder, so the tool works from any working directory."""
    path = Path(path)
    base = path.resolve().parent
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))

    def rel(value):
        return str(base / value) if value and not Path(value).is_absolute() else (value or "")

    labels = raw["labels"]
    taxonomy = labels["taxonomy"]
    if len(set(taxonomy)) != len(taxonomy):
        raise ValueError("labels.taxonomy contains duplicates")
    return Config(
        blog_id=str(os.environ.get("BLOG_ID") or raw["blog_id"]),
        language=raw.get("language", "English"),
        model=os.environ.get("GEMINI_MODEL") or raw["gemini"]["model"],
        temperature=float(raw["gemini"].get("temperature", 0.2)),
        taxonomy=taxonomy,
        min_labels=int(labels.get("min_per_post", 1)),
        max_labels=int(labels.get("max_per_post", 3)),
        keep_existing=bool(labels.get("keep_existing", True)),
        desc_max_chars=int(raw["search_description"]["max_chars"]),
        max_posts_per_apply=int(raw["safety"]["max_posts_per_apply"]),
        min_interval=float(raw["gemini"].get("min_interval_seconds", 0)),
        stories_dir=rel(str(raw.get("publish", {}).get("stories_dir", "stories"))),
        publish_as_draft=bool(raw.get("publish", {}).get("as_draft", False)),
        overrides_file=rel(str(raw.get("overrides_file", ""))),
    )


def load_env_file(path) -> int:
    """Load KEY=VALUE lines into os.environ (existing variables win). For local mode, where secrets
    live in a file on your own computer instead of GitHub Secrets. Returns how many keys were set."""
    p = Path(path).expanduser()
    if not p.exists():
        raise RuntimeError(f"env file not found: {p}")
    count = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            count += 1
    return count


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing environment variable {name}. "
            "Set it as a GitHub Actions secret (Settings > Secrets and variables > Actions)."
        )
    return value


def load_overrides(path) -> dict:
    """URL -> {labels, search_description} or {skip: reason}. Missing file means no overrides."""
    if not path or not Path(path).exists():
        return {}
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path} must map post URLs to settings")
    return data
