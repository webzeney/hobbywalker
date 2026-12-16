"""記録のしかた。

いちど分かった発売日を、あとの巡回で「未定」に戻してしまわないこと。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker.store import ProductRow, Store  # noqa: E402


def _row(発売日):
    return ProductRow(id="x1", 商品名="テスト商品", 題材="ドラゴンボール",
                      形態="玩具・フィギュア", 発売日=発売日, 取得元="gashapon")


def test_発売日が未定から決まったら書き換わる(tmp_path):
    s = Store(tmp_path, today="2026-12-16")
    s.record_product(_row("未定"))
    s.save()

    s2 = Store(tmp_path, today="2026-12-17")
    s2.record_product(_row("2027-01"))
    s2.save()

    s3 = Store(tmp_path, today="2026-12-18")
    assert s3.products.rows["x1"]["発売日"] == "2027-01"


def test_決まった発売日を未定で消さない(tmp_path):
    s = Store(tmp_path, today="2026-12-16")
    s.record_product(_row("2027-01"))
    s.save()

    # 次の巡回で予定のページから拾えなかった場合
    s2 = Store(tmp_path, today="2026-12-17")
    s2.record_product(_row("未定"))
    s2.save()

    s3 = Store(tmp_path, today="2026-12-18")
    assert s3.products.rows["x1"]["発売日"] == "2027-01", "一度わかった発売日は残す"


def test_初回は書き換わらない(tmp_path):
    s = Store(tmp_path, today="2026-12-16")
    s.record_product(_row("未定"))
    s.save()

    s2 = Store(tmp_path, today="2026-12-20")
    s2.record_product(_row("未定"))
    s2.save()

    row = Store(tmp_path, today="2026-12-21").products.rows["x1"]
    assert row["初回"] == "2026-12-16"
    assert row["最終"] == "2026-12-20"
