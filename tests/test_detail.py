"""商品ページの読み取り。

記事にすると決めた商品だけ、1回だけ開いて事実を取る。
メーカーが書いた紹介文は取らない（よそのサイトの文章をそのまま載せないため）。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hobbywalker.collectors import bandai_candy, gashapon  # noqa: E402

バンダイの商品ページ = """
<html><head><meta property="og:image" content="https://example.com/large.jpg"></head>
<body>
<table class="itemDetailBox">
  <tr><th>価格</th><td>160円（税込:176円）</td></tr>
  <tr><th>発売日</th><td>2027 年1月4日 発売</td></tr>
  <tr><th>売場</th><td>全国量販店の菓子売場等</td></tr>
  <tr><th>対象年齢</th><td>3才以上</td></tr>
</table>
<div class="post text15">
こだわりのイラストを使用したカード付きウエハース第14弾が登場！<br>
●メタリックプラカード1枚(全28種)<br>
●キャラメルクリーム味ウエハース1枚<br>
(C)ABC-A・東映アニメーション<br>
※価格はメーカー希望小売価格表示です。<br>
</div>
</body></html>
"""

ガシャポンの商品ページ = """
<html><head><meta property="og:image" content="https://example.com/xl.jpg"></head>
<body>
<div class="pg-detailDefinition__wrap">
  <dl class="pg-detailDefinition"><dt class="pg-detailDefinition__title">発売時期</dt>
    <dd class="pg-detailDefinition__detail --releaseDate">2026年12月 第1週</dd></dl>
  <dl class="pg-detailDefinition"><dt class="pg-detailDefinition__title">価格(税込)</dt>
    <dd class="pg-detailDefinition__detail">300円</dd></dl>
  <dl class="pg-detailDefinition"><dt class="pg-detailDefinition__title">種類数</dt>
    <dd class="pg-detailDefinition__detail">全6種</dd></dl>
  <dl class="pg-detailDefinition"><dt class="pg-detailDefinition__title">対象年齢</dt>
    <dd class="pg-detailDefinition__detail">15才以上</dd></dl>
</div>
<p class="pg-detail__description">半立体のマスコットが付いたヘアゴムが登場！</p>
</body></html>
"""


def test_バンダイの商品ページから事実が取れる():
    d = bandai_candy.parse_detail(バンダイの商品ページ)
    assert d["価格"] == "160円（税込:176円）"
    assert d["発売日"] == "2027 年1月4日 発売"
    assert d["売場"] == "全国量販店の菓子売場等"
    assert d["対象年齢"] == "3才以上"
    assert d["内容"] == ["メタリックプラカード1枚(全28種)", "キャラメルクリーム味ウエハース1枚"]
    assert d["著作権"] == "(C)ABC-A・東映アニメーション"
    assert d["画像URL"] == "https://example.com/large.jpg"


def test_バンダイの紹介文と注意書きは取らない():
    d = bandai_candy.parse_detail(バンダイの商品ページ)
    中身 = " ".join(str(v) for v in d.values())
    assert "第14弾が登場" not in 中身, "メーカーの紹介文は持ち込まない"
    assert "メーカー希望小売価格表示" not in 中身, "注意書きは持ち込まない"


def test_ガシャポンの商品ページから事実が取れる():
    d = gashapon.parse_detail(ガシャポンの商品ページ)
    assert d["発売時期"] == "2026年12月 第1週"
    assert d["価格(税込)"] == "300円"
    assert d["種類数"] == "全6種"
    assert d["対象年齢"] == "15才以上"
    assert d["画像URL"] == "https://example.com/xl.jpg"


def test_ガシャポンの紹介文は取らない():
    d = gashapon.parse_detail(ガシャポンの商品ページ)
    assert "ヘアゴムが登場" not in " ".join(str(v) for v in d.values())
