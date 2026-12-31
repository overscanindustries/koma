[English](../host-tools.md)

# ホストツール

`koma` でデスクトップアプリを起動できます（`koma --tray` でトレイ常駐、`koma doctor` でUSB確認）。詳しくは [docs/ja/install.md](install.md#アプリ) を参照してください。

> **USB接続前：** カメラの **SETUP → USB CONNECTION** を **ORIGINAL** にし、**先に電源を入れてから** USBケーブルをつないでください。USB給電には非対応のため、長時間の使用には満充電のDB-60バッテリーまたはAC-4cアダプターを使用してください。

## 開発者向けCLIツール

[ビルド手順](building.md) で作成した仮想環境から実行します。

- **`komabridge`** — KomaアプリとカメラをつなぐローカルHTTPブリッジ（`127.0.0.1:8765`）。[bridge README](../../tools/komaset/bridge/README.md)
  ```sh
  .venv/bin/python tools/komaset/bridge/komabridge.py --real
  .venv/bin/python tools/komaset/bridge/komabridge.py --mock --mock-tether --mock-hw
  ```
- **`komacam`** — ライブビューをMJPEG（`127.0.0.1:8770`）で配信し、OBS Browserソースや `pyvirtualcam` へ出力。[komacam README](../../tools/komacam/README.md)
  ```sh
  .venv/bin/python tools/komacam/komacam.py --spawn real
  ```
- **`komaset`** — 4 KB設定ファイル（`PARAM.CUR` / `PARAM.SAV` / `PARAM.DAT`）のテキスト変換・差分・マージ。[komaset README](../../tools/komaset/README.md)
- **`grdusb`** — ORIGINALモード用の低レベルUSBクライアント。[grdusb README](../../tools/grdusb/README.md)
