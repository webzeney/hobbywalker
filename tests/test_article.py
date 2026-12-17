"""記事の組み立て。

いちばん大事なのは、**文章が設定ファイルから来ている**こと。
あとで用意するナビゲーターが決まったら、設定の文を書き換えるだけで
公開済みの記事も含めて語り口を入れ替えられる。
"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker.article import Navigator, build, title  # noqa: E402

今日 = date(2026, 12, 17)

商品 = {
    "商品名": "たまごっちパラダイス ツインウエハース",
    "題材": "たまごっち",
    "形態": "カード・シール",
    "発売日": "2026-12 第4週",
    "価格": "300",
    "URL": "https://gashapon.jp/products/detail.php?jan_code=1",
    "画像URL": "https://example.com/a.jpg",
}
詳細 = {"価格(税込)": "300円", "種類数": "全6種", "対象年齢": "15才以上",
        "内容": ["シール1枚", "ウエハース1枚"], "著作権": "(C)BANDAI"}


def _navi(**上書き):
    文 = {"発売予定": "{商品名}が{発売時期}に発売されます。",
          "発売中": "{商品名}が発売中です。",
          "発売済み": "{商品名}が{発売時期}に発売されました。",
          "価格": "価格は{価格}です。",
          "種類数": "ラインナップは{種類数}です。",
          "内容": "{内容}が入っています。"}
    文.update(上書き.pop("文", {}))
    return Navigator(文=文, **上書き)


def test_見出しは商品名と発売時期と種類数():
    assert title("テスト商品", "2026-12 第4週", "全6種") == "テスト商品 2026年12月第4週発売 全6種"
    assert title("テスト商品", "未定") == "テスト商品 発売時期未定"


def test_設定の文を書き換えると記事の語り口が変わる():
    ふつう = _navi()
    _, a = build(ふつう, 商品, 詳細, today=今日)
    assert "に発売されます。" in a

    ナビ = _navi(名前="ホビ太", あいさつ="やあ、ホビ太だよ。",
                文={"発売予定": "{商品名}、{発売時期}に出るってさ！"})
    _, b = build(ナビ, 商品, 詳細, today=今日)
    assert "出るってさ！" in b
    assert "やあ、ホビ太だよ。" in b
    assert "に発売されます。" not in b, "古い言い回しが残ってはいけない"


def test_表と出典とセット内容が入る():
    _, body = build(_navi(), 商品, 詳細, today=今日)
    assert "<dt>題材</dt><dd>たまごっち</dd>" in body
    assert "spec-table" in body and "spec-row" in body
    assert "<dd>2026年12月第4週</dd>" in body
    assert "<dd>全6種</dd>" in body
    assert "<li>シール1枚</li>" in body
    assert 商品["URL"] in body
    assert "(C)BANDAI" in body


def test_画像のaltは空にする():
    _, body = build(_navi(), 商品, 詳細, today=今日)
    assert 'alt=""' in body


def test_発売のタイミングで言い方が変わる():
    先 = dict(商品, 発売日="2027-02")
    _, a = build(_navi(), 先, {}, today=今日)
    assert "に発売されます。" in a

    最近 = dict(商品, 発売日="2026-12 第1週")
    _, b = build(_navi(), 最近, {}, today=今日)
    assert "発売中です。" in b

    昔 = dict(商品, 発売日="2026-09")
    _, c = build(_navi(), 昔, {}, today=今日)
    assert "に発売されました。" in c


def test_設定の文が空なら何も書かない():
    から = Navigator(文={})
    _, body = build(から, 商品, 詳細, today=今日)
    assert 'class="navi"' not in body, "語る文が無ければ、語りの段落は作らない"
    assert "<h2>商品情報</h2>" in body, "事実の表は残る"


def test_同梱の設定ファイルが読める():
    n = Navigator.load()
    assert n.文.get("発売予定"), "config/navigator.yaml に文の型が入っている"
