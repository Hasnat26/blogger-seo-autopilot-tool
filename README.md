<div align="center">

<img src="assets/social/cover.svg" alt="Blogger SEO Autopilot: plan, review and approve every Blogger change" width="100%">

# Blogger SEO Autopilot

**Review-first SEO and publishing automation for Blogger. People write the stories; the tool handles the routine work.**

[![tests](https://github.com/Hasnat26/blogger-seo-autopilot-tool/actions/workflows/tests.yml/badge.svg)](https://github.com/Hasnat26/blogger-seo-autopilot-tool/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Cost: $0](https://img.shields.io/badge/cost-%240-brightgreen)
[![Live blog example](https://img.shields.io/badge/Live%20example-Bangla%20blog-f47b20?style=for-the-badge&logo=blogger&logoColor=white)](https://hasnatece26.blogspot.com/)

[Why](#why) · [Architecture](#architecture-public-engine-private-content) · [Workflows](#workflows-in-your-private-repo) · [Security](#security) · [License](#license)

</div>

**SEO and publishing automation for [Blogger](https://www.blogger.com) where a person approves every change.**
It runs on GitHub Actions at no cost. People write the stories; the tool does the routine work around them.

**Live example:** [শিরোনামহীন — hasnatece26.blogspot.com](https://hasnatece26.blogspot.com), a Bangla literary blog
that runs on this tool. Read the stories there. They are not kept in this repo.

## Why

Most "AI SEO" scripts for Blogger fail in one of two ways. Some stop running without telling anyone, because the
OAuth token expires after 7 days. Others damage the blog: they invent a new label for every post, rewrite titles,
and post without review.

| Problem | What this tool does |
|---|---|
| AI invents a new label for every post | Labels come only from **your fixed taxonomy**. You can hand-write them per post in `seo/overrides.yaml`, and those posts never go to an AI |
| Bulk edits nobody reviewed | `plan` is a **dry-run report**. `apply` writes only what you approved, and `--limit` lets you start small |
| A weekly job overwrites the plan you are still reviewing | A plan with unapplied items is never replaced |
| Titles and post bodies get rewritten | **Only labels are written** to existing posts |
| Failures go unnoticed | A failed run **opens a GitHub issue** |
| The same story is posted twice | `publish` writes the `post_id` back into the story file |
| Readers see `##` and other Markdown symbols on the page | Stories are converted from Markdown to HTML before posting |

## Architecture: public engine, private content

```mermaid
flowchart TB
    subgraph Public["Public repository"]
        Engine["Python engine · seo_autopilot"]
        Templates["Reusable content templates"]
    end
    subgraph Private["Private repo or local workspace"]
        Content["Config · taxonomy · stories"]
        Review["Human review and approval"]
        Runner["Private Actions or local CLI"]
        Secrets["Private OAuth credentials"]
    end
    Templates -.->|Copy once| Content
    Engine -->|Install pinned version| Runner
    Content --> Runner
    Runner -->|Plan or preview| Review
    Review -->|Approved changes| Runner
    Secrets --> Runner
    Runner -->|Apply labels or publish approved stories| Blogger["Blogger API"]

    classDef publicNode fill:#0e7490,stroke:#67e8f9,color:#ffffff
    classDef privateNode fill:#6b21a8,stroke:#d8b4fe,color:#ffffff
    classDef processNode fill:#166534,stroke:#86efac,color:#ffffff
    classDef reviewNode fill:#92400e,stroke:#fcd34d,color:#ffffff
    class Engine,Templates publicNode
    class Content,Secrets privateNode
    class Runner,Blogger processNode
    class Review reviewNode
```

Nothing in this public repo can write to a blog. It holds no secrets and no workflow that uses credentials.
Story drafts live in **your private repo** for two reasons: unpublished work stays unread, and a public copy
of a story would compete with your own blog in search results.

### Or: local mode (no second repo)

Keep `config.yaml`, `seo/overrides.yaml` and `stories/` in a folder on your own computer, backed up to
Google Drive or OneDrive. Put the secrets in an env file **outside** any synced folder, and run the same CLI:

```bash
seo-autopilot --env-file ~/.blog-secrets.env --config ~/Blog/config.yaml plan
```

The trade-off: scheduled runs happen only while your computer is on (Windows Task Scheduler or cron).
The example blog uses local mode.

## Workflows (in your private repo)

```
1) Existing posts: SEO
   plan (dry-run) ─► plans/latest.md ─► you review ─► apply --limit 3 ─► check the blog ─► apply

2) New stories: written by people, published automatically
   stories/x.md  status: draft ─► you edit ─► status: approved ─► push ─► posted with labels
                                                                  └─► issue: "paste search description"
```

Blogger's API **cannot set a post's Search description**. The tool writes the description and opens an issue
containing it, so adding it to a post takes about 30 seconds of copy and paste.

## Get started (about 25 minutes, once)

1. Create a **private** repo and copy [`templates/content-repo/`](templates/content-repo) into it.
2. Edit `config.yaml` to set your blog ID and your label taxonomy.
3. Get Blogger OAuth credentials by following [docs/SETUP.md](docs/SETUP.md). Set the consent screen to **In production**.
4. Add the secrets, then go to Actions → **SEO autopilot** → `plan`.

## CLI

```bash
pip install "blogger-seo-autopilot @ git+https://github.com/Hasnat26/blogger-seo-autopilot-tool"
seo-autopilot check                      # offline: validate config, overrides, stories
seo-autopilot plan --limit 5             # dry-run
seo-autopilot apply plans/latest.json --limit 3
seo-autopilot publish --dry-run
seo-autopilot auth client_secret.json    # one-time, on your own computer (needs the [auth] extra)
```

## Deliberately not included

- **Automated backlinks.** Search engines penalise generated link-building.
- **AI-written posts.** Google's *scaled content abuse* policy targets mass-produced pages, and readers come back for an author's own voice.

## Security

See [SECURITY.md](SECURITY.md). Report vulnerabilities privately, not in a public issue.

## Contributing

Issues and pull requests are welcome. Run `pip install -e .[dev] && pytest -q` before opening a PR.

## License

The code is MIT licensed, © Md. Abul Hasnat. The stories on the example blog are **not** covered by this license; they remain © the author.
