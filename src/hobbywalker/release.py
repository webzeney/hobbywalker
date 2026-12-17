"""発売時期の読み取り。

書き方は収集先によって細かさが違う。

    2026-12-14       日まで分かる（バンダイ キャンディ）
    2026-12 第1週    週まで分かる（ガシャポン公式）
    2026-12          月までしか分からない
    未定             分からない

どれも「いちばん早くて、いつ店に並びはじめるか」を出せば、同じものさしで比べられる。
"""

from __future__ import annotations

import re
from datetime import date

UNKNOWN = "未定"

_DAY = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_WEEK = re.compile(r"^(\d{4})-(\d{1,2})\s*第(\d)週$")
_MONTH = re.compile(r"^(\d{4})-(\d{1,2})$")


def starts_on(release: str | None) -> date | None:
    """その発売時期の、いちばん早い日。分からなければ None。

    週までしか分からないものは、その週の初日を始まりとみなす。
    （第1週＝1日、第2週＝8日、第3週＝15日、第4週＝22日）
    """
    if not release:
        return None
    t = release.strip()

    m = _DAY.match(t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = _WEEK.match(t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), (int(m.group(3)) - 1) * 7 + 1)
    m = _MONTH.match(t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), 1)
    return None


def month_of(release: str | None) -> str | None:
    """"2026-12" の形。分からなければ None。"""
    d = starts_on(release)
    return f"{d.year:04d}-{d.month:02d}" if d else None


def _month_start(d: date, back: int) -> date:
    """d の月から back か月さかのぼった月の、1日。"""
    m = d.month - back
    y = d.year + (m - 1) // 12
    return date(y, (m - 1) % 12 + 1, 1)


def is_recent(release: str | None, today: date, back: int = 1) -> bool:
    """発売が「back か月前の月」以降か。

    サイトに出すかどうかの線引きに使う。
    発売時期が分からないものは、古いとは言い切れないので通す。
    """
    d = starts_on(release)
    if d is None:
        return True
    return d >= _month_start(today, back)


def _months_ago(d: date, n: int) -> date:
    """n か月前の同じ日。月末がない月は、その月の末日に寄せる。"""
    m = d.month - n
    y = d.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    day = d.day
    while day > 1:
        try:
            return date(y, m, day)
        except ValueError:
            day -= 1
    return date(y, m, 1)


def is_upcoming(release: str | None, today: date) -> bool:
    """これから発売か。分からないものは False。"""
    d = starts_on(release)
    return d is not None and d > today


def is_new(release: str | None, today: date, months: int = 1) -> bool:
    """発売から months か月以内か。

    「新発売」の札をいつまで付けるか、の判断に使う。
    これから発売のものは「新発売」ではなく「発売予定」なので False。
    分からないものも False。
    """
    d = starts_on(release)
    if d is None or d > today:
        return False
    return d >= _months_ago(today, months)


def jp(release: str | None) -> str:
    """読む人に見せる形。"2027年1月4日" "2026年12月第1週" "2026年12月" "未定"。"""
    if not release:
        return UNKNOWN
    t = release.strip()
    m = _DAY.match(t)
    if m:
        return f"{int(m.group(1))}年{int(m.group(2))}月{int(m.group(3))}日"
    m = _WEEK.match(t)
    if m:
        return f"{int(m.group(1))}年{int(m.group(2))}月第{m.group(3)}週"
    m = _MONTH.match(t)
    if m:
        return f"{int(m.group(1))}年{int(m.group(2))}月"
    return t
