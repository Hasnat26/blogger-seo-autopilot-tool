# Blog content repo (keep this repository PRIVATE)

Created from the template in [blogger-seo-autopilot](https://github.com/Hasnat26/blogger-seo-autopilot-tool).
Story drafts live here, so this repo must stay private: anyone who can read it can read unpublished work,
and a public copy of a published story competes with the blog in search results.

| Path | Purpose |
|---|---|
| `config.yaml` | blog ID, label taxonomy, limits |
| `seo/overrides.yaml` | hand-written labels + search descriptions for existing posts |
| `stories/` | one Markdown file per story: `draft` → `approved` → `published` |
| `plans/`, `backups/` | written by the bot |
| `.github/workflows/` | `check` (every push), `SEO autopilot` (plan/apply), `Publish approved stories` |

Secrets (Settings → Secrets and variables → Actions): `BLOGGER_CLIENT_ID`, `BLOGGER_CLIENT_SECRET`,
`BLOGGER_REFRESH_TOKEN`, optional `GEMINI_API_KEY`.
