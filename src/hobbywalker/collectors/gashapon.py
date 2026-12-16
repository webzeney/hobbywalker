"""ガシャポン公式サイトの商品一覧を読む。

ページ送りは offset で辿れる。
  https://gashapon.jp/products/result.php?offset=<ページ番号>

robots.txt は置かれていない（2026-12-16 確認）。
同じサイトへの読み込みは間隔を空ける。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

SOURCE = "gashapon"
BASE = "https://gashapon.jp/products/result.php?offset={page}"

_PRICE = re.compile(r"([\d,]+)\s*円")


@dataclass
class RawProduct:
    """集めたままの商品。題材も形態もまだ判定していない。"""

    name: str
    url: str | None = None
    image_url: str | None = None
    price: int | None = None
    series: str | None = None
    source: str = SOURCE
    notes: list[str] = field(default_factory=list)

    # ガシャポンの一覧には発売日が出ない。商品ページ側にある。
    release_date: str = "未定"


def page_url(page: int) -> str:
    return BASE.format(page=page)


def page_count(html: str) -> int | None:
    """全ページ数。取れなければ None。"""
    soup = BeautifulSoup(html, "html.parser")
    select = soup.select_one("#pageing_list")
    if not select:
        return None
    values = [int(o["value"]) for o in select.select("option[value]") if o["value"].isdigit()]
    return max(values) if values else None


def parse(html: str) -> list[RawProduct]:
    """一覧のHTMLから商品を取り出す。"""
    soup = BeautifulSoup(html, "html.parser")
    products: list[RawProduct] = []
    seen: set[str] = set()

    for card in soup.select(".c-card__name"):
        name = card.get_text(strip=True)
        if not name or name in seen:
            continue
        seen.add(name)

        product = RawProduct(name=name)

        # カード全体をさかのぼって、リンク・画像・価格・区分を拾う。
        box = card
        for _ in range(4):
            if box.parent is None:
                break
            box = box.parent
            if box.select_one(".c-card__name") and box.find("a", href=True):
                break

        link = box.find("a", href=True) if box else None
        if link:
            href = link["href"]
            if href.startswith("http"):
                product.url = href
            elif href.startswith("/"):
                product.url = "https://gashapon.jp" + href

        img = box.select_one("img[src]") if box else None
        if img:
            product.image_url = img["src"]

        if box:
            m = _PRICE.search(box.get_text(" ", strip=True))
            if m:
                product.price = int(m.group(1).replace(",", ""))

            label = box.select_one(".c-card__label, .c-card__cat")
            if label:
                product.series = label.get_text(strip=True)

        products.append(product)

    return products
