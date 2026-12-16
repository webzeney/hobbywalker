"""集めた商品を、名簿と形態で振り分ける。

収集 → 題材 → 形態 → 振り分け の通しを1か所にまとめたもの。
テストと測定の両方から呼ぶ。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hobbywalker.collectors import bandai_candy, gashapon  # noqa: E402
from hobbywalker.forms import FormClassifier  # noqa: E402
from hobbywalker.subjects import ACCEPT, REJECT, UNSURE, SubjectBook  # noqa: E402

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def load_samples():
    items = []
    for p in bandai_candy.parse((SAMPLES / "candy_2027_01.html").read_text(encoding="utf-8", errors="replace")):
        items.append((p.name, p.source))
    for p in gashapon.parse((SAMPLES / "gasha_p1.html").read_text(encoding="utf-8", errors="replace")):
        items.append((p.name, p.source))
    return items


def sort_items(items, fc=None, book=None):
    fc = fc or FormClassifier()
    book = book or SubjectBook()
    publish, dropped, pending = [], [], []
    for name, source in items:
        f = fc.classify(name, source)
        m = book.match(name)
        if f.decided and not f.publish:
            dropped.append((name, f"形態: {f.form}", m, f))
            continue
        if m.verdict == REJECT:
            dropped.append((name, f"名簿: {m.subject.name}", m, f))
            continue
        if m.verdict == ACCEPT and f.decided:
            publish.append((name, m, f))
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
        pending.append((name, " / ".join(why), m, f))
    return publish, dropped, pending
