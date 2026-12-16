"""展示・イベントの扱い。

商品ではないので、発売日・価格・購入リンクを持たない。
代わりに会期（開始日〜終了日）を持ち、開催前／開催中／終了を切り替える。

購入リンクを見張り続ける処理の対象からは外す。イベントにリンクは付かない。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

BEFORE = "開催前"
DURING = "開催中"
ENDED = "終了"
UNKNOWN = "会期未定"


@dataclass
class Event:
    name: str
    subject: str = ""
    start_date: str = ""
    end_date: str = ""
    venue: str = ""
    fee: str = ""
    url: str = ""
    source: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def watch_shop_links(self) -> bool:
        """購入リンクを見張るか。イベントは見張らない。"""
        return False


def _parse(value: str) -> date | None:
    try:
        y, m, d = (int(x) for x in value.split("-"))
        return date(y, m, d)
    except (ValueError, AttributeError):
        return None


def status(start: str, end: str, today: str | date | None = None) -> str:
    """会期から、いまの状態を決める。

    開始日を過ぎていても、終了日までは「開催中」。
    ここが商品（発売日を過ぎたら発売済み）と違うところ。
    """
    now = today if isinstance(today, date) else _parse(str(today)) or date.today()
    s, e = _parse(start), _parse(end)

    if s is None and e is None:
        return UNKNOWN
    if s and now < s:
        return BEFORE
    if e and now > e:
        return ENDED
    if s and e and s <= now <= e:
        return DURING
    if s and now >= s and e is None:
        # 終了日が分からないときは、推測せず開催中のままにする
        return DURING
    return UNKNOWN
