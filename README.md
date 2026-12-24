# pydoko

> 「pip install したのに ModuleNotFoundError」の原因を調べるツール

[![CI](https://github.com/monou-jp/pydoko/actions/workflows/ci.yml/badge.svg)](https://github.com/monou-jp/pydoko/actions/workflows/ci.yml)
[![License: BSD 3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](LICENSE)
![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)
![依存なし](https://img.shields.io/badge/dependencies-none-green.svg)
![1ファイル](https://img.shields.io/badge/single--file-yes-green.svg)

入れたはずのライブラリが見つからない。たいていは、pip が**別の Python** に入れています。
pydoko はパソコンの中の Python をすべて探し、どれに入っているかと、今の Python に確実に入る正しいコマンドを表示します。

![今の Python に入っていない例](docs/img/missing.png)

📖 画像つきの説明ページ: **https://monou-jp.github.io/pydoko/**

## こんなときに

- pip install は成功したのに、実行すると `ModuleNotFoundError` になる
- Python が何個入っているのか、わからなくなった
- エディタ（VS Code など）とコマンドで、違う Python が動いている
- 仮想環境を有効にし忘れたまま pip install した
- 授業や職場で、ほかの人の環境を調べてあげたい

## クイックスタート

必要なのは **Python 3.8 以上**だけです。追加のライブラリは使いません。

```sh
# 1. ダウンロード（プロジェクトのフォルダに置く）
curl -O https://raw.githubusercontent.com/monou-jp/pydoko/main/pydoko.py

# 2. エラーに出た名前をつけて、エラーが出たときと同じ方法で実行
python pydoko.py cv2

# 3. 表示されたコマンドをそのまま実行
```

コマンドとして入れることもできます（この方法は Python 3.9 以上）。入れたあとは `pydoko` だけで呼び出せます。

```sh
python -m pip install git+https://github.com/monou-jp/pydoko
# または
pipx install git+https://github.com/monou-jp/pydoko
uv tool install git+https://github.com/monou-jp/pydoko
```

> [!IMPORTANT]
> pydoko は「pydoko を起動した Python」を基準に調べます。**エラーが出たときと同じ方法で実行してください。**
> エディタの実行ボタンでエラーになるなら、pydoko.py もそのエディタで開いて実行します。
> コマンドとして入れた場合は `--python` で調べたい Python を指定できます。

## できること

| 機能 | 内容 |
|---|---|
| Python を全部探す | PATH、py ランチャー、公式版、Homebrew、pyenv、conda、uv、asdf、mise、有効な仮想環境、今のフォルダの venv |
| どれに入っているか | 見つけた Python ごとに [ある] / [ない] と、場所・版を表示 |
| コマンドの向き先 | `python` / `python3` / `py` / `pip` / `pip3` が、それぞれどの Python を指すか |
| 正しいコマンド | 今の Python に確実に入る `python -m pip install` の形で表示 |
| 名前の違いを補う | `cv2` → `opencv-python`、`PIL` → `Pillow` など。pip の名前で聞いても import 名を自動で調べる |
| 同名ファイルを見つける | `random.py` のような自作ファイルが、本物を隠していないか |
| 外された標準ライブラリ | `distutils`・`cgi`・`imghdr` など、新しい Python で外されたものと代わりのパッケージ |
| 仮想環境が必要な場合 | OS が管理する Python（PEP 668）なら、venv を使う手順を案内 |
| 壊れたもの・残骸 | 本体のないインストール、消した Python の pip、Microsoft Store を開くだけの python |
| 環境変数の注意 | `PYTHONHOME` / `PYTHONPATH` / 有効な仮想環境とのずれ |
| JSON 出力 | ほかのツールや CI から使える |

## 使い方

| コマンド | 内容 |
|---|---|
| `python pydoko.py` | Python・pip・コマンドの向き先を一覧にする |
| `python pydoko.py requests` | requests がどこに入っているか調べる |
| `python pydoko.py opencv-python` | pip の名前でも調べられる |
| `python pydoko.py numpy pandas` | いくつかまとめて調べる |
| `pydoko --python .venv/bin/python flask` | 指定した Python を「今の Python」として調べる |
| `python pydoko.py cv2 --json` | 結果を JSON で出す |

### オプション

| 指定 | 内容 |
|---|---|
| `--python PATH` | 「今の Python」として調べる Python。`python3.12` のようなコマンド名も可 |
| `--no-local` | 今のフォルダとその上にある `venv` / `.venv` / `env` を調べない |
| `--json` | 結果を JSON で出す |
| `--no-color` | 色をつけない（`NO_COLOR` でも同じ。`FORCE_COLOR` で常に色をつける） |
| `--version` / `--help` | 版 / 使い方 |

### 終了コード

`0` = 今の Python に全部入っている / `1` = 入っていないものがある / `2` = 指定の間違い・調べられない

## 画面の例

<details>
<summary>仮想環境を有効にし忘れた</summary>

![仮想環境を有効にし忘れた例](docs/img/venv.png)
</details>

<details>
<summary>全体の健康診断（引数なし）</summary>

![全体の状態を見る](docs/img/overview.png)
</details>

<details>
<summary>Ubuntu など、OS が管理する Python</summary>

![OS が管理する Python](docs/img/linux.png)
</details>

<details>
<summary>自作ファイルが本物を隠している</summary>

![自作ファイルが本物を隠している場合](docs/img/shadow.png)
</details>

## 注意点

- 何もインストール・変更しません。表示されたコマンドは、内容を確かめてから自分で実行してください。
- 見つけた Python を起動して確かめるため、Python が多いと数秒かかります。
- import できるかどうかは、場所があるかで判断します（ライブラリのコードは動かしません）。ライブラリ自体が壊れている場合はわからないことがあります。
- 今のフォルダの `venv` / `.venv` / `env` の Python も起動します。信頼できないフォルダでは `--no-local` をつけてください。詳しくは [SECURITY.md](SECURITY.md)。

## 開発

```sh
git clone https://github.com/monou-jp/pydoko
cd pydoko
python -m unittest discover -s tests -v
```

ファイルの構成:

```
pydoko.py              本体（この1ファイルだけで動く）
tests/                 テスト（標準の unittest）
docs/                  GitHub Pages の説明ページと画像
scripts/screenshot.py  docs/img の画面例を作るスクリプト
```

不具合の報告・要望は [Issues](https://github.com/monou-jp/pydoko/issues) へ。プルリクエストの前に [CONTRIBUTING.md](CONTRIBUTING.md) をご覧ください。変更履歴は [CHANGELOG.md](CHANGELOG.md) にあります。

## In English

**pydoko** finds out why you get `ModuleNotFoundError` right after a successful `pip install`.
It locates every Python interpreter on your machine (PATH, py launcher, Homebrew, pyenv, conda, uv, virtual environments …), shows which of them has the package, which Python `pip` / `python` actually point to, and prints a command that is guaranteed to install into the Python you are running. Single file, no dependencies, Python 3.8+, read-only. Output is in Japanese; use `--json` for machine-readable output.

```sh
curl -O https://raw.githubusercontent.com/monou-jp/pydoko/main/pydoko.py
python pydoko.py requests
```

## ライセンス

[BSD 3-Clause License](LICENSE)

制作: [門王](https://monou.jp)　/　説明ページの写真: [James Harrison](https://unsplash.com/@jstrippa)（Unsplash License）
