"""毎日の通し処理。

  集める → 題材を決める → 形態を決める → 振り分ける → 記録する

振り分けの結果は3つ。
  出す       … 名簿で扱う題材、かつ形態が決まっていて載せる形態、かつ発売が先月以降
  出さない   … 名簿で扱わない題材、または載せない形態
  あとまわし … それ以外。人が判定を入れるまで待つ
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from . import release
from .forms import FormClassifier
from .store import ProductRow, Store, make_id
from .subjects import ACCEPT, REJECT, UNSURE, SubjectBook


@dataclass
class Report:
    """1回の実行で何が起きたか。"""

    collected: int = 0
    published_new: int = 0
    published_seen: int = 0
    dropped: int = 0
    too_old: int = 0
    pending_new: int = 0
    pending_seen: int = 0
    errors: list[str] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"集めた {self.collected}件 / "
            f"新しく出す {self.published_new}件（既出 {self.published_seen}） / "
            f"出さない {self.dropped}件 / "
            f"古いので見送り {self.too_old}件 / "
            f"あとまわし箱に新規 {self.pending_new}件（既出 {self.pending_seen}）"
        )


def run(items, data_dir: Path, today: str | None = None,
        book: SubjectBook | None = None, fc: FormClassifier | None = None,
        publisher=None) -> tuple[Report, Store]:
    """items は (商品名, 取得元, 付帯情報dict) の並び。

    publisher を渡すと、出すと決まったものをそのまま記事にする。
    渡さなければ記録だけ（確かめるだけの実行や、テスト）。
    """
    book = book or SubjectBook()
    fc = fc or FormClassifier()
    store = Store(data_dir, today=today)
    # 発売が先月より前のものは、新商品のお知らせにならないので出さない。
    today_date = date.fromisoformat(today) if today else date.today()
    decided = store.decided_pending()
    report = Report()

    for name, source, extra in items:
        report.collected += 1
        m = book.match(name)
        f = fc.classify(name, source)

        if f.decided and not f.publish:
            report.dropped += 1
            continue
        if m.verdict == REJECT:
            report.dropped += 1
            continue

        if m.verdict == ACCEPT and f.decided:
            if not release.is_recent(extra.get("発売日", "未定"), today_date):
                report.too_old += 1
                continue
            row = ProductRow(
                id=make_id(name, source),
                商品名=name,
                題材=m.subject.name,
                形態=f.form,
                発売日=extra.get("発売日", "未定"),
                価格=str(extra.get("価格") or ""),
                URL=extra.get("URL") or "",
                画像URL=extra.get("画像URL") or "",
                取得元=source,
                ステータス=extra.get("ステータス", ""),
            )
            is_new = store.record_product(row)
            if is_new:
                report.published_new += 1
            else:
                report.published_seen += 1
            if publisher is not None:
                stored = store.products.rows[row.id]
                post_id = publisher.publish(stored, detail=extra.get("詳細"))
                if post_id:
                    stored["記事id"] = str(post_id)
                    stored["ステータス"] = "公開"
            continue

        # あとまわし箱へ。すでに人が判定を入れた題材なら、その判定に従う。
        key = m.subject.name if m.subject else name
        if key in decided:
            if decided[key] == ACCEPT:
                report.published_seen += 1
            else:
                report.dropped += 1
            continue

        why = []
        if not m.subject:
            why.append("題材が名簿に無い")
        elif m.verdict == UNSURE:
            why.append(f"題材（{m.subject.name} は迷う）")
        elif not m.decided:
            why.append(f"題材（{m.subject.name} 未判定）")
        if not f.decided:
            why.append("形態が決まらない")

        if store.record_pending(key, name, " / ".join(why), source):
            report.pending_new += 1
        else:
            report.pending_seen += 1

    # 名簿で「扱わない」に変わった題材の記事は、消さずに下書きへ下げる。
    if publisher is not None:
        for stored in store.products.rows.values():
            if not stored.get("記事id") or stored.get("ステータス") == "下書き":
                continue
            again = book.match(stored.get("商品名") or "")
            if again.verdict == REJECT and publisher.unpublish(stored):
                stored["ステータス"] = "下書き"

    store.save()
    return report, store
