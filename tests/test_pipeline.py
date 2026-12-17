"""通し処理のテスト。

いちばん大事なのは「2回続けて動かしたとき、2回目に新しいものが出ない」こと。
これが崩れると、毎日同じものをあとまわし箱に積み続ける。

ここでは収集したページの控え（samples/）を使わず、商品名を直接並べて確かめる。
控えはリポジトリに入れないため、GitHub の自動実行でも必ず動くようにしてある。
"""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from hobbywalker.pipeline import run  # noqa: E402

SOURCE = "gashapon"

# 名簿で「扱う」題材2件、「扱わない」題材1件、名簿に無い題材2件。
ITEMS = [
    ("ドラゴンボール カプセルフィギュア", SOURCE, {}),
    ("キン肉マン ソフビコレクション", SOURCE, {}),
    ("ドラえもん ミニフィギュア", SOURCE, {}),
    ("ゆめみ堂のふしぎ石 マスコット", SOURCE, {}),
    ("くるくるパン工房 ラバーストラップ", SOURCE, {}),
]


def _items():
    return [tuple(x) for x in ITEMS]


def test_名簿のとおりに振り分けられる(tmp_path):
    r, _ = run(_items(), tmp_path, today="2026-12-16")
    assert r.collected == len(ITEMS)
    assert r.published_new == 2, "扱う題材の2件が出る"
    assert r.dropped == 1, "扱わない題材の1件は出ない"
    assert r.pending_new == 2, "名簿に無い2件はあとまわし箱へ"


def test_2回目は新しいものが出ない(tmp_path):
    first, _ = run(_items(), tmp_path, today="2026-12-16")
    assert first.published_new > 0
    assert first.pending_new > 0

    second, _ = run(_items(), tmp_path, today="2026-12-17")
    assert second.collected == first.collected
    assert second.published_new == 0, "2回目に新しい商品が出てはいけない"
    assert second.pending_new == 0, "2回目にあとまわし箱が増えてはいけない"
    # 1回目に見たものは、2回目では全部「既出」として数えられる
    assert second.published_seen == first.published_new + first.published_seen
    assert second.pending_seen == first.pending_new + first.pending_seen


def test_あとまわし箱に判定を入れると次から出なくなる(tmp_path):
    run(_items(), tmp_path, today="2026-12-16")

    path = tmp_path / "pending.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    target = rows[0]["見つかった名前"]
    for r in rows:
        if r["見つかった名前"] == target:
            r["判定"] = "扱わない"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    after, store = run(_items(), tmp_path, today="2026-12-17")
    assert after.pending_new == 0
    # 判定を入れた行は残り、判定も消えない
    assert store.pending.rows[rows[0]["id"]]["判定"] == "扱わない"


def test_記録が残る(tmp_path):
    run(_items(), tmp_path, today="2026-12-16")
    assert (tmp_path / "products.csv").exists()
    assert (tmp_path / "pending.csv").exists()
    rows = list(csv.DictReader((tmp_path / "products.csv").open(encoding="utf-8")))
    assert rows and rows[0]["初回"] == "2026-12-16"
    assert rows[0]["題材"]


# ここから下は、収集したページの控えが手元にあるときだけ動く。
_SAMPLE = ROOT / "samples" / "candy_2027_01.html"


@pytest.mark.skipif(not _SAMPLE.exists(), reason="収集したページの控えが無い（リポジトリには入れていない）")
def test_実データでも2回目は増えない(tmp_path):
    from run_pipeline import load_samples

    items = [(name, source, {}) for name, source in load_samples()]
    first, _ = run(items, tmp_path, today="2026-12-16")
    assert first.collected > 400
    assert first.published_new > 0

    second, _ = run(items, tmp_path, today="2026-12-17")
    assert second.published_new == 0
    assert second.pending_new == 0


def test_古い商品は出さない(tmp_path):
    items = [
        ("ドラゴンボール 新作フィギュア", SOURCE, {"発売日": "2026-12 第1週"}),
        ("キン肉マン 去年のフィギュア", SOURCE, {"発売日": "2026-09"}),
    ]
    r, _ = run(items, tmp_path, today="2026-12-17")
    assert r.published_new == 1, "先月以降の1件だけ出す"
    assert r.too_old == 1, "先々月より前の1件は見送り"


def test_発売時期が分からないものは出す(tmp_path):
    items = [("ドラゴンボール 発売日未定フィギュア", SOURCE, {"発売日": "未定"})]
    r, _ = run(items, tmp_path, today="2026-12-17")
    assert r.published_new == 1
    assert r.too_old == 0
