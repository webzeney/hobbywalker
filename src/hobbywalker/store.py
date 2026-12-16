"""集めたものを CSV に残す。

GitHub Actions は毎回まっさらな機械で動くので、
リポジトリに置いた CSV だけが「前回までに何があったか」を知る手段になる。

- products.csv  出した商品。初めて見た日・最後に見た日・記事id
- events.csv    イベント。会期つき
- pending.csv   あとまわし箱。一度 × を付けた題材は二度と出さない
"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import asdict, dataclass, field, fields
from datetime import date
from pathlib import Path

PRODUCT_COLUMNS = [
    "id", "商品名", "題材", "形態", "状態", "発売日", "価格",
    "URL", "画像URL", "取得元", "購入リンク", "ステータス",
    "記事id", "初回", "最終",
]
EVENT_COLUMNS = [
    "id", "名称", "題材", "開始日", "終了日", "会場", "入場料",
    "URL", "取得元", "ステータス", "記事id", "初回", "最終",
]
PENDING_COLUMNS = ["id", "見つかった名前", "実例", "理由", "取得元", "初回", "最終", "出現回数", "判定"]


def make_id(*parts: str) -> str:
    """同じ商品に同じidが付くようにする。名前と取得元から作る。"""
    raw = "\u0000".join(p or "" for p in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


@dataclass
class ProductRow:
    id: str = ""
    商品名: str = ""
    題材: str = ""
    形態: str = ""
    状態: str = "新品"
    発売日: str = "未定"
    価格: str = ""
    URL: str = ""
    画像URL: str = ""
    取得元: str = ""
    購入リンク: str = ""
    ステータス: str = ""
    記事id: str = ""
    初回: str = ""
    最終: str = ""


@dataclass
class PendingRow:
    id: str = ""
    見つかった名前: str = ""
    実例: str = ""
    理由: str = ""
    取得元: str = ""
    初回: str = ""
    最終: str = ""
    出現回数: str = "1"
    判定: str = ""


class Table:
    """CSV ひとつ分。読む・足す・書く。"""

    def __init__(self, path: Path, columns: list[str], key: str = "id"):
        self.path = Path(path)
        self.columns = columns
        self.key = key
        self.rows: dict[str, dict] = {}
        if self.path.exists():
            with self.path.open(encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    self.rows[row[key]] = row

    def get(self, row_id: str) -> dict | None:
        return self.rows.get(row_id)

    def upsert(self, row: dict) -> tuple[bool, dict]:
        """足すか、あれば更新する。新しく足したかどうかを返す。"""
        row_id = row[self.key]
        existing = self.rows.get(row_id)
        if existing is None:
            self.rows[row_id] = row
            return True, row
        for k, v in row.items():
            # 初回と、人が決めた列は上書きしない
            if k in ("初回", "判定", "記事id") and existing.get(k):
                continue
            # 一度わかった発売日を「未定」で消さない
            if k == "発売日" and v == "未定" and existing.get(k) not in ("", "未定", None):
                continue
            if v:
                existing[k] = v
        return False, existing

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self.columns, extrasaction="ignore")
            w.writeheader()
            for row in self.rows.values():
                w.writerow(row)


class Store:
    """3つの CSV をまとめて扱う。"""

    def __init__(self, data_dir: Path, today: str | None = None):
        d = Path(data_dir)
        self.today = today or date.today().isoformat()
        self.products = Table(d / "products.csv", PRODUCT_COLUMNS)
        self.events = Table(d / "events.csv", EVENT_COLUMNS)
        self.pending = Table(d / "pending.csv", PENDING_COLUMNS)

    def record_product(self, row: ProductRow) -> bool:
        d = asdict(row)
        d["初回"] = self.today
        d["最終"] = self.today
        is_new, _ = self.products.upsert(d)
        return is_new

    def record_pending(self, name: str, sample: str, why: str, source: str) -> bool:
        """あとまわし箱に積む。

        すでに判定が入っているものは積まない。
        一度「扱わない」と決めた題材を、毎日出し続けないため。
        """
        row_id = make_id(name)
        existing = self.pending.get(row_id)
        if existing and existing.get("判定"):
            return False
        row = asdict(PendingRow(
            id=row_id, 見つかった名前=name, 実例=sample, 理由=why,
            取得元=source, 初回=self.today, 最終=self.today,
        ))
        is_new, merged = self.pending.upsert(row)
        if not is_new:
            merged["出現回数"] = str(int(merged.get("出現回数") or 1) + 1)
        return is_new

    def decided_pending(self) -> dict[str, str]:
        """人が判定を入れたあとまわし箱の中身。"""
        return {
            r["見つかった名前"]: r["判定"]
            for r in self.pending.rows.values()
            if r.get("判定")
        }

    def save(self) -> None:
        self.products.save()
        self.events.save()
        self.pending.save()
