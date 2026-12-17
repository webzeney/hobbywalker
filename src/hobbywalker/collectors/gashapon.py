"""ガシャポン公式サイトを読む。

読むところは2つ。

  一覧   https://gashapon.jp/products/result.php?offset=<ページ番号>
         商品名・画像・価格・商品ページのURL。**発売時期は載っていない。**

  予定   https://gashapon.jp/schedule/?ym=<年月>
         その月に出る商品が並ぶ。1ページ＝1か月なので、
         ここに載っていればその商品の発売月が分かる。

商品ページを1件ずつ開かなくても、予定のページを月ごとに読めば発売月が分かる。
500件ぶん開くより、数ページ読むほうが相手のサイトに優しい。

robots.txt は置かれていない（2026-12-16 確認）。
同じサイトへの読み込みは間隔を空ける。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

SOURCE = "gashapon"
BASE = "https://gashapon.jp/products/result.php?offset={page}"
SCHEDULE = "https://gashapon.jp/schedule/?ym={ym}"

_PRICE = re.compile(r"([\d,]+)\s*円")
_JAN = re.compile(r"jan_code=(\d+)")
_YM = re.compile(r"(\d{4})\.(\d{1,2})")
_WEEK = re.compile(r"第(\d)週")


@dataclass
class RawProduct:
    """集めたままの商品。題材も形態もまだ判定していない。"""

    name: str
    jan_code: str | None = None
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


def schedule_url(ym: str) -> str:
    """ym は "202612" のような6桁。"""
    return SCHEDULE.format(ym=ym)


def schedule_months(today: date, back: int = 6, ahead: int = 3) -> list[str]:
    """読む月を並べる。過去にさかのぼるのは、一覧に数か月前の商品も混ざっているため。"""
    out: list[str] = []
    for i in range(-back, ahead + 1):
        m = today.month + i
        y = today.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        out.append(f"{y:04d}{m:02d}")
    return out


def parse_schedule(html: str) -> dict[str, str]:
    """予定のページから {商品コード: "YYYY-MM"} を作る。

    1ページが1か月分。中は「12月第1週より順次」のように週ごとに分かれているので、
    週が書いてあれば "2026-12 第1週"、まだなら "2026-12" を返す。

    先の月ほど週が決まっておらず、発売が近づくと週が入る。
    毎日読み直せば、その更新をそのまま拾える。
    """
    soup = BeautifulSoup(html, "html.parser")
    head = soup.select_one(".pg-tit__main--mo")
    if not head:
        return {}
    m = _YM.search(head.get_text(strip=True))
    if not m:
        return {}
    ym = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}"

    found: dict[str, str] = {}
    blocks = soup.select(".week")
    if not blocks:
        blocks = [soup]
    for block in blocks:
        head = block.select_one(".pg-tit__week")
        w = _WEEK.search(head.get_text(strip=True)) if head else None
        when = f"{ym} 第{w.group(1)}週" if w else ym
        for a in block.select(".pg-schedule__lists a[href*='jan_code=']"):
            j = _JAN.search(a["href"])
            if j:
                found[j.group(1)] = when
    return found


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
            # 一覧のリンクは "detail.php?jan_code=..." のような相対の書き方。
            product.url = urljoin("https://gashapon.jp/products/", link["href"])
            j = _JAN.search(product.url)
            if j:
                product.jan_code = j.group(1)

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


# ここから下は商品ページ（一覧やスケジュールから辿れる個別ページ）を読む。
# 記事にすると決まった商品だけ、1回だけ開く。


def parse_detail(html: str) -> dict:
    """商品ページから、記事に使う事実を取り出す。

    取るのは「発売時期」「価格」「種類数」「対象年齢」といった表の値だけ。
    メーカーが書いた紹介文はそのまま載せない（よそのサイトの文章になってしまうため）。
    """
    soup = BeautifulSoup(html, "html.parser")
    out: dict = {}
    for dl in soup.select(".pg-detailDefinition"):
        dt = dl.select_one(".pg-detailDefinition__title")
        dd = dl.select_one(".pg-detailDefinition__detail")
        if not dt or not dd:
            continue
        key = dt.get_text(" ", strip=True)
        value = re.sub(r"\s+", " ", dd.get_text(" ", strip=True)).strip()
        if key and value:
            out[key] = value
    img = soup.select_one('meta[property="og:image"]')
    if img and img.get("content"):
        out["画像URL"] = img["content"]
    return out
