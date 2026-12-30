[English](../user-guide.md)

# ユーザーガイド

Komaの導入は[インストール](install.md)を参照してください。

## メニュー

写真モードでMENUを押します。タブはSHOOTING、CUSTOM、SETUPの3つです。

| タブ | Komaの項目 |
|---|---|
| SHOOTING | IMAGE CONTROL, AUTO-ISO MAX, MIN. SHUTTER, SNAP FOCUS DIST., FULL PRESS SNAP, LONG EXP. LIMIT |
| CUSTOM | ADJ. LOOK LIST |
| SETUP | HIGHLIGHT ALERT, FOCUS PEAKING, KOMA FEATURES, BACK UP TO SD, KOMA VERSION |

ほかの項目は純正のものです。動画モードでは、SHOOTINGの代わりにMOVIEが表示されます。

Koma 1.0から更新しても、ルックと設定は残ります。ただしSTANDARDはリコーのNORMALそのものになり、編集できる値はありません。

## ルック

### ルックを選ぶ

SHOOTING > IMAGE CONTROLを開きます。UPとDOWNで選び、MENU/OKで適用します。一覧は次のとおりです。

STANDARD, POSITIVE, NEGATIVE, WARM NEG, SLIDE 50, RETRO, BLEACH, MONO, SOFT MONO, MATTE, FINE 100, FILM 400, DENSE, HARD MONO, HICON B&W, NOIR, SHINJUKU, SELECT, CUSTOM 1, CUSTOM 2, CUSTOM 3

### ルックを編集する

ルックの上でRIGHTを押します。UPとDOWNで項目を選び、LEFTとRIGHTで値を変えます。MENU/OKで保存し、そのルックを適用します。シャッターボタンを半押しすると取り消します。

最初の3項目はルックの種類によって変わります。

| ルック | 項目1 | 項目2 | 項目3 |
|---|---|---|---|
| モノクロ | FILTER EFF.：OFF, YELLOW, ORANGE, RED, GREEN | TONING：OFF, SEPIA, SELENIUM, BLUE, GREEN | TONE LEVEL：1〜5 |
| カラー | SATURATION：-3〜+3 | WARMTH：COOL 3〜WARM 3 | TINT：MAG 3〜GREEN 3 |
| SELECT | COLOR：RED, ORANGE, YELLOW, GREEN, BLUE, MAGENTA | RANGE：NARROW, WIDE | SATURATION：-3〜+3 |

TONINGがOFFの間、TONE LEVELは`--`と表示されます。

アスタリスクは、初期値から変わっているルックや項目を示します。その項目を選ぶと、画面の下に初期値が表示されます。

残りの項目は**DETAILS**（RIGHTかMENU/OK）にあります。BACKを選ぶと、編集内容を保ったまま戻ります。

| 項目 | 値 | 効果 |
|---|---|---|
| CONTRAST | -4〜+4 | カーブの傾きを強める |
| KEY | -4〜+4 | 階調全体を明るく、または暗く動かす |
| HIGHLIGHT, SHADOW | -4〜+4 | カーブの肩（ショルダー）と足（トゥ）を動かす |
| SHARPNESS | -2〜+2 | |
| GRAIN, VIGNETTE | OFF, 1, 2, 3 | |
| SAVE TO CUSTOM | CUSTOM 1〜3 | 編集内容をその枠にコピーして適用する。元のルックは変わらない |
| CURVE | R3, STANDARD, HARD, HI-CONT, SOFT MONO, FILM 400, FINE 100, BLEACH | カスタム枠と、Koma 1.0でカーブを変えたルックに表示 |

**RESET TO DEFAULT**は、そのルックを初期値に戻します。RIGHTでYESを選び、MENU/OKを押します。

アプリのルック編集画面にも同じ項目があり、最後に撮った写真でプレビューできます。

<img src="../assets/screens/look-editor.png" alt="アプリのSHINJUKU編集画面と、最後に撮った写真でのプレビュー" width="640">

### カスタム枠

CUSTOM 1、2、3の上でRIGHTを押します。

- COPY FROM：LEFTとRIGHTでルックを選び、MENU/OKを押します。YESを選ぶと、そのルックと編集内容で枠を置き換えます。
- ADJUST：今の内容を編集します。
- RESET TO DEFAULT：枠をMONOに戻します。

### ADJ.ダイヤルのルック

CUSTOMで、ADJ.ダイヤルに画像設定を割り当てます。ダイヤルを回すと、CUSTOM > ADJ. LOOK LISTで選んだルックを順に切り替えます。RIGHTで追加、LEFTで除外、MENU/OKで保存します。初期値はSTANDARD、MONO、HARD MONO、HICON B&W、SHINJUKU、POSITIVE、CUSTOM 1です。

### MY SETTINGS

MY SETTINGSは、ルックもほかの設定と一緒に登録し、呼び出します。あとでルックを編集すると、呼び出したときにも反映されます。

### モノクロのルック

| ルック | 内容 |
|---|---|
| MONO | 深めの中間調、早めに丸めるハイライト。フィルターなし |
| SOFT MONO | GR IIIのソフトモノトーン：低コントラストで持ち上げた階調 |
| HARD MONO | GR IIIのハードモノトーン：非常に高いコントラスト、かすかな青の調色 |
| HICON B&W | GRのハイコントラスト白黒：黒に近いシャドウ、明るい白 |
| SHINJUKU | 硬いコントラスト、つぶれた黒、明るく飛んだ白。赤フィルター、シャープネス+2 |
| FILM 400 | ISO 400フィルムのカーブ、黄フィルター |
| FINE 100 | 微粒子のISO 100フィルムのカーブ |
| DENSE | 長く濃い階調。SOFT MONOより暗く、締まった仕上がり |
| NOIR | ローキー、赤フィルター、深い黒 |
| MATTE | フラット、持ち上げたシャドウ、柔らかい白 |

### カラーのルック

| ルック | 内容 |
|---|---|
| POSITIVE | 明るめ、深いシャドウ。暖色は残し、寒色は抑える |
| NEGATIVE | 柔らかく色あせた調子、持ち上げたシャドウ、控えめな発色 |
| BLEACH | 明るく詰まった中間調、低彩度、ティール寄り、専用カーブ |
| RETRO | 暖かく色あせた低コントラスト、セピア寄り |
| WARM NEG | 暖かいポートレート用ネガ：柔らかいコントラスト、かすかなマゼンタ |
| SLIDE 50 | スライドフィルム：深いコントラスト、非常に高い彩度、やや暖かめ |

### SELECT

1色だけを残し、画面のほかの部分をモノクロにします。COLORで残す色を、RANGEで近い色をどこまで含めるかを、SATURATIONで色の強さを決めます。

<img src="../img/select-real.jpg" alt="純正で撮った画像と、同じ場面をSELECT（COLOR=RED）で撮った画像を並べたもの" width="640">

左：純正。右：COLORをREDにしたSELECT。

### 液晶モニターでのプレビュー

液晶モニターには、ルックの彩度、ティント、フィルター、調色が反映されます。カーブ、暖かさ、粒状感、周辺減光、SELECTで残す色は反映されません。写真にはすべて適用されます。

## フォーカスと露出

| 項目 | 値 | 効果 |
|---|---|---|
| SNAP FOCUS DIST. | 1M, 1.5M, 2M, 2.5M（純正）, 5M, ∞ | スナップフォーカスとFULL PRESS SNAPの距離 |
| FULL PRESS SNAP | OFF, ON | AFのとき、一気に全押しするとピント合わせをせずにスナップ距離で撮影。半押しすればAFが働く |
| AUTO-ISO MAX | DEFAULT, 200, 400, 800, 1600 | フラッシュがオフのときのオートISOの上限 |
| MIN. SHUTTER | DEFAULT, 1/250〜1/2 | フラッシュがオフのとき、シャッターがこれより遅くなる前にISO感度を上げる。AUTO-ISO MAXに達すると、さらに遅くなることがある |
| LONG EXP. LIMIT | 180S（純正）, 240S | 最長の露光時間 |
| HIGHLIGHT ALERT | OFF, ON | ライブビュー、ヒストグラム表示、再生時に、白とびした部分が点滅 |
| FOCUS PEAKING | OFF, RED, YELLOW | ライブビューで輪郭を色付け |

## Komaの機能とバックアップ

- KOMA FEATURES：FULLまたはESSENTIAL。次回の起動から有効です。ESSENTIALでは、メニュー、カード対応、設定の読み込み、ログ、テザー撮影、ライブビューだけが残ります。ほかの項目はFULL ONLYと表示されます。
- BACK UP TO SD：設定をカードの`PARAM.SAV`に書き込み、ファイルを確認します。前のファイルは置き換えられます。
- KOMA VERSION：`2.40K1.1`とビルド番号を表示します。

## 時計

Komaは、電源オフ時にカードの`KOMATIME.TXT`へ時刻を保存します。USB接続中と、バッテリーが少なすぎるときは保存しません。電源オン時に時計が失われていれば、保存した時刻に60分を足して復元します。正確な時刻が重要な場合は、DATE SETTINGSを確認してください。

失われた時計をパソコンから設定するには、`KOMATIME.TXT`に`YYYY-MM-DD HH:MM:SS`を1行書きます。この時刻はそのまま使われます。

## カード上のファイル

| ファイル | 内容 |
|---|---|
| `KOMALOG.TXT` | 起動ログとビルド番号 |
| `KOMATIME.TXT` | 保存した時刻 |
| `KOMABATT.TXT` | バッテリーの測定値。電源オフ時に書き込み |
| `PARAM.CUR` | 現在の設定。起動のたびに書き込み |
| `PARAM.SAV` | BACK UP TO SDのファイル |
| `PARAM.DAT` | 次回の起動時に読み込む設定。カメラが`PARAM.OK`に名前を変えるか、理由を`PARAM.BAD`に書き込む |

## アプリ

SETUP > USB CONNECTIONをORIGINALにし、カメラの電源を入れてからUSBケーブルをつなぎ、`koma`を実行します。

| ページ | 用途 |
|---|---|
| Overview | セットアップの開始、カメラの確認 |
| Shoot | ライブビュー、テザー撮影、インターバル撮影、カメラ操作 |
| Photos | 画像の取り込み、ダウンロード |
| Looks | ルックの選択と編集 |
| Webcam | Webカメラの設定とライブ配信 |
| Settings | カメラメニュー、バックアップと復元、別のカメラへのコピー、Komaの更新、リコーのファームウェアへの復元 |

アプリは、カメラ側がKoma 1.0でも1.1でも使えます。
