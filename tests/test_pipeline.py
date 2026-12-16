"""通し処理のテスト。

いちばん大事なのは「2回続けて動かしたとき、2回目に新しいものが出ない」こと。
これが崩れると、毎日同じものをあとまわし箱に積み続ける。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from hobbywalker.pipeline import run  # noqa: E402
from run_pipeline import load_samples  # noqa: E402


def _items():
    return [(name, source, {}) for name, source in load_samples()]


def test_2回目は新しいものが出ない(tmp_path):
    first, _ = run(_items(), tmp_path, today="2026-12-16")
    assert first.collected > 400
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

    import csv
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
    import csv
    rows = list(csv.DictReader((tmp_path / "products.csv").open(encoding="utf-8")))
    assert rows and rows[0]["初回"] == "2026-12-16"
    assert rows[0]["題材"]
