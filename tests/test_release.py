"""発売時期の読み取り。

収集先によって細かさが違う書き方を、同じものさしで比べられるようにする。
"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker import release  # noqa: E402

今日 = date(2026, 12, 17)


def test_書き方ごとに始まりの日が出る():
    assert release.starts_on("2026-12-14") == date(2026, 12, 14)
    assert release.starts_on("2026-12 第1週") == date(2026, 12, 1)
    assert release.starts_on("2026-12 第3週") == date(2026, 12, 15)
    assert release.starts_on("2026-12") == date(2026, 12, 1)
    assert release.starts_on("未定") is None
    assert release.starts_on("") is None


def test_月だけ取り出せる():
    assert release.month_of("2026-12 第4週") == "2026-12"
    assert release.month_of("未定") is None


def test_先月以降のものだけ通す():
    assert release.is_recent("2026-12 第1週", 今日) is True
    assert release.is_recent("2026-11", 今日) is True, "先月は通す"
    assert release.is_recent("2026-10", 今日) is False, "先々月は通さない"
    assert release.is_recent("2027-02", 今日) is True, "これから発売は通す"


def test_発売時期が分からないものは通す():
    assert release.is_recent("未定", 今日) is True, "古いと言い切れないので通す"


def test_新発売は発売から1か月():
    assert release.is_new("2026-12 第1週", 今日) is True
    assert release.is_new("2026-11-20", 今日) is True, "1か月以内"
    assert release.is_new("2026-11-10", 今日) is False, "1か月より前"
    assert release.is_new("2026-09", 今日) is False


def test_これから発売は新発売ではない():
    assert release.is_new("2027-01", 今日) is False
    assert release.is_upcoming("2027-01", 今日) is True
    assert release.is_upcoming("2026-12 第1週", 今日) is False


def test_分からないものは新発売にしない():
    assert release.is_new("未定", 今日) is False
    assert release.is_upcoming("未定", 今日) is False
