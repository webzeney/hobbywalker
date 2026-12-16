"""名簿（題材の一覧）を読んで、商品名がどの題材のものかを決める。

決め方は CLAUDE.md のとおり。

  1. 親子でつながっている
  2. 近いほうが勝つ（長い名前から先に突き合わせる）
  3. 「扱う」は下にも効く
  4. 「扱わない」は下には効かない。見たことのない名前はあとまわし箱へ

名簿に無い題材は推測しない。
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parents[2] / "data" / "subjects.csv"

ACCEPT = "扱う"
REJECT = "扱わない"
UNSURE = "迷う"

# 題材ではなく商品の形を指す語。別名に入っていても突き合わせには使わない。
# これらは何にでも当たってしまい、題材を決める役に立たない。
FORM_WORDS = frozenset({
    "ガシャポン", "ガチャガチャ", "カプセル", "ソフビ", "ソフビ人形",
    "指人形", "シール", "カード", "下敷き", "消しゴム",
})

# 英数字だけの短い名前は、単語として独立しているときだけ当てる。
# 「RX」が「RX-78-2」の中に、「FF」が「miffy」の中に当たる事故を防ぐ。
STANDALONE_MAX = 4


@dataclass
class Subject:
    """名簿の1行。"""

    id: str
    name: str
    parent: str = ""
    aliases: tuple[str, ...] = ()
    verdict: str = ""
    genre: str = ""
    start_year: str = ""
    note: str = ""

    @property
    def keys(self) -> tuple[str, ...]:
        """突き合わせに使う名前。題材名と別名。"""
        return (self.name,) + self.aliases


@dataclass
class Match:
    """突き合わせの結果。なぜそう決まったかを残す。"""

    subject: Subject | None = None
    matched_key: str | None = None
    verdict: str = ""
    inherited_from: str | None = None
    candidates: list[str] = field(default_factory=list)

    @property
    def decided(self) -> bool:
        return self.verdict in (ACCEPT, REJECT)

    @property
    def publish(self) -> bool:
        return self.verdict == ACCEPT


class SubjectBook:
    """名簿。"""

    def __init__(self, path: Path | None = None):
        self.subjects: list[Subject] = []
        self.by_name: dict[str, Subject] = {}
        self._load(path or CSV_PATH)
        # 長い名前から先に当てる。これが「近いほうが勝つ」の実体。
        self._keys: list[tuple[str, Subject]] = sorted(
            (
                (k, s)
                for s in self.subjects
                for k in s.keys
                if k and k not in FORM_WORDS
            ),
            key=lambda kv: len(kv[0]),
            reverse=True,
        )

    def _load(self, path: Path) -> None:
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                aliases = tuple(
                    a.strip() for a in re.split(r"[・/]", row.get("別名", "") or "") if a.strip()
                )
                subject = Subject(
                    id=row["id"],
                    name=row["題材名"].strip(),
                    parent=(row.get("親") or "").strip(),
                    aliases=aliases,
                    verdict=(row.get("判定") or "").strip(),
                    genre=(row.get("ジャンル") or "").strip(),
                    start_year=(row.get("開始年") or "").strip(),
                    note=(row.get("メモ") or "").strip(),
                )
                self.subjects.append(subject)
                self.by_name[subject.name] = subject

    def resolve(self, subject: Subject) -> tuple[str, str | None]:
        """判定を決める。自分に判定が無ければ親をたどる。

        親が「扱う」なら引き継ぐ。親が「扱わない」なら引き継がない（あとまわし箱へ）。
        """
        if subject.verdict:
            return subject.verdict, None

        seen = {subject.name}
        parent_name = subject.parent
        while parent_name and parent_name not in seen:
            seen.add(parent_name)
            parent = self.by_name.get(parent_name)
            if parent is None:
                break
            if parent.verdict == ACCEPT:
                return ACCEPT, parent.name
            if parent.verdict == REJECT:
                # 「扱わない」は下には効かない。知らない子は人に見てもらう。
                return "", parent.name
            if parent.verdict == UNSURE:
                return UNSURE, parent.name
            parent_name = parent.parent
        return "", None

    def match(self, product_name: str) -> Match:
        """商品名から題材を決める。"""
        name = _normalize(_strip_sales_tags(product_name))
        hits: list[tuple[str, Subject]] = [
            (key, subject) for key, subject in self._keys if _contains(name, _normalize(key))
        ]
        if not hits:
            return Match()

        # 当たったもののうち「扱う」がひとつでもあれば、それを採る。
        # 「扱わない」は「扱う」を打ち消さない。
        for key, subject in hits:
            verdict, inherited = self.resolve(subject)
            if verdict == ACCEPT:
                return Match(subject, key, ACCEPT, inherited, [s.name for _, s in hits])

        key, subject = hits[0]
        verdict, inherited = self.resolve(subject)
        return Match(subject, key, verdict, inherited, [s.name for _, s in hits])


_WIDTH = str.maketrans(
    "ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
    "ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ"
    "０１２３４５６７８９＆－×",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789&-x",
)


def _normalize(text: str) -> str:
    text = text.translate(_WIDTH)
    text = re.sub(r"[\s　]+", "", text)
    return text.upper()


_ALNUM = re.compile(r"^[A-Z0-9&\-]+$")


def _contains(haystack: str, needle: str) -> bool:
    """商品名に題材の名前が入っているか。

    日本語を含む名前は、そのまま部分一致で見る。
    英数字だけの短い名前（RX、FF、PS、FC など）は、前後が英数字でないときだけ当てる。
    「RX-78-2」の中の RX や、「miffy」の中の FF を拾わないため。
    """
    if not needle:
        return False
    if len(needle) > STANDALONE_MAX or not _ALNUM.match(needle):
        return needle in haystack
    pattern = r"(?<![A-Z0-9])" + re.escape(needle) + r"(?![A-Z0-9])"
    return re.search(pattern, haystack) is not None


_SALES_TAG = re.compile(r"^(?:【[^】]*】)+")


def _strip_sales_tags(name: str) -> str:
    """商品名の先頭の【】を落とす。

    【フラットガシャポン】【箱売】【プレミアムバンダイ限定】のような、
    売り方や限定であることを示す表記。題材とは関係がないので突き合わせに使わない。
    【ジャンボカードダス】が名簿の「カードダス」に当たる、といった事故を防ぐ。
    """
    return _SALES_TAG.sub("", name).strip()
