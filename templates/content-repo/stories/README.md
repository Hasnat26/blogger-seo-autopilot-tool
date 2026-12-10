# stories/

One Markdown file per story. Copy `_template.md`, name it with a short slug (e.g. `2026-12-ghorer-manush.md`).

| `status` | Meaning | Who sets it |
|---|---|---|
| `draft` | Being written / edited. Never posted. | author |
| `approved` | Final. The next push to `main` publishes it. | **author only** |
| `published` | Live on Blogger; `post_id` and `url` were written back. | bot |
| `blogger_draft` | Created as a Blogger draft (`publish.as_draft: true`). | bot |

Approving from a phone: open the file on github.com → ✏️ edit → change `status: draft` to `status: approved` → Commit.
The *Publish approved stories* workflow then posts it with its labels and opens an issue holding the search
description to paste (Blogger's API cannot set that field).
