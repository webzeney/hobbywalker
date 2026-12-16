"""コマンドから呼ぶ入口。GitHub Actions はここを叩く。"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .collectors import bandai_candy, gashapon
from .pipeline import run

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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="HobbyWalker の巡回")
    ap.add_argument("command", choices=["crawl"])
    ap.add_argument("--data-dir", default="_data")
    ap.add_argument("--months", type=int, default=3)
    args = ap.parse_args(argv)

    dry = os.environ.get("HOBBYWALKER_DRY_RUN", "").lower() in ("1", "true", "yes")
    items = collect(args.months)
    if not items:
        print("::error::1件も集まりませんでした。収集先の作りが変わった可能性があります")
        return 1

    data_dir = Path("/dev/null") if dry else Path(args.data_dir)
    if dry:
        from tempfile import mkdtemp
        data_dir = Path(mkdtemp())

    report, _ = run(items, data_dir)
    print(report.summary())
    if dry:
        print("（確かめるだけの実行なので、記録もサイトへの反映もしていません）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
