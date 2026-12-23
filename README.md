# pydoko

> 「pip install したのに ModuleNotFoundError」の原因を調べるツール

[![License: BSD 3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](LICENSE) ![Python 3.6+](https://img.shields.io/badge/Python-3.6%2B-blue.svg) ![依存なし](https://img.shields.io/badge/dependencies-none-green.svg) ![1ファイル](https://img.shields.io/badge/single--file-yes-green.svg)

入れたはずのライブラリが見つからない。たいていは、pip が別の Python に入れています。pydoko は、パソコンの中の Python をすべて探し、どれに入っているかと、正しいコマンドを表示します。

![入れたはずのライブラリを調べる](docs/img/ng.png)

画像つきのマニュアル: [https://monou-jp.github.io/pydoko/](https://monou-jp.github.io/pydoko/)

## こんなときに

- pip install は成功したのに、実行すると ModuleNotFoundError になる
- Python が何個入っているのか、わからなくなった
- エディタとコマンドで、違う Python が動いている
- 教室や職場で、ほかの人の環境を調べてあげたい

## 使い方の流れ

![使い方の流れ](docs/img/flow.svg)

## 用意するもの

- Python 3.6 以上
- `pydoko.py` の1ファイルだけ（追加のライブラリは不要）

```
curl -O https://raw.githubusercontent.com/monou-jp/pydoko/main/pydoko.py
```

コマンドとして入れることもできます。入れたあとは `pydoko` だけで呼び出せます。

```
python -m pip install git+https://github.com/monou-jp/pydoko
```

## 機能

| 機能 | 内容 |
|---|---|
| Python を全部探す | PATH、よくある場所、仮想環境、pyenv、conda、py ランチャー |
| pip の入れ先 | pip コマンドが、どの Python に入れるのかを表示 |
| 正しいコマンド | 今の Python に確実に入る形で表示 |
| 名前の違いを補う | cv2 → opencv-python、PIL → Pillow など |
| 同名ファイルを見つける | random.py のような自作ファイルが、本物を隠していないか |
| 仮想環境が必要な場合 | OS が管理する Python なら、venv を使う手順を案内 |

## コマンド

| コマンド | 内容 |
|---|---|
| `python pydoko.py` | Python と pip の状態を一覧にする |
| `python pydoko.py requests` | requests がどこに入っているか調べる |
| `python pydoko.py opencv-python` | pip の名前でも調べられる |
| `python pydoko.py cv2 --json` | 結果を JSON で出す |

すべての指定は `python pydoko.py --help` で確認できます。

## 画面の例

### 全体の状態を見る

![全体の状態を見る](docs/img/all.png)

### 自作ファイルが本物を隠している場合

![自作ファイルが本物を隠している場合](docs/img/shadow.png)

## うまく調べるコツ

**エラーが出たときと同じ方法で実行してください。** エディタの実行ボタンでエラーになるなら、pydoko.py も同じエディタで開いて実行します。違う方法で実行すると、違う Python を調べることになります。

## 注意点

- 見つけた Python を1つずつ起動して確かめるため、数が多いと十数秒かかることがあります。
- import できるかどうかは、場所があるかで判断します。ライブラリ自体が壊れている場合はわかりません。
- 何もインストールしません。表示されたコマンドは、自分で実行してください。

## 終了コード

0 = 今の Python に入っている / 1 = 入っていない / 2 = 指定の間違い

## テスト

```
python -m unittest discover -s tests
```

## ライセンス

[BSD 3-Clause License](LICENSE)

制作: [門王](https://monou.jp)
