[English](../install.md)

# インストール

カメラにKomaを入れる方法は、[ブラウザー](#ブラウザーで)、[アプリ](#アプリ)、[手動](manual-install.md)の3つです。

用意するもの：

- 充電済みのバッテリーを入れた初代GR DIGITAL（2005年）
- カードリーダーと、カメラでフォーマットした2GB以下の空のSDカード。写真は別のカードに保存してください
- リコーの2.40アップデート[`gr-240.exe`](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/exe/gr-240.exe)（[リコーのGR DIGITALファームウェアのページ](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)から入手）。開かずにそのまま使います。中に入っている`qrflect3`ファイルも使えます

| ファイル | SHA-256 |
|---|---|
| `gr-240.exe` | `e9257cbd89cd3f07163ef8700a9143121ecb69ecee94c1c935c7b7486fafa555` |
| `qrflect3` | `de00e03d563fd1bdd0a2a925761b1a029993425049841119e3e83eef990c783b` |

> 改造ファームウェアを書き込むと、カメラが使えなくなることがあります。アップデート中やインストール中は絶対に電源を切らず、バックアップとセットアップ用のカードは残しておいてください。

## ブラウザーで

パソコンのChromeかEdgeで**[Koma Setup](https://overscanindustries.github.io/koma/)**を開きます。[`koma-setup.html`](../../tools/komaset/web/koma-setup.html)をダウンロードし、ローカルファイルとして開くこともできます。選んだファイルはブラウザーの外に送られません。

### 初めてのインストール

1. **Install Koma**、続いて**Get started**を選びます。カメラのファームウェアバージョンの確認方法が表示されます。
2. カードをバックアップし、リコーの`gr-240.exe`を選びます。セットアップがKomaをビルドし、カードに書き込みます。
3. 表示されたボタンを押して、カメラのアップデートを始めます。約3分かかります。再生画面に戻るまで電源を切らないでください。戻ったら、カードを入れたまま電源を切ります。
4. 普通に電源を入れます。Komaが自動でカメラ本体にインストールされます。完了画面は出ません。1分以上たち、カードへのアクセスが止まってから電源を切ります。
5. カードをパソコンに戻します。セットアップがカメラの記録を確認し、バックアップを保存します。
6. カードを入れずに電源を入れ、SETUP > KOMA VERSIONを確認します。

ファームウェアが2.40より古い場合は、**Earlier than 2.40**を選びます。先にリコーのアップデートを行います。

### Koma 1.0からの更新

**Install Koma**、続いて**I already use Koma**を選び、そのカメラで新しく撮った未編集の写真を選びます。ページにはリコーのコードが含まれていないため、更新でもリコーのファイルが必要です。カメラのファームウェアは書き換えません。ルックと設定はそのまま残ります。

カードの`GRMOD.BIN`でKomaを使っていた場合、カメラ本体のKomaよりカードのほうが優先されます。更新後、カードから削除してください。

### インストール中に電源が切れたら

セットアップ用のカードとファイルをそのまま保管してください。書き込み中は電源を切らないでください。電源が切れたら、カードをパソコンに入れ、**The power went off** または **Finish an interrupted installation** を選びます。記録と、バックアップがあればそのファイルをパソコンに保存します。セットアップが今回のカードと確認できない場合は、元のカードを変更せず、画面の指示に従って別の空のカードを使います。

`KOMABAK.BIN`は書き込みが途中で止まっている場合があります。セットアップが確認したバックアップだけを使ってください。以前のバージョンを起動するには、そのファイルを2GB以下の別の空のカードに`GRMOD.BIN`という名前でコピーします。必要なバックアップがない場合は作業を止め、[手動での復旧方法](manual-install.md)を確認してください。

### 普段使うカード

Komaをカメラ本体に入れると、カードにKomaのファイルは要りません。2GBを超えるカードは、クラスターサイズ16KBか32KBのFAT32にします。4KBと8KBのクラスターはカメラが受け付けません。使えない場合は、バックアップしてからカメラのSETUP > FORMAT [CARD]でフォーマットします。カードの内容は消えます。

### カードに置いたまま使う

**Advanced options**の**Use an SD card**を選びます。この場合、Komaが動くのはそのカードを入れたときだけです。カードは2GB以下に限ります。

### 削除

**Uninstall Koma**を選びます。カメラ本体からKomaを削除し、記録を確認してから、リコーのファームウェア2.40に戻します。

## アプリ

アプリにはPython 3.10以降とlibusbが必要です。`koma`を実行すると`http://localhost:8765/`で開きます。終了するにはCtrl-Cを押します。メニューバーやシステムトレイに常駐させるには`koma --tray`を使います。

トレイアイコンとWebカメラを使う場合は、どのシステムでも次のコマンドでインストールします。

```
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

インストール済みのアプリを更新するには`--force`を付けます。Homebrewで入れた場合は、先に`brew uninstall koma`を実行します。

### macOS

```
brew install pipx libusb
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

### Linux

```
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

libusbはたいてい最初から入っています。`koma doctor`で入っていないと表示されたら、インストールしてください（DebianとUbuntuでは`sudo apt install libusb-1.0-0`）。

`koma --install-udev-rule`を実行して、必要なudevルールをインストールします。管理者パスワードを求められます。手作業でインストールする場合は、次の1行を`/etc/udev/rules.d/70-koma-gr.rules`として保存します。

```
SUBSYSTEM=="usb", ATTR{idVendor}=="05ca", ATTR{idProduct}=="2218", TAG+="uaccess"
```

続けて`sudo udevadm control --reload-rules && sudo udevadm trigger`を実行し、カメラをつなぎ直します。

### Windows

[pipx](https://pipx.pypa.io)をインストールし（`py -m pip install --user pipx`のあと`py -m pipx ensurepath`を実行して、新しいターミナルを開きます）、次を実行します。

```
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

libusbはパッケージに含まれています。

Windowsでは、カメラ用のWinUSBドライバーも必要です。パソコン1台につき1回だけ設定します。

1. カメラのSETUP > USB CONNECTION（USB接続）をORIGINALにします。カメラの電源を入れてから、USBケーブルを差します。
2. [zadig.akeo.ie](https://zadig.akeo.ie)からZadigをダウンロードして実行します。
3. Options > List All Devicesを選び、USB IDが`05CA 2218`のデバイスを選びます（GR DIGITALと表示されるか、名前が空欄のことがあります）。
4. ドライバーをWinUSBにして、Install Driver（またはReplace Driver）をクリックします。
5. `koma doctor`を実行します。`camera driver`の行にWinUSBと表示されるはずです。

元に戻すには、デバイスマネージャーでこのデバイスをアンインストールし、ドライバーを削除するチェックボックスをオンにします。

### 確認

`koma doctor`を実行すると、USBの依存関係とドライバーを確認できます。カメラをつないでおく必要はありません。

### アプリでカメラをセットアップする

アプリを開き、セットアップの指示に従います。Koma 1.0が入っているカメラでは、Settings > Update Komaを開きます。ファームウェアの書き込みは不要です。

<img src="../assets/screens/setup-ricoh-file.png" alt="セットアップのPrepare cardステップ：リコーのファイルを選ぶ画面と、リコーのダウンロードページへのリンク" width="640">

セットアップで求められたら、リコーのファイルを選びます。

<img src="../assets/screens/setup-card.png" alt="セットアップのPrepare cardステップ：カードへの書き込みと読み戻しが終わり、カードの準備ができた状態" width="640">

セットアップはファームウェアをカードに書き込み、読み戻して確認します。

<img src="../assets/screens/setup-buttons.png" alt="セットアップのInstall Komaステップ：カメラ背面の図と、押し続ける3つのボタンの番号" width="640">

カメラで押すボタンを、セットアップがひとつずつ示します。

<img src="../assets/screens/setup-writing.png" alt="セットアップのInstall Komaステップ：カメラがKomaファームウェアを書き込み中。タイマーと、電源を切らないようにという警告" width="640">

ランプが点滅している間は、カメラに触れたり電源を切ったりしないでください。

Komaをセットアップ用のカードに置いたままにするには、**On this card**を選びます。FAT32のSDHC・SDXCカードを含め、ほかのカードでもKomaを使うには、**In the camera**を選びます。どちらの場合も、カメラのアップデーターがセットアップに小容量のカードを必要とします。

<img src="../assets/screens/setup-where.png" alt="セットアップのInstall Komaステップ：Komaの置き場所としてOn this cardかIn the cameraを選ぶ画面" width="640">
