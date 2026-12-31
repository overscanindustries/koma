<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/koma-logo-dark.svg">
  <img src="docs/assets/koma-logo-light.svg" alt="Koma" width="320">
</picture>

[English](README.md) · [日本語](README.ja.md)

# Koma

初代**リコー GR DIGITAL（2005年）**向けのカスタムファームウェアとデスクトップアプリです。後継GRの撮影機能、21種類のフィルム調ルック、RAW保存の高速化、大容量SDカード対応、USBテザー撮影とWebカメラ機能をもたらします。

[Koma 1.1をインストール](https://overscanindustries.github.io/koma/) · [ユーザーガイド](docs/ja/user-guide.md) · [変更履歴](docs/ja/changelog.md)

<img src="docs/assets/screens/look-editor.png" alt="SHINJUKUのルック編集画面：プレビューの横にカーブ、コントラスト、フィルター、調色、シャープネス、粒状感の項目" width="800">

## Komaで追加される機能

### 撮影機能

- **スナップフォーカス：** 6段階の距離（`1 m`〜`∞`）。
- **フルプレススナップ：** シャッターを一気に押し込むとAF探索なしでスナップ距離で撮影。半押しでは通常通りAFが動作します。
- **オートISO上限**（`200`〜`1600`）と**低速限界シャッター速度**（`1/250`〜`1/2`）。
- 液晶モニターの**白とび警告**と**フォーカスピーキング**（`RED` / `YELLOW`）。
- 最長240秒の**長時間露光**。
- **整理されたメニュー：** `SHOOTING`、`CUSTOM`、`SETUP` の3タブ構成と高速化されたキー応答。

### 21種類のルック

- **内蔵17種＋カスタム枠3つ＋`STANDARD`：** モノクロ10種、カラー6種、`SELECT`（選んだ1色のみ残し他をモノクロ化）、`STANDARD`、`CUSTOM 1`〜`3`（`SHOOTING → IMAGE CONTROL`）。
- GR III風のハード／ソフトモノトーン、GR DIGITAL IV風のブリーチバイパスを収録。
- **カメラ内ルック編集：** `STANDARD` 以外の全ルックでトーンカーブ、コントラスト、キー、ハイライト、シャドウ、モノクロフィルター、調色、彩度、暖かさ、ティント、シャープネス、粒状感、周辺減光を調整可能。
- **`ADJ.`ダイヤルのルック一覧カスタマイズ**と **`MY SETTINGS`** への保存・呼び出しに対応。

### 2005年ファームウェアの改善

- バッテリーを長く抜いた後でも**日付と時刻を保持**。
- **RAW + JPEG保存を約3倍高速化：** 7〜14秒から2〜4秒へ短縮（DNGファイルはバイト単位で同一）。
- **最大64 GBのSDHC / SDXCカード（FAT32）**に対応（2 GB上限を解消）。

### Komaアプリ

- ライブビュー・インターバル対応の**テザー撮影**。
- OBS Virtual Camera経由の**Webカメラ**。
- カメラからの**写真取り込み**。
- 最後に撮った写真でプレビューしながら**ルックをライブ編集**してカメラへ送信。
- **全設定のバックアップ・復元・別個体へのコピー**（個体別キャリブレーションを保持）。

## 対応機種

> [!WARNING]
> **Ricoh GR、GR II、GR III、GR IV、および GR DIGITAL II〜IV には対応していません。** Komaが動作するのは**2005年の初代 Ricoh GR DIGITAL** のみです。

<img src="docs/assets/gr-digital.jpg" alt="初代リコーGR DIGITALの正面。レンズの横にGR DIGITALのロゴ" width="380">

<sub>Photo: [yoppy](https://commons.wikimedia.org/wiki/File:Ricoh_GR_Digital_-_128675954.jpg), CC BY 2.0</sub>

## インストール

リコー公式の2.40アップデートファイル（[リコーからダウンロード](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)）、カードリーダー、充電済みバッテリー、空の**標準SDカード（2 GB以下）**が必要です。

デスクトップ版 **Chrome** または **Edge** で **[ブラウザー版Koma Setup](https://overscanindustries.github.io/koma/)** を開いてください。ファイルは外部に送信されず、すべてブラウザー内で構築・検証されます。同じページからKomaの削除と純正2.40への復元も行えます。

[`koma-setup.html`](tools/komaset/web/koma-setup.html) をローカルに保存して開くか、下のKomaアプリからセットアップすることもできます。

Koma 1.0からの更新にファームウェアの再書き込みは不要で、ルックと設定もそのまま引き継がれます。[インストール・更新ガイド](docs/ja/install.md) · [制限事項](docs/ja/limitations.md)

> 改造ファームウェアの書き込みにはリスクが伴います。ご自身の責任で行ってください。

## アプリ

デスクトップアプリでは、USB経由のテザー撮影、Webカメラ、写真取り込み、ルック編集が使えます。[pipx](https://pipx.pypa.io)でインストールします。

```sh
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

- **macOS：** 先に `brew install pipx libusb` を実行してください。
- **Linux・Windows：** USB設定が1つ必要です。[docs/ja/install.md](docs/ja/install.md#アプリ) を参照してください。

アプリの起動：

```sh
koma
```

カメラの **SETUP → USB CONNECTION** を **ORIGINAL** に設定し、**先に電源を入れてから** USBケーブルをつないでください。`koma --tray` でメニューバー／システムトレイに常駐し、`koma doctor` でUSB環境を確認できます。

## 画面

| | |
|---|---|
| <img src="docs/assets/screens/looks.png" alt="Looks：最後に撮った写真に21種類のルックを適用した一覧。MONOを選択中" width="400"> | <img src="docs/assets/screens/overview-dark.png" alt="Komaアプリの概要画面：接続中のカメラ、現在のルック（MONO）、ファームウェアとKomaのバージョン、最後に撮った写真" width="400"> |
| 最後に撮った写真でルックを選んでプレビュー。 | 接続中のカメラ、現在のルック、最後の写真を確認。 |
| <img src="docs/assets/screens/shoot.png" alt="Shoot：カメラのライブビュー、露出・ISO・ホワイトバランス、シャッターボタン、このセッションで撮った写真" width="400"> | <img src="docs/assets/screens/photos.png" alt="Photos：日付ごとにまとめたカメラ内の写真とImportボタン" width="400"> |
| ライブビューを見ながらテザー撮影。 | カードから新しい写真を取り込み。 |
| <img src="docs/assets/screens/settings.png" alt="Settings：カメラのメニュー項目、保留中の変更2件、ReviewボタンとApplyボタン" width="400"> | <img src="docs/assets/screens/webcam.png" alt="Webcam：OBS Virtual Cameraとして表示されたカメラの映像と、通話アプリ側の手順" width="400"> |
| カメラ設定の編集とバックアップ。 | カメラをWebカメラとして使用。 |

## なぜ「Koma」か

コマ（*koma*）はフィルムの1コマ、写真の最小単位です。リコーのファームウェアは `f_cur_koma_no`、`f_dcim_new_koma`、`Rec Koma NO` といった内部文字列で写真をコマとして数えています。名前ははじめからそこにありました。

## ドキュメント

[インストール](docs/ja/install.md) · [ユーザーガイド](docs/ja/user-guide.md) · [制限事項](docs/ja/limitations.md) · [ホストツール](docs/ja/host-tools.md) · [仕組み](docs/ja/how-it-works.md) · [ビルド](docs/ja/building.md) · [バージョン](docs/ja/versioning.md) · [内部資料（英語）](docs/internals/README.md) · [変更履歴](docs/ja/changelog.md) · [コントリビューション（英語）](CONTRIBUTING.md)

## ライセンス

Komaのコードとドキュメントは Overscan Industries により [MITライセンス](LICENSE) のもとで公開されています。リコーのファームウェア・アップデートファイル・ソフトウェアはリコーに帰属し、本ライセンスの対象外です。

Komaは独立したプロジェクトであり、リコーとは無関係です。RicohおよびGRはリコーイメージングの商標であり、対応カメラを特定する目的でのみ使用しています。
