# Security

## Design

- This public repository holds **no credentials** and **no workflow that can write to a blog**. Its only CI job runs the test suite with a read-only token.
- Blog writes happen only in the user's **private** content repo. They use GitHub Actions secrets, which are never passed to workflows triggered from forks.
- The Blogger OAuth scope is `https://www.googleapis.com/auth/blogger`. Keep the token in your private repo's secrets. If you suspect a leak, revoke it at <https://myaccount.google.com/permissions>.
- `client_secret*.json`, token files and `.env` are git-ignored in both repos.

## Recommended settings for your private content repo

- Turn on Settings → Code security → **Secret scanning** and **Push protection**.
- Leave Actions → General → *Fork pull request workflows* at its default, which is off for private repos.
- Grant the Claude/GitHub apps access to **selected repositories only**.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting (Security → Report a vulnerability) on this repository.
Do not open a public issue.
