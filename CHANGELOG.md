# 変更履歴

形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) にならい、版の付け方は [セマンティック バージョニング](https://semver.org/lang/ja/) に従います。

## [1.1.0] - 2026-12-24

### 追加
- いくつかのライブラリをまとめて調べられるようにした（`pydoko numpy pandas`）
- `--python`: 「今の Python」として調べる Python を指定できるようにした
- `--no-local`: 今のフォルダの venv / .venv / env を調べないようにできる
- 「コマンドの向き先」: `python` / `python3` / `py` / `pip` / `pip3` がどの Python を指すかを表示
- 探す場所を追加: uv、asdf、mise、Miniforge、conda の各環境、有効な仮想環境（`VIRTUAL_ENV` / `CONDA_PREFIX`）、新しい Python インストールマネージャー（`%LOCALAPPDATA%\Python`）、MacPorts
- pip の名前で聞いたとき、入っている pip パッケージから import 名を自動で調べる（例: `python-json-logger` → `pythonjsonlogger`）
- pip に登録されているのに本体がない「壊れたインストール」を検出し、`--force-reinstall` を案内
- 消した Python の pip が PATH に残っている場合を検出
- `python` と打つと今とは別の Python が動く場合、`PYTHONHOME` / `PYTHONPATH` が設定されている場合、有効な仮想環境と今の Python がずれている場合に注意を表示
- Python 3.13 で外された標準ライブラリを追加（`audioop`、`imghdr`、`telnetlib` など）と、代わりのパッケージの案内
- JSON 出力に `modules`・`commands`・`warnings`・各ライブラリの入れ方コマンドを追加（1.0 の項目も残している）
- GitHub Actions による Windows / macOS / Linux でのテスト

### 変更
- 見つけた Python を並列で調べるようにして、速くした
- pip の入れ先を、`pip --version` ではなく pip のファイルに書かれた `#!` から判断するようにした（pip を実行しない・user-site にある pip でも正しく判断）
- 動作に必要な Python を 3.8 以上にした（古い Python も、調べる対象としては一覧に出る）

### 修正
- カレントフォルダに `json.py` などがあると、調べる側の Python で実行されてしまう問題
- pydoko.py と同じフォルダに `queue.py` などがあると、pydoko 自身が横取りされる問題
- Windows で、カレントフォルダの `py.exe` が実行されうる問題（PATH から絶対パスで探すようにした）
- `.bat` の Python（pyenv-win など）にコードをコマンドラインで渡していた問題（標準入力で渡すようにした）
- 今のフォルダの `venv` などが本物の仮想環境（`pyvenv.cfg` がある）か確かめずに実行していた問題
- Microsoft Store 版の本物の Python を「Store を開くだけのもの」と誤判定する問題
- `google.generativeai` のようなドットを含む名前で、親パッケージしか確かめていなかった問題
- Python 3.11 以前で distutils がないときに「3.12 で外された」と表示していた問題
- 壊れた pip の入れ先が `Python ?` と表示される問題
- `FORCE_COLOR` が `--no-color` より優先されていた問題

## [1.0.0] - 2026-12-24

- 最初の公開

[1.1.0]: https://github.com/monou-jp/pydoko/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/monou-jp/pydoko/releases/tag/v1.0.0
