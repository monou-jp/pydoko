# 貢献のしかた

pydoko への不具合の報告・要望・プルリクエストを歓迎します。

## 不具合の報告

[Issues](https://github.com/monou-jp/pydoko/issues/new/choose) から「不具合の報告」を選んでください。次の情報があると原因をつかみやすくなります。

- OS とその版（例: Windows 11、macOS 15、Ubuntu 24.04）
- 実行したコマンドと、その結果（ユーザー名などは伏せてかまいません）
- `python pydoko.py --json` の結果（同上）

セキュリティに関わる問題は Issue ではなく、[SECURITY.md](SECURITY.md) の方法で連絡してください。

## 開発の方針

- **1ファイル・依存なし**を守ります。`pydoko.py` だけをダウンロードして動くようにしてください。標準ライブラリ以外は使いません。
- **何も変更しない**ツールです。インストールや設定の変更は行わず、コマンドを表示するだけにします。
- 調べる対象のライブラリを **import しません**（ライブラリのコードを動かさないため）。
- 表示する文章は、Python を学び始めた人にも伝わる、やさしい日本語にします。専門用語はなるべく避けます。
- pydoko 自体は Python 3.8 以上で動くようにします。`PROBE`（調べる側の Python で動くコード）は、それより古い Python でもなるべく壊れないようにします。

## 開発の手順

```sh
git clone https://github.com/monou-jp/pydoko
cd pydoko
python -m unittest discover -s tests -v
```

- 変更には、できるだけテスト（`tests/test_pydoko.py`）を加えてください。ネットワークにつながずに動くテストにします。
- `PIP_NAME`（import 名と pip 名の対応）に追加するときは、PyPI に実在し、広く使われているパッケージだけにしてください。
- 画面の例（`docs/img/*.png`）を作り直すときは `scripts/screenshot.py` を使います（Chrome または Edge と Pillow が必要）。ユーザー名などは `--replace` で置き換えてください。
- 目立つ変更は `CHANGELOG.md` に書いてください。

## リリースの手順（メンテナー向け）

1. `pydoko.py` の `__version__` を上げる（`pyproject.toml` はここから読む）
2. `CHANGELOG.md` を更新する
3. `git tag vX.Y.Z` してプッシュし、GitHub でリリースを作る
