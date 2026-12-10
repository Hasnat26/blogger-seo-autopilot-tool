"""One-time helper: run on YOUR OWN computer to obtain a Blogger refresh token.

    pip install "blogger-seo-autopilot[auth] @ git+https://github.com/Hasnat26/blogger-seo-autopilot-tool"
    seo-autopilot auth path/to/client_secret.json

A browser opens; sign in with the Google account that owns the blog. The three values are printed
once so you can pipe them into `gh secret set`. Never commit client_secret.json or the token.
"""
SCOPES = ["https://www.googleapis.com/auth/blogger"]


def run(client_secret_path):
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:  # optional dependency
        raise SystemExit("Install the auth extra first: pip install google-auth-oauthlib") from exc
    flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    print("\nBLOGGER_CLIENT_ID     =", creds.client_id)
    print("BLOGGER_CLIENT_SECRET =", creds.client_secret)
    print("BLOGGER_REFRESH_TOKEN =", creds.refresh_token)
    print("\nAdd these three as GitHub Actions secrets in your PRIVATE content repo. Do not share them.")
    return 0
