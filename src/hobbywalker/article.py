"""記事の本文を組み立てる。

**ここが、記事の文章を作る唯一の場所。**

文そのものは `config/navigator.yaml` に置いてある。あとで用意するナビゲーターが
決まったら、あのファイルの文を書き換えるだけで、公開済みの記事も含めて
語り口を入れ替えられる（`記事id` を保管庫に持っているので作り直せる）。

クラス名はテーマの style.css にあるものを使う（spec-table / spec-row / source-note /
source-link / buy-note）。テーマは作り直す予定だが、同じ名前を引き継げば記事は作り直さずに済む。

ナビゲーターの語りは `<div class="navi">` で囲む。**テーマはこれを吹き出しとして描くだけ**で、
文章そのものは作らない。文章は集めた事実から組み立てるので、記事の側に持つのが筋。
吹き出しは1記事に複数置ける（はじめの一言と、締めの一言）。

メーカーが書いた紹介文は使わない。使うのは事実だけ。
価格・発売日・セット内容・種類数に著作権はないが、紹介文にはある。
同じ文章が公式サイトとこちらに並ぶと、検索でも不利になる。
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from . import release

HERE = Path(__file__).resolve().parents[2]
CONFIG = HERE / "config" / "navigator.yaml"


@dataclass
class Navigator:
    """記事の語り手。名前が決まるまでは、ただの「です・ます」。"""

    名前: str = ""
    あいさつ: str = ""
    文: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None = None) -> "Navigator":
        p = path or CONFIG
        if not p.exists():
            return cls()
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        return cls(名前=data.get("名前", "") or "",
                   あいさつ=data.get("あいさつ", "") or "",
                   文=data.get("文", {}) or {})

    def say(self, key: str, **values) -> str:
        """型に差し込んで1文を作る。型が空なら何も返さない。"""
        form = (self.文.get(key) or "").strip()
        if not form:
            return ""
        try:
            return form.format(**values)
        except KeyError:
            return ""


def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def _row(name: str, value) -> str:
    if not value:
        return ""
    return f"<div class=\"spec-row\"><dt>{_esc(name)}</dt><dd>{_esc(value)}</dd></div>"


def title(name: str, when: str, kinds: str = "") -> str:
    """記事の見出し。商品名＋発売時期（＋種類数）。"""
    parts = [name.strip()]
    if when and when != release.UNKNOWN:
        parts.append(f"{release.jp(when)}発売")
    else:
        parts.append("発売時期未定")
    if kinds:
        parts.append(kinds)
    return " ".join(parts)


def story(navi: Navigator, name: str, when: str, price: str = "",
          kinds: str = "", contents: list[str] | None = None,
          today: date | None = None) -> str:
    """ナビゲーターが話す部分。事実をつないだだけの文章。"""
    today = today or date.today()
    lines = []

    見せる時期 = release.jp(when)
    if release.is_upcoming(when, today):
        lines.append(navi.say("発売予定", 商品名=name, 発売時期=見せる時期))
    elif release.starts_on(when) is None:
        lines.append(navi.say("発売予定", 商品名=name, 発売時期="発売時期未定"))
    elif release.is_new(when, today):
        lines.append(navi.say("発売中", 商品名=name, 発売時期=見せる時期))
    else:
        lines.append(navi.say("発売済み", 商品名=name, 発売時期=見せる時期))

    if price:
        lines.append(navi.say("価格", 価格=price))
    if kinds:
        lines.append(navi.say("種類数", 種類数=kinds))
    if contents:
        lines.append(navi.say("内容", 内容="、".join(contents)))

    return "".join(x for x in lines if x)


def build(navi: Navigator, product: dict, detail: dict | None = None,
          today: date | None = None) -> tuple[str, str]:
    """(見出し, 本文HTML) を返す。

    product … 保管庫に入れる並びと同じ（商品名・題材・形態・発売日・価格・URL・画像URL）
    detail  … 商品ページから取った事実（無くてもよい）
    """
    detail = detail or {}
    name = product.get("商品名", "")
    when = product.get("発売日", release.UNKNOWN)
    price = detail.get("価格") or detail.get("価格(税込)") or product.get("価格", "")
    if price and str(price).isdigit():
        price = f"{int(price):,}円"
    kinds = detail.get("種類数", "")
    contents = detail.get("内容") or []
    image = detail.get("画像URL") or product.get("画像URL", "")

    out: list[str] = []

    if navi.あいさつ:
        out.append(f"<div class=\"navi\"><p>{_esc(navi.あいさつ)}</p></div>")

    if image:
        out.append(f"<figure><img src=\"{_esc(image)}\" alt=\"\" /></figure>")

    talk = story(navi, name, when, price=str(price), kinds=kinds,
                 contents=contents, today=today)
    if talk:
        out.append(f"<div class=\"navi\"><p>{_esc(talk)}</p></div>")

    out.append("<h2>商品情報</h2>")
    out.append("<dl class=\"spec-table\">")
    out.append(_row("題材", product.get("題材", "")))
    out.append(_row("種類", product.get("形態", "")))
    out.append(_row("発売時期", release.jp(when)))
    out.append(_row("価格", price))
    out.append(_row("ラインナップ", kinds))
    out.append(_row("対象年齢", detail.get("対象年齢", "")))
    out.append(_row("売場", detail.get("売場", "")))
    out.append("</dl>")

    if contents:
        out.append("<h2>セット内容</h2>")
        out.append("<ul>")
        for c in contents:
            out.append(f"<li>{_esc(c)}</li>")
        out.append("</ul>")

    url = product.get("URL", "")
    if url:
        out.append("<p class=\"source-note\">本記事の情報は公式サイトの公開情報を基にしています。"
                   f"<a class=\"source-link\" href=\"{_esc(url)}\" rel=\"nofollow noopener\" target=\"_blank\">公式サイトの商品ページ</a></p>")

    if detail.get("著作権"):
        out.append(f"<p class=\"buy-note\">{_esc(detail['著作権'])}</p>")

    if navi.あいさつ or navi.文.get("締め"):
        closing = navi.say("締め")
        if closing:
            out.append(f"<div class=\"navi\"><p>{_esc(closing)}</p></div>")

    return title(name, when, kinds), "\n".join(x for x in out if x)
