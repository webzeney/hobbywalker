"""コマンドから呼ぶ入口。GitHub Actions はここを叩く。"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import release
from .collectors import bandai_candy, gashapon
from .forms import FormClassifier
from .pipeline import run
from .store import Store, make_id
from .subjects import ACCEPT, SubjectBook

UA = "HobbyWalkerBot/1.0 (+https://hobbywalker.jp/)"
WAIT = 3  # 同じサイトへの読み込みは間隔を空ける


def _fetch(url: str) -> str:
    import urllib.request

    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8", errors="replace")


def collect(months: int = 3) -> list[tuple[str, str, dict]]:
    """集める。今月から数か月分のカレンダーと、ガシャポンの一覧。"""
    import time
    from datetime import date

    items: list[tuple[str, str, dict]] = []
    today = date.today()

    for i in range(months):
        y, m = today.year, today.month + i
        y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
        try:
            html = _fetch(bandai_candy.month_url(y, m))
        except Exception as e:  # noqa: BLE001
            print(f"  バンダイ キャンディ {y}/{m} が読めませんでした: {e}", file=sys.stderr)
            continue
        for p in bandai_candy.parse(html):
            items.append((p.name, p.source, {
                "発売日": p.release_date, "URL": p.url, "画像URL": p.image_url,
            }))
        time.sleep(WAIT)

    try:
        found = gashapon.parse(_fetch(gashapon.page_url(1)))
    except Exception as e:  # noqa: BLE001
        print(f"  ガシャポン公式が読めませんでした: {e}", file=sys.stderr)
        found = []

    # ガシャポンの一覧には発売時期が無い。月ごとの予定ページから拾って当てる。
    # 商品ページを1件ずつ開くより、こちらのほうが読み込み回数が少なくて済む。
    schedule: dict[str, str] = {}
    for ym in gashapon.schedule_months(today):
        time.sleep(WAIT)
        try:
            schedule.update(gashapon.parse_schedule(_fetch(gashapon.schedule_url(ym))))
        except Exception as e:  # noqa: BLE001
            print(f"  ガシャポンの発売予定 {ym} が読めませんでした: {e}", file=sys.stderr)

    for p in found:
        items.append((p.name, p.source, {
            "発売日": schedule.get(p.jan_code or "", p.release_date),
            "URL": p.url, "画像URL": p.image_url, "価格": p.price,
        }))

    if found:
        known = sum(1 for p in found if p.jan_code in schedule)
        print(f"  ガシャポン {len(found)}件 / 発売月が分かったもの {known}件")

    return items


def _known(data_dir: Path) -> set[str]:
    """すでに商品ページまで読んである商品の id。二度読みに行かないため。"""
    try:
        store = Store(data_dir)
    except Exception:  # noqa: BLE001
        return set()
    return {rid for rid, row in store.products.rows.items()
            if row.get("種類数") or row.get("対象年齢") or row.get("売場")}


def enrich(items, book, fc, today, known: set[str]) -> int:
    """記事になるものだけ、商品ページを開いて中身を足す。

    一覧やカレンダーには載っていない 種類数・税込価格・対象年齢・売場 を取る。
    すでに読んである商品は飛ばす。
    """
    import time

    読んだ = 0
    for name, source, extra in items:
        if make_id(name, source) in known:
            continue
        m = book.match(name)
        f = fc.classify(name, source)
        if m.verdict != ACCEPT or not f.decided:
            continue
        if not release.is_recent(extra.get("発売日", "未定"), today):
            continue
        url = extra.get("URL")
        if not url:
            continue
        time.sleep(WAIT)
        try:
            html = _fetch(url)
        except Exception as e:  # noqa: BLE001
            print(f"  商品ページが読めませんでした（{name}）: {e}", file=sys.stderr)
            continue
        parser = bandai_candy.parse_detail if source == bandai_candy.SOURCE else gashapon.parse_detail
        found = parser(html)
        # 記事に使う事実は、そのまま持ち回す（種類数・対象年齢・売場・セット内容・著作権）。
        extra["詳細"] = found
        値段 = found.get("価格") or found.get("価格(税込)")
        if 値段:
            extra["価格"] = 値段
        if found.get("画像URL"):
            extra["画像URL"] = found["画像URL"]
        読んだ += 1
    return 読んだ


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="HobbyWalker の巡回")
    ap.add_argument("command", choices=["crawl"])
    ap.add_argument("--data-dir", default="_data")
    ap.add_argument("--months", type=int, default=3)
    args = ap.parse_args(argv)

    from datetime import date

    dry = os.environ.get("HOBBYWALKER_DRY_RUN", "").lower() in ("1", "true", "yes")
    items = collect(args.months)
    if not items:
        print("::error::1件も集まりませんでした。収集先の作りが変わった可能性があります")
        return 1

    data_dir = Path(args.data_dir)
    book = SubjectBook()
    fc = FormClassifier()
    読んだ = enrich(items, book, fc, date.today(), _known(data_dir))
    if 読んだ:
        print(f"  商品ページを読んだもの {読んだ}件")

    publisher = None
    out_dir = data_dir
    if dry:
        from tempfile import mkdtemp
        out_dir = Path(mkdtemp())
    else:
        from .publish import Publisher
        from .wordpress import WordPress
        try:
            publisher = Publisher(WordPress())
        except Exception as e:  # noqa: BLE001
            print(f"::error::WordPress に接続できません: {e}")
            return 1

    report, _ = run(items, out_dir, book=book, fc=fc, publisher=publisher)
    print(report.summary())
    if publisher is not None:
        print(publisher.summary())
        for line in publisher.errors[:10]:
            print(f"::warning::{line}")
    if dry:
        print("（確かめるだけの実行なので、記録もサイトへの反映もしていません）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
