"""WordPress への書き出し。実際には呼ばず、投げる中身だけを確かめる。"""

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hobbywalker.wordpress import Credentials, WordPress, WordPressError  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def make(captured):
    def opener(req, timeout=None):
        captured.append(req)
        return FakeResponse(json.dumps({"id": 123, "status": "publish"}).encode())
    return WordPress(Credentials("https://example.test", "u", "p"), opener=opener)


def test_カテゴリが決まらなければ投稿しない():
    wp = make([])
    with pytest.raises(WordPressError):
        wp.create_post("題", "本文", category_id=None)


def test_投稿の中身():
    captured = []
    wp = make(captured)
    wp.create_post("題", "本文", category_id=7)
    req = captured[0]
    assert req.full_url.endswith("/wp-json/wp/v2/posts")
    body = json.loads(req.data.decode())
    assert body["categories"] == [7]
    assert body["status"] == "publish"


def test_認証情報はヘッダーに入り本文には出ない():
    captured = []
    wp = make(captured)
    wp.create_post("題", "本文", category_id=7)
    req = captured[0]
    assert req.get_header("Authorization", "").startswith("Basic ")
    assert "p" not in json.loads(req.data.decode()).get("content", "")


def test_扱わないに変えたら下書きに下げる():
    captured = []
    wp = make(captured)
    wp.unpublish(55)
    body = json.loads(captured[0].data.decode())
    assert body == {"status": "draft"}
    assert captured[0].full_url.endswith("/posts/55")


def test_環境変数が足りなければ止まる(monkeypatch):
    for k in ("WP_URL", "WP_USERNAME", "WP_APP_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(WordPressError):
        Credentials.from_env()
