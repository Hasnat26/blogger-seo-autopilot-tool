"""Gemini call that proposes labels (from a fixed list) and a search description."""
import json
import re
import time

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """You are an SEO editor for a {language} literary blog. Read the post and return JSON only.

Rules:
- "labels": choose {min_l}-{max_l} labels ONLY from this exact list (copy spelling exactly): {taxonomy}
- "search_description": one sentence in {language}, at most {max_chars} characters, that makes a reader
  want to open the post. Describe what the piece is about; no clickbait, no hashtags, no quotes, no emojis,
  do not invent facts that are not in the post.
- "reason": one short English sentence explaining the label choice.

Title: {title}

Post text (truncated):
{text}
"""


def parse_model_json(text: str) -> dict:
    """Tolerate code fences, leading prose, or a one-element list around the object."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise ValueError(f"model did not return JSON: {text[:120]!r}")
        data = json.loads(m.group(0))
    if isinstance(data, list) and data and isinstance(data[0], dict):
        data = data[0]
    if not isinstance(data, dict):
        raise ValueError(f"model returned {type(data).__name__}, expected object")
    return data


def strip_html(html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", html or "")
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class GeminiProposer:
    def __init__(self, api_key, model, temperature=0.2, session=None, sleep=time.sleep,
                 min_interval=0.0, clock=time.monotonic):
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.http = session or requests.Session()
        self.sleep = sleep
        self.min_interval = min_interval  # free-tier friendly spacing between requests
        self.clock = clock
        self._last = None

    def _throttle(self):
        if self._last is not None and self.min_interval > 0:
            wait = self.min_interval - (self.clock() - self._last)
            if wait > 0:
                self.sleep(wait)
        self._last = self.clock()

    def propose(self, cfg, title, html):
        prompt = PROMPT.format(
            language=cfg.language, min_l=cfg.min_labels, max_l=cfg.max_labels,
            taxonomy=json.dumps(cfg.taxonomy, ensure_ascii=False),
            max_chars=cfg.desc_max_chars, title=title, text=strip_html(html)[:6000],
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": self.temperature,
                                 "responseMimeType": "application/json"},
        }
        last_err = None
        for attempt in range(4):  # free tier rate limits: back off on 429/5xx
            self._throttle()
            r = self.http.post(GEMINI_URL.format(model=self.model),
                               headers={"x-goog-api-key": self.api_key}, json=body, timeout=90)
            if r.status_code in (429, 500, 502, 503):
                last_err = f"{r.status_code}: {r.text[:200]}"
                self.sleep(10 * (attempt + 1))
                continue
            if r.status_code == 404:
                raise RuntimeError(f"Gemini model '{self.model}' not found. Set GEMINI_MODEL to a current model.")
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return parse_model_json(text)
        raise RuntimeError(f"Gemini failed after retries: {last_err}")
