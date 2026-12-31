[English](../building.md)

# ビルド

ここでの作業はすべてパソコン上で完結し、カメラ・SDカード・USBには一切触れません。

## 環境構築

- **Python 3.10以降**（3.12推奨）
- **LLVM 20**（パッケージ構築用アセンブラ `llvm-mc`。`$KOMA_LLVM`、Homebrew `llvm@20`、`/usr/lib/llvm-20/bin`、`PATH` の順に検出）
- **`bsdtar`**（リコーの `gr-240.exe` を直接読む場合のみ必要。macOS標準搭載、Linuxは `libarchive-tools`）

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## ファームウェア入力

本リポジトリにはリコーのバイナリは含まれていません。ビルドコマンドは `--firmware PATH` または `KOMA_FIRMWARE=PATH` から手元の2.40ファイル（`qrflect3`、`gr-240.exe`、zip、またはヘッダーを除いた本体）をSHA-256検証のうえで読み込みます（`koma smoke` には完全な `qrflect3` が必要）。

## パッケージとリリースのビルド

`tools/koma/koma` は `.venv` から `python -m koma` を実行します（インストール済みの `koma` アプリとは別です）。

```sh
tools/koma/koma list
tools/koma/koma build --firmware /path/to/qrflect3 --features koma11 -o koma11.grmod
tools/koma/koma inspect koma11.grmod
tools/koma/koma selfcheck koma11.grmod
tools/koma/koma smoke koma11.grmod
```

リリース用デルタとブラウザーインストーラーの再生成：

```sh
KOMA_FIRMWARE=/path/to/qrflect3 tools/koma/koma make-release -o dist-release --modules build
python3 tools/komaset/web/bundle_install.py
```

カメラ向けビルドでは `telemetry.cp15` を有効にしないでください（CP15読み出しで起動時にフリーズします）。パッケージ形式と機能開発の詳細は [仕組み](how-it-works.md) と [tools/koma/README.md](../../tools/koma/README.md) を参照してください。

## テストの実行

```sh
.venv/bin/python tools/check.py test       # 高速オフラインテスト
.venv/bin/python tools/check.py test-all   # 全テスト（Komaユニットテスト・komacam含む）
.venv/bin/python tools/check.py links      # Markdownリンク切れチェック
.venv/bin/python tools/check.py list       # テスト一覧表示
```

デスクトップアプリUI（`tools/komaapp/dist/`）のビルドにはNodeが必要です：`cd tools/komaapp && npm ci && npm run build`。
