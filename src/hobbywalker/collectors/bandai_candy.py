"""バンダイ キャンディ公式サイトの発売カレンダーを読む。

URL は月ごとに決まっている。
  https://www.bandai.co.jp/candy/calendar/<年>/<月>/index.html

robots.txt で禁止されているのは /common/ と /feed/ だけで、
このカレンダーは読んでよい（2026-12-16 確認）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

SOURCE = "bandai_candy"
BASE = "https://www.bandai.co.jp/candy/calendar/{year}/{month}/index.html"

# 「2027.1.4発売」「2027.1発送」のような文字列から日付と種別を取る。
_SCHEDULE = re.compile(r"(\d{4})\.(\d{1,2})(?:\.(\d{1,2}))?\s*(発売|発送)")


@dataclass
class RawProduct:
    """集めたままの商品。題材も形態もまだ判定していない。"""

    name: str
    url: str | None = None
    image_url: str | None = None
    release_year: int | None = None
    release_month: int | None = None
    release_day: int | None = None
    release_kind: str | None = None
    product_id: str | None = None
    source: str = SOURCE
    notes: list[str] = field(default_factory=list)

    @property
    def release_date(self) -> str:
        """発売日。日が分からなければ月までにする。推測で埋めない。"""
        if not self.release_year:
            return "未定"
        if self.release_day:
            return f"{self.release_year:04d}-{self.release_month:02d}-{self.release_day:02d}"
        if self.release_month:
            return f"{self.release_year:04d}-{self.release_month:02d}"
        return "未定"


def month_url(year: int, month: int) -> str:
    return BASE.format(year=year, month=month)


def parse(html: str) -> list[RawProduct]:
    """カレンダーのHTMLから商品を取り出す。"""
    soup = BeautifulSoup(html, "html.parser")
    products: list[RawProduct] = []
    seen: set[tuple[str, str | None]] = set()

    for dd in soup.select("dd.thumb"):
        title = dd.select_one(".thumbTitle")
        if not title:
            continue
        name = title.get_text(strip=True)
        if not name:
            continue

        link = dd.find("a", href=True)
        url = link["href"] if link and link["href"].startswith("http") else None

        key = (name, url)
        if key in seen:
            continue
        seen.add(key)

        product = RawProduct(name=name, url=url)

        img = dd.select_one("img[src]")
        if img:
            product.image_url = img["src"]

        schedule = dd.select_one(".thumbSchedule")
        if schedule:
            m = _SCHEDULE.search(schedule.get_text(strip=True))
            if m:
                product.release_year = int(m.group(1))
                product.release_month = int(m.group(2))
                product.release_day = int(m.group(3)) if m.group(3) else None
                product.release_kind = m.group(4)

        fav = dd.select_one("[data-product-id]")
        if fav:
            product.product_id = fav["data-product-id"]

        products.append(product)

    return products
