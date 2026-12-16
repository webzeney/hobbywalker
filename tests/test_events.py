"""イベントの会期判定。商品の発売日とは別の決まりで動く。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hobbywalker.events import BEFORE, DURING, ENDED, UNKNOWN, Event, status  # noqa: E402


def test_開始前():
    assert status("2027-01-10", "2027-02-10", "2027-01-01") == BEFORE


def test_開始日を過ぎても終了日までは開催中():
    # 商品なら「発売済み」になるところ。イベントはここが違う
    assert status("2027-01-10", "2027-02-10", "2027-01-11") == DURING
    assert status("2027-01-10", "2027-02-10", "2027-02-10") == DURING


def test_終了日を過ぎたら終了():
    assert status("2027-01-10", "2027-02-10", "2027-02-11") == ENDED


def test_会期が分からなければ推測しない():
    assert status("", "", "2027-01-01") == UNKNOWN
    # 終了日だけ分からないときは開催中のままにする（勝手に終わらせない）
    assert status("2027-01-10", "", "2027-03-01") == DURING


def test_イベントは購入リンクを見張らない():
    assert Event(name="原画展").watch_shop_links is False
