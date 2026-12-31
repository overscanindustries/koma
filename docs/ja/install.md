[English](../install.md)

# インストール

Komaは[ブラウザー](#ブラウザーでインストール推奨)、[デスクトップアプリ](#アプリ)、または[手動手順](manual-install.md)でインストールできます。

## 用意するもの

- **満充電のバッテリー**を入れた初代 **Ricoh GR DIGITAL（2005年）**
- カードリーダーと、カメラでフォーマット済みの空の**標準SDカード（2 GB以下）**1枚（撮影用カードとは分けてください）
- リコー公式の2.40アップデートファイル [`gr-240.exe`](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/exe/gr-240.exe)（[リコー公式サイト](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)）。macOSでも解凍せずそのまま使います。

> [!IMPORTANT]
> ファームウェア更新やインストール中は絶対に電源を切ったり電池蓋を開けたりしないでください。セットアップ用カードとバックアップは保管しておいてください。

## ブラウザーでインストール（推奨）

デスクトップ版 **Chrome** または **Edge** で **[Koma Setup](https://overscanindustries.github.io/koma/)** を開きます（[`koma-setup.html`](../../tools/komaset/web/koma-setup.html) をローカルで開いても同じです）。ファイルは外部に送信されません。

### 初回インストール

1. **Install Koma** → **Get started** を選び、画面の案内に従ってカメラのファームウェアバージョンを確認します。
2. 2 GB以下のカードをカメラでフォーマットし、リコーの `gr-240.exe` を選びます。ブラウザー内でKomaを構築・検証してカードに書き込みます。
3. 画面に表示されるボタン操作でファームウェアを更新します（モードダイヤルを**動画** → **▲ フラッシュ** + **Zoom +** を押しながら **▶ 再生** → **右** → **MENU/OK**）。約3分待ち、再生画面に戻ったらカードを入れたまま電源を切ります。
4. ダイヤルを撮影モードに戻して通常通り電源を入れます。Komaが内部メモリーへインストールされます。完了画面は出ないため、1分以上待ちカードアクセスが止まったら電源を切ります。
5. カードをパソコンに戻すと、Setupが結果を確認してバックアップを保存します。
6. **カードを入れずに**カメラを起動し、**SETUP → KOMA VERSION** が `2.40K1.1` になっていることを確認します。

2.40より古いファームウェアの場合は **Earlier than 2.40** を選んでください。先に純正2.40へ更新します。

### Koma 1.0からの更新

**Install Koma** → **I already use Koma** を選び、カメラで撮った未編集の最新写真を選択します。ファームウェアの再書き込みは行われず、ルックや設定も保持されます。

撮影用カードに古い `GRMOD.BIN` が残っている場合は削除してください（カード側が内部メモリーより優先されます）。

### 日常の撮影カード（SD / SDHC / SDXC）

内部メモリーにインストール済みなら、撮影用カードにKomaファイルは不要です。

- 2 GB超のカードは **FAT32（クラスタサイズ16 KBまたは32 KB）** が必要です（exFATおよび4 KB / 8 KBクラスタは不可）。
- 認識しない場合は内容をバックアップしたうえで、カメラの **SETUP → FORMAT [CARD]** でフォーマットしてください（内部メモリーは選ばないでください）。

### 2 GB SDカードから起動する（詳細設定）

**Advanced options** から **Use an SD card** を選ぶと、その2 GB以下のカードを入れたときだけKomaが起動します。

### インストール中に電源が切れた場合

セットアップ用カードの内容を触らずにパソコンへ戻し、**The power went off** または **Finish an interrupted installation** を選んでください。Setupが検証済みバックアップを保存し、安全に再開します。手動手順は[こちら](manual-install.md#電源が切れた場合の復旧)を参照してください。

### アンインストールと純正2.40への復元

Koma Setupで **Uninstall Koma** を選ぶと、内部メモリーからKomaを削除し、純正2.40ファームウェアへ復元します。

## アプリ

Komaデスクトップアプリには Python 3.10以降と `libusb` が必要です。

```sh
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

更新時は `--force` を付けてください。

- **macOS：** 先に `brew install pipx libusb` を実行します。
- **Linux：** 必要なら `libusb`（Debian / Ubuntu: `sudo apt install libusb-1.0-0`）を入れ、`koma --install-udev-rule` を実行します。
- **Windows：** [pipx](https://pipx.pypa.io) を入れ（`py -m pip install --user pipx && py -m pipx ensurepath`）、カメラを `ORIGINAL` モードで電源オン→USB接続した状態で [Zadig](https://zadig.akeo.ie) を使い、USB ID `05CA 2218` に **WinUSB** ドライバーをインストールします（`libusb` は同梱）。

### 起動とUSB確認

```sh
koma doctor   # USB依存関係とドライバーを確認
koma          # http://localhost:8765/ で起動（Ctrl-Cで終了）
koma --tray   # メニューバー／システムトレイで起動
```

> [!TIP]
> 必ずカメラの **SETUP → USB CONNECTION** を **ORIGINAL** にし、**先に電源を入れてから** USBケーブルをつないでください。

### アプリからのセットアップ

`koma` を開いて案内に従ってください（1.0からの更新は **Settings → Update Koma** からファームウェア再書き込みなしで実行できます）。

| | |
|---|---|
| <img src="../assets/screens/setup-ricoh-file.png" alt="リコー2.40ファイルを選択" width="400"> | <img src="../assets/screens/setup-card.png" alt="カードの書き込みと検証完了" width="400"> |
| リコーの2.40ファイルを選択。 | カードへの書き込みと検証。 |
| <img src="../assets/screens/setup-buttons.png" alt="カメラ背面のボタン操作ガイド" width="400"> | <img src="../assets/screens/setup-writing.png" alt="ファームウェア書き込み中の画面" width="400"> |
| ボタン操作のガイドに従います。 | ランプ点滅中は電源を切らないでください。 |
