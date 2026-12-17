"""WordPress へ記事を出す。

REST API を使う。認証は GitHub Secrets から環境変数で受け取る。
値をコードに書かない。

名簿で後から「扱わない」に変えた題材の記事は、下書きに下げる。
出したら取り返せない状態にしないため。
"""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

TIMEOUT = 30


class WordPressError(RuntimeError):
    pass


@dataclass
class Credentials:
    site: str
    user: str
    app_password: str

    @classmethod
    def from_env(cls) -> "Credentials":
        site = os.environ.get("WP_URL", "").rstrip("/")
        user = os.environ.get("WP_USERNAME", "")
        pw = os.environ.get("WP_APP_PASSWORD", "")
        missing = [n for n, v in (("WP_URL", site), ("WP_USERNAME", user), ("WP_APP_PASSWORD", pw)) if not v]
        if missing:
            raise WordPressError("環境変数が足りません: " + ", ".join(missing))
        return cls(site, user, pw)

    @property
    def header(self) -> str:
        raw = f"{self.user}:{self.app_password}".encode("utf-8")
        return "Basic " + base64.b64encode(raw).decode("ascii")


class WordPress:
    """投稿・更新・下書きへの差し戻しだけを行う小さな入口。"""

    def __init__(self, creds: Credentials | None = None, opener=None):
        self.creds = creds or Credentials.from_env()
        self._opener = opener or urllib.request.urlopen
        # 一度調べたカテゴリ・タグは覚えておき、同じものを何度も探さない。
        self._terms: dict[tuple[str, str], int] = {}

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f"{self.creds.site}/wp-json/wp/v2/{path.lstrip('/')}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", self.creds.header)
        req.add_header("Content-Type", "application/json")
        try:
            with self._opener(req, timeout=TIMEOUT) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise WordPressError(f"{method} {path} が {e.code} で失敗しました") from e
        except urllib.error.URLError as e:
            raise WordPressError(f"{method} {path} に届きませんでした: {e.reason}") from e

    def ensure_term(self, kind: str, name: str) -> int:
        """カテゴリかタグを名前で探し、無ければ作る。その id を返す。

        kind は "categories" か "tags"。同じ名前のものを二重に作らないため、
        まず探してから作る。
        """
        if kind not in ("categories", "tags"):
            raise WordPressError(f"知らない種類です: {kind}")
        name = (name or "").strip()
        if not name:
            raise WordPressError("名前が空です")
        key = (kind, name)
        if key in self._terms:
            return self._terms[key]
        q = urllib.parse.quote(name)
        found = self._call("GET", f"{kind}?per_page=100&search={q}")
        for term in found if isinstance(found, list) else []:
            if (term.get("name") or "").strip() == name:
                self._terms[key] = int(term["id"])
                return self._terms[key]
        made = self._call("POST", kind, {"name": name})
        self._terms[key] = int(made["id"])
        return self._terms[key]

    def create_post(self, title: str, content: str, category_id: int | None = None,
                    status: str = "publish", tag_ids: list[int] | None = None) -> dict:
        """記事を出す。カテゴリが決まらないときは出さない。"""
        if category_id is None:
            raise WordPressError("カテゴリが決まらないので投稿しません")
        payload = {"title": title, "content": content, "status": status,
                   "categories": [int(category_id)]}
        if tag_ids:
            payload["tags"] = [int(t) for t in tag_ids]
        return self._call("POST", "posts", payload)

    def update_post(self, post_id: int, **fields) -> dict:
        return self._call("POST", f"posts/{post_id}", fields)

    def unpublish(self, post_id: int) -> dict:
        """公開済みの記事を下書きに下げる。

        名簿で「扱わない」に変えたときに使う。消さずに戻せるようにする。
        """
        return self.update_post(post_id, status="draft")
