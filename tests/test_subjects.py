"""名簿の突き合わせが、意図どおりに当たり・外れることを確かめる。

ここに並べたのは、実データ534件で実際に起きた誤爆と、
正しく当たってほしい例。直したつもりで壊れたら、ここで止まる。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hobbywalker.subjects import SubjectBook  # noqa: E402

book = SubjectBook()


def subject_of(name):
    m = book.match(name)
    return m.subject.name if m.subject else None


def test_別名で当たる():
    assert subject_of("にふぉるめーしょん ワンピース大海賊シールウエハースLOG.16") == "ONE PIECE"
    assert subject_of("NARUTO-ナルト- 疾風伝 めじるしアクセサリー") == "NARUTO"


def test_親から引き継ぐ():
    m = book.match("SDガンダム BB戦士 ガンダム")
    assert m.subject.name == "BB戦士"
    assert m.verdict == "扱う"
    assert m.inherited_from == "SDガンダム"


def test_短い英字の別名は語として独立しているときだけ当てる():
    # RX-78-2 の中の RX を 仮面ライダーBLACK RX として拾わない。
    # 名簿に「ガンダム」単体が無いので、これは題材が決まらずあとまわし箱に行く。
    assert subject_of("EXCEED MODEL TRINITY RX-78-2 ガンダム") != "仮面ライダーBLACK RX"
    # miffy の中の FF を ファイナルファンタジー として拾わない
    assert subject_of("miffy カラフルカラビナマスコット") is None
    # Capsule の中の PS を プレイステーション として拾わない
    assert subject_of("CAPSULEVERSE ゴジラ") is None
    # SKZOO の中の FC を ファミリーコンピュータ として拾わない
    assert subject_of("SKZOO ぷくっとバースデークリアリング") is None


def test_商品の形を指す別名は題材に使わない():
    # 「ガシャポン」でカプセルトイに当てない
    assert subject_of("【フラットガシャポン】お文具といっしょ ガーゼタオルなのです。") is None


def test_扱わない題材は止まる():
    assert book.match("ポッキー").verdict == "扱わない"
    assert book.match("サンリオキャラクターズ ウエハース13").verdict == "扱わない"


def test_判定が空の題材は決まらない():
    m = book.match("仮面ライダー ソフビパッケージチャーム2")
    assert m.subject.name == "仮面ライダー"
    assert not m.decided


def test_先頭の販売区分タグは題材判定に使わない():
    # 【ジャンボカードダス】が名簿の「カードダス」に当たらない
    assert subject_of("【フラットガシャポン/ジャンボカードダス】アニメ『薬屋のひとりごと』 クリアポスター3") is None
    # 【】を外しても、そのあとの題材はちゃんと当たる
    assert subject_of("【箱売】機動戦士ガンダム MOBILE SUIT ENSEMBLE 31") == "機動戦士ガンダム"
    assert (
        subject_of("【ガシャポンバンダイオフィシャルショップ限定】HGドラゴンボール03")
        == "ドラゴンボール"
    )


def test_ボンボンドロップをコミックボンボンとして拾わない():
    assert subject_of("“ディズニーキャラクター” ボンボンドロップミニチュアチャーム") != "コミックボンボン"
    assert subject_of("サンリオキャラクターズ ボンボンドロップミニチュアチャーム2") != "コミックボンボン"


def test_ポケットモンスター表記でも当たる():
    # 商品名は「ポケットモンスター」と書くが、名簿の別名は「ポケモン」しかなかった
    m = book.match("ポケットモンスター しっぽみてみて！フィギュア4")
    assert m.subject.name == "ポケットモンスター 赤・緑"
    assert m.verdict == "扱わない"
