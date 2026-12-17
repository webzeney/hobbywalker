"""記事を出す／下げる。

本物のサイトには触らず、受け答えだけを真似たもので確かめる。
"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker.publish import Publisher  # noqa: E402
from hobbywalker.wordpress import WordPressError  # noqa: E402

今日 = date(2026, 12, 17)

商品 = {"商品名": "テスト商品", "題材": "ドラゴンボール", "形態": "玩具・フィギュア",
        "発売日": "2026-12 第3週", "取得元": "gashapon", "記事id": ""}


class ニセWordPress:
    def __init__(self, 失敗=False):
        self.terms = {}
        self.posts = []
        self.下書き = []
        self.失敗 = 失敗
        self._next = 100

    def ensure_term(self, kind, name):
        key = (kind, name)
        if key not in self.terms:
            self._next += 1
            self.terms[key] = self._next
        return self.terms[key]

    def create_post(self, title, content, category_id=None, status="publish", tag_ids=None):
        if self.失敗:
            raise WordPressError("つながりません")
        self.posts.append({"title": title, "categories": [category_id], "tags": tag_ids})
        self._next += 1
        return {"id": self._next}

    def unpublish(self, post_id):
        self.下書き.append(post_id)
        return {"id": post_id}


def test_形態がカテゴリ_題材がタグになる():
    wp = ニセWordPress()
    p = Publisher(wp, 今日)
    post_id = p.publish(dict(商品))
    assert post_id
    assert wp.terms[("categories", "玩具・フィギュア")] == wp.posts[0]["categories"][0]
    assert wp.terms[("tags", "ドラゴンボール")] in wp.posts[0]["tags"]
    assert p.posted == ["テスト商品"]


def test_すでに記事があるものは出さない():
    wp = ニセWordPress()
    p = Publisher(wp, 今日)
    assert p.publish(dict(商品, 記事id="55")) is None
    assert wp.posts == []


def test_形態が決まっていないものは出さない():
    wp = ニセWordPress()
    p = Publisher(wp, 今日)
    assert p.publish(dict(商品, 形態="")) is None
    assert wp.posts == []


def test_出せなくても止まらない():
    wp = ニセWordPress(失敗=True)
    p = Publisher(wp, 今日)
    assert p.publish(dict(商品)) is None
    assert len(p.errors) == 1, "記録に残して次へ進む"


def test_下書きに下げられる():
    wp = ニセWordPress()
    p = Publisher(wp, 今日)
    assert p.unpublish(dict(商品, 記事id="123")) is True
    assert wp.下書き == [123]
    assert p.unpublish(dict(商品)) is False, "記事がなければ何もしない"
