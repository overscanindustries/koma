<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/koma-logo-dark.svg">
  <img src="docs/assets/koma-logo-light.svg" alt="Koma" width="320">
</picture>

[English](README.md) · [日本語](README.ja.md)

# Koma

Komaは、リコーの初代GR DIGITAL（2005年）に後継のGRが備える撮影機能を加えます。21年間抱えてきた2つの問題を直し、USBでデスクトップアプリとつなぎます。ライブビューを見ながらテザー撮影ができ、次のZoom会議ではWebカメラにもなります。

[Koma 1.1をインストール](https://overscanindustries.github.io/koma/) · [使い方](docs/ja/user-guide.md) · [変更履歴](docs/ja/changelog.md)

<img src="docs/assets/screens/look-editor.png" alt="SHINJUKUのルック編集画面：プレビューの横にカーブ、コントラスト、フィルター、調色、シャープネス、粒状感の項目" width="800">

## できること

### 後継GRの撮影機能

- スナップフォーカスの距離は1m〜無限遠の6段階。
- フルプレススナップ：シャッターボタンを一気に押し込むと、ピントを探さずにスナップ距離で撮影します。
- オートISOの上限と、シャッター速度の低速限界。
- 液晶モニターに白とび警告とフォーカスピーキングを表示。
- 最長240秒の長時間露光。
- メニューはSHOOTING、CUSTOM、SETUPの3つのタブ。Komaの項目が純正の項目と並びます。

### 21種類のルック

- モノクロ10種、カラー6種、STANDARD、SELECT（1色だけ残し、ほかはモノクロ）、カスタム枠3つ。すべてSHOOTING > IMAGE CONTROLから選びます。
- GR IIIのハードモノトーンとソフトモノトーン。GR DIGITAL IVのものをもとに作ったブリーチバイパス。
- STANDARD以外のルックは編集できます。トーンカーブ8種、コントラスト、キー（明るさ）、シャドウ、ハイライト、モノクロ用フィルター、調色、彩度、暖かさ、ティント、シャープネス、粒状感（グレイン）、周辺減光を調整できます。
- ADJ.ダイヤルで切り替えるルックを選べます。
- MY SETTINGSで、ほかの設定と一緒にルックも呼び出せます。

### 2005年のファームウェアの修正

- 日付と時刻を保持します。純正のGR DIGITALはバッテリーを長く抜いておくと日時を忘れますが、Komaが元に戻します。
- RAW＋JPEGの保存が7〜14秒から約2〜4秒になります（カメラ1台での測定値）。
- FAT32でフォーマットしたSDHC・SDXCカードに対応します。
- バッテリーログをカードに記録します。

### Komaアプリ

- ライブビュー付きのテザー撮影。
- OBS Virtual Camera経由のWebカメラ。
- 写真の取り込み。
- 最後に撮った写真でルックを編集し、カメラに送信。
- カメラの全設定のバックアップと復元、別のGR DIGITALへのコピー。

## なぜ「Koma」か

コマは、フィルムの1コマ、つまり1回の露光を指す言葉で、写真の最小単位です。リコーのファームウェアは、`f_cur_koma_no`、`f_dcim_new_koma`、`Rec Koma NO`といった文字列の中で、1枚1枚をコマとして数えています。名前は、はじめからそこにありました。

## 対応機種

**対応機種は2005年の初代リコーGR DIGITALのみです。**

<img src="docs/assets/gr-digital.jpg" alt="初代リコーGR DIGITALの正面。レンズの横にGR DIGITALのロゴ" width="400">

<sub>Photo: [yoppy](https://commons.wikimedia.org/wiki/File:Ricoh_GR_Digital_-_128675954.jpg), CC BY 2.0</sub>

## インストール

リコーの2.40アップデートファイル（[リコーからダウンロード](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)）、カードリーダー、2GB以下のSDカードが必要です。

> 改造ファームウェアを書き込むと、カメラが使えなくなることがあります。

**[ブラウザーでKomaをインストール](https://overscanindustries.github.io/koma/)**：パソコンのChromeかEdgeで開きます。ソフトのインストールは不要で、選んだファイルはブラウザーの外に送られません。Komaの削除とリコーのファームウェアへの復元も、同じページでできます。

ほかの方法：

- [`koma-setup.html`](tools/komaset/web/koma-setup.html)をダウンロードし、ローカルファイルとして開く。
- 下のKomaアプリを使う。セットアップもできます。

1.0からの更新にファームウェアの再書き込みは不要です。[更新手順](docs/ja/install.md) · [制限事項](docs/ja/limitations.md)

## アプリ

アプリを使うと、USB経由のテザー撮影、Webカメラ、写真の取り込み、ルックの編集ができます。[pipx](https://pipx.pypa.io)でインストールします。

```sh
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

macOSでは先に`brew install pipx libusb`を実行します。LinuxとWindowsでは、USBの設定がもう1つ必要です。[インストール](docs/ja/install.md)を参照してください。

```sh
koma
```

カメラのUSB CONNECTION（USB接続）をORIGINALにして電源を入れ、それからUSBケーブルをつなぎます。`koma --tray`でトレイアイコンを常駐させ、`koma doctor`でUSBを確認できます。

## 画面

| | |
|---|---|
| <img src="docs/assets/screens/looks.png" alt="Looks：最後に撮った写真に21種類のルックを適用した一覧。MONOを選択中" width="400"> | <img src="docs/assets/screens/overview-dark.png" alt="Komaアプリの概要画面：接続中のカメラ、現在のルック（MONO）、ファームウェアとKomaのバージョン、最後に撮った写真" width="400"> |
| ルックを選びます。カメラのIMAGE CONTROLに表示されます。 | カメラ、現在のルック、最後に撮った写真を確認します。 |
| <img src="docs/assets/screens/shoot.png" alt="Shoot：カメラのライブビュー、露出・ISO・ホワイトバランス、シャッターボタン、このセッションで撮った写真" width="400"> | <img src="docs/assets/screens/photos.png" alt="Photos：日付ごとにまとめたカメラ内の写真とImportボタン" width="400"> |
| ライブビューでテザー撮影します。 | カードから新しい写真を取り込みます。 |
| <img src="docs/assets/screens/settings.png" alt="Settings：カメラのメニュー項目、保留中の変更2件、ReviewボタンとApplyボタン" width="400"> | <img src="docs/assets/screens/webcam.png" alt="Webcam：OBS Virtual Cameraとして表示されたカメラの映像と、通話アプリ側の手順" width="400"> |
| カメラの設定を変更し、バックアップします。 | カメラをWebカメラとして使います。 |

## ドキュメント

[インストール](docs/ja/install.md) · [ユーザーガイド](docs/ja/user-guide.md) · [制限事項](docs/ja/limitations.md) · [ホストツール](docs/ja/host-tools.md) · [仕組み](docs/ja/how-it-works.md) · [ビルド](docs/ja/building.md) · [バージョン](docs/ja/versioning.md) · [内部資料（英語）](docs/internals/README.md) · [変更履歴](docs/ja/changelog.md) · [コントリビューション（英語）](CONTRIBUTING.md)

## クレジット

リバースエンジニアリングの内容は[仕組み](docs/ja/how-it-works.md)で説明しています。

Komaはリコーとは無関係です。RicohおよびGRはリコーイメージングの商標で、カメラを特定するために使用しています。

## ライセンス

KomaはOverscan Industriesが[MITライセンス](LICENSE)のもとでメンテナンスしています。リコーのファームウェアとソフトウェアはこのライセンスの対象外です。
