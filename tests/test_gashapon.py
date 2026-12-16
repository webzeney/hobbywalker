"""ガシャポン公式の読み取り。

一覧には発売時期が無く、月ごとの予定ページにある。
この2つを商品コード（jan_code）で突き合わせるのが、ここの要点。
"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker.collectors import gashapon  # noqa: E402

一覧 = """
<div class="c-card__list">
  <a href="detail.php?jan_code=4582770158557000" class="c-card__link">
    <p class="c-card__thumb"><img src="https://example.com/a.jpg" alt="" /></p>
    <p class="c-card__name">テスト商品 ゴム</p>
    <div class="c-card__bottom">
      <p class="c-card__price"><span>300</span><span>円</span></p>
    </div>
  </a>
</div>
"""

予定 = """
<h2><span class="pg-tit__main--mo">2026.12</span><span>発売スケジュール</span></h2>
<div class="pg-schedule__lists">
  <div class="c-card__list">
    <a class="c-card__link" href="../products/detail.php?jan_code=4582770158557000">
      <p class="c-card__name">テスト商品 ゴム</p>
    </a>
  </div>
</div>
<div class="pg-recommend">
  <a href="../products/detail.php?jan_code=9999999999999999">よそのおすすめ</a>
</div>
"""


def test_一覧から商品ページのURLが取れる():
    items = gashapon.parse(一覧)
    assert len(items) == 1
    p = items[0]
    assert p.name == "テスト商品 ゴム"
    # 相対の書き方でも、たどれるURLに直す
    assert p.url == "https://gashapon.jp/products/detail.php?jan_code=4582770158557000"
    assert p.jan_code == "4582770158557000"
    assert p.price == 300
    assert p.image_url == "https://example.com/a.jpg"
    # 一覧だけでは発売時期は分からない
    assert p.release_date == "未定"


def test_予定のページから発売月が取れる():
    found = gashapon.parse_schedule(予定)
    assert found == {"4582770158557000": "2026-12"}, "おすすめ欄の商品は拾わない"


def test_一覧と予定が商品コードで結びつく():
    p = gashapon.parse(一覧)[0]
    found = gashapon.parse_schedule(予定)
    assert found.get(p.jan_code) == "2026-12"


def test_読む月は過去と先を順に並べる():
    months = gashapon.schedule_months(date(2026, 12, 16), back=2, ahead=1)
    assert months == ["202610", "202611", "202612", "202701"]


def test_年をまたいでも月がずれない():
    assert gashapon.schedule_months(date(2027, 1, 5), back=1, ahead=1) == [
        "202612", "202701", "202702",
    ]
