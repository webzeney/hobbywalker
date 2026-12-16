"""形態（商品の種類）の判定。

商品名から、玩具なのかカードなのかイベントなのかを決める。
決まらなかったものは None を返す。推測はしない。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config" / "forms.yaml"


@dataclass(frozen=True)
class Form:
    """ひとつの形態。"""

    name: str
    publish: bool
    patterns: tuple[str, ...]

    def match(self, product_name: str) -> str | None:
        """当たったキーワードを返す。当たらなければ None。"""
        for pattern in self.patterns:
            if pattern in product_name:
                return pattern
        return None


@dataclass(frozen=True)
class FormVerdict:
    """判定の結果。なぜそう決まったかを残す。"""

    form: str | None
    publish: bool
    matched: str | None

    @property
    def decided(self) -> bool:
        return self.form is not None


class FormClassifier:
    """forms.yaml を読んで商品名を振り分ける。"""

    def __init__(self, config_path: Path | None = None):
        path = config_path or CONFIG
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        self.forms = tuple(
            Form(
                name=item["name"],
                publish=bool(item.get("publish", True)),
                patterns=tuple(item.get("patterns", [])),
            )
            for item in data.get("forms", [])
        )
        self.source_defaults = data.get("source_defaults", {}) or {}

    def classify(self, product_name: str, source: str | None = None) -> FormVerdict:
        name = _normalize(product_name)
        for form in self.forms:
            matched = form.match(name)
            if matched:
                return FormVerdict(form.name, form.publish, matched)

        default = self.source_defaults.get(source) if source else None
        if default:
            for form in self.forms:
                if form.name == default:
                    return FormVerdict(form.name, form.publish, "取得元の既定")

        return FormVerdict(None, False, None)


_WIDTH = str.maketrans(
    "ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
    "ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ"
    "０１２３４５６７８９＆－",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789&-",
)


def _normalize(text: str) -> str:
    """表記ゆれを吸収する。全角英数を半角に、連続する空白をひとつに。"""
    text = text.translate(_WIDTH)
    text = re.sub(r"[\s　]+", " ", text)
    return text.strip()
