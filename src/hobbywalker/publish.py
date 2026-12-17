"""集めたものを記事にして、サイトに出す。

カテゴリは形態、タグは題材。どちらも無ければ作る。
名簿で「扱わない」に変わった題材の記事は、消さずに下書きへ下げる。
"""

from __future__ import annotations

from datetime import date

from . import article
from .wordpress import WordPress, WordPressError


class Publisher:
    """記事を出す／下げる。失敗しても巡回そのものは止めない。"""

    def __init__(self, wp: WordPress, today: date | None = None,
                 navi: "article.Navigator | None" = None):
        self.wp = wp
        self.today = today or date.today()
        # 記事の文章は、あとで用意するナビゲーターの語り口に差し替える。
        # 口調は config/navigator.yaml にあり、ここは触らない。
        self.navi = navi or article.Navigator.load()
        self.posted: list[str] = []
        self.unpublished: list[str] = []
        self.errors: list[str] = []

    def publish(self, row: dict, detail: dict | None = None) -> int | None:
        """まだ記事になっていない商品を出す。記事idを返す。

        detail は商品ページから取った事実。無くても記事にはなる。
        """
        if row.get("記事id"):
            return None
        form = (row.get("形態") or "").strip()
        if not form:
            return None
        try:
            category = self.wp.ensure_term("categories", form)
            tags = []
            subject = (row.get("題材") or "").strip()
            if subject:
                tags.append(self.wp.ensure_term("tags", subject))
            見出し, 本文 = article.build(self.navi, row, detail, self.today)
            made = self.wp.create_post(
                title=見出し,
                content=本文,
                category_id=category,
                tag_ids=tags,
            )
        except WordPressError as e:  # noqa: BLE001
            self.errors.append(f"{row.get('商品名')}: {e}")
            return None
        self.posted.append(row.get("商品名") or "")
        return int(made["id"])

    def unpublish(self, row: dict) -> bool:
        """公開済みの記事を下書きに下げる。"""
        post_id = (row.get("記事id") or "").strip()
        if not post_id:
            return False
        try:
            self.wp.unpublish(int(post_id))
        except (WordPressError, ValueError) as e:  # noqa: BLE001
            self.errors.append(f"{row.get('商品名')}: {e}")
            return False
        self.unpublished.append(row.get("商品名") or "")
        return True

    def summary(self) -> str:
        parts = [f"記事にした {len(self.posted)}件"]
        if self.unpublished:
            parts.append(f"下書きに下げた {len(self.unpublished)}件")
        if self.errors:
            parts.append(f"出せなかった {len(self.errors)}件")
        return " / ".join(parts)
