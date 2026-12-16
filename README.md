# HobbyWalker

1980年代生まれが子供から大人になるまでに夢中になったアイテムの、
新商品情報を集めて知らせるサイト。

**作業の決まりは `CLAUDE.md` にある。触る前に読むこと。**

## 置き場所

| | |
|---|---|
| このリポジトリ（公開） | コード、形態の判定ルール、名簿 |
| `hobbywalker-data`（非公開） | 商品データ、イベント、あとまわし箱 |

秘密情報はコードに書かない。すべて GitHub の Secrets に入れる。

## 中身

```
config/forms.yaml          形態（商品の種類）の判定ルール
data/subjects.csv          名簿。何を扱うかの判断の記録
src/hobbywalker/
  collectors/              集める（バンダイ キャンディ / ガシャポン公式）
  subjects.py              商品名から題材を決める
  forms.py                 商品名から形態を決める
  events.py                イベントの会期判定
  store.py                 CSV への記録
  pipeline.py              集める→決める→振り分ける→記録する
  wordpress.py             記事を出す
  cli.py                   コマンドの入口
tests/                     回帰テスト
```

## 動かす

```
pip install -r requirements.txt
PYTHONPATH=src python -m hobbywalker.cli crawl --data-dir _data
```

## テスト

```
PYTHONPATH=src:tools python -m pytest tests -q
```

テストは実装と同時に書く。実際に起きた誤爆はそのままテストにしてある。
