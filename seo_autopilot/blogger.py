"""Minimal Blogger API v3 client (OAuth refresh-token flow, no Google SDK needed)."""
import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/blogger/v3"


class AuthError(RuntimeError):
    pass


class BloggerClient:
    def __init__(self, client_id, client_secret, refresh_token, session=None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.http = session or requests.Session()
        self._token = None

    def _access_token(self):
        if self._token:
            return self._token
        r = self.http.post(TOKEN_URL, data={
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.refresh_token,
            "grant_type": "refresh_token",
        }, timeout=30)
        if r.status_code != 200:
            detail = r.text[:300]
            if "invalid_grant" in detail:
                raise AuthError(
                    "Refresh token expired or revoked (invalid_grant). If your OAuth consent screen "
                    "is in 'Testing' mode, tokens die after 7 days: publish the app to 'In production' "
                    "and run scripts/get_refresh_token.py again."
                )
            raise AuthError(f"Token refresh failed ({r.status_code}): {detail}")
        self._token = r.json()["access_token"]
        return self._token

    def _headers(self):
        return {"Authorization": f"Bearer {self._access_token()}"}

    def list_posts(self, blog_id, status="live"):
        """Yield every post (with content) of the given status."""
        page_token = None
        while True:
            params = {"status": status, "maxResults": 50, "fetchBodies": "true",
                      "view": "ADMIN", "fields": "nextPageToken,items(id,title,url,published,updated,labels,content,status)"}
            if page_token:
                params["pageToken"] = page_token
            r = self.http.get(f"{API}/blogs/{blog_id}/posts", headers=self._headers(),
                              params=params, timeout=60)
            r.raise_for_status()
            data = r.json()
            yield from data.get("items", [])
            page_token = data.get("nextPageToken")
            if not page_token:
                return

    def get_post(self, blog_id, post_id):
        r = self.http.get(f"{API}/blogs/{blog_id}/posts/{post_id}", headers=self._headers(),
                          params={"view": "ADMIN"}, timeout=60)
        r.raise_for_status()
        return r.json()

    def insert_post(self, blog_id, title, html, labels, is_draft=False):
        r = self.http.post(f"{API}/blogs/{blog_id}/posts", headers=self._headers(),
                           params={"isDraft": "true" if is_draft else "false"},
                           json={"kind": "blogger#post", "title": title, "content": html, "labels": labels},
                           timeout=60)
        r.raise_for_status()
        return r.json()

    def patch_labels(self, blog_id, post_id, labels):
        """Patch only the labels field. Title and content are never sent."""
        r = self.http.patch(f"{API}/blogs/{blog_id}/posts/{post_id}", headers=self._headers(),
                            json={"labels": labels}, timeout=60)
        r.raise_for_status()
        return r.json()
