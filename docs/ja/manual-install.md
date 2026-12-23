[English](../manual-install.md)

# 手動インストール

案内に沿ったセットアップは[インストール](install.md)を参照してください。必要なものは、ファームウェア2.40のGR DIGITAL、リコーの2.40アップデートファイル（`qrflect3`または`gr-240.exe`。[リコー](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)から入手。ハッシュ値は[インストール](install.md)に記載）、充電済みのバッテリー、カードリーダー、2GB以下のSDカード、[ビルド](building.md)に書いたツールです。復元用に、リコーのアップデートファイルを手を加えずに保管しておいてください。

## ファームウェアのビルドと書き込み

```sh
tools/koma/koma make-firmware /path/to/qrflect3 -o QRFLECT3
```

`gr-240.exe`を読むには`bsdtar`が必要です。

1. `QRFLECT3`を小容量カードのルートにコピーします。ほかのアップデートファイルは置きません。`QRFLECT7`は絶対にコピーしないでください。
2. モードダイヤルを動画にします。UPとTELEを押したまま、液晶モニターが点灯するまでPLAYを約3秒押し続けます。指を離して約5秒待ち、RIGHT、続いてMENU/OKを押します。
3. ランプが緑に点滅している間は、電源を切らないでください。
4. 再起動後も、サービス画面のバージョン表示は`02.40`のままです。新しく撮った写真のMakerNoteのファームウェアタグは`240K1.0`になります。`exiftool -n -FirmwareVersion R00nnnnn.JPG`で確認します。

## Komaのインストール

リコーのファイルからパッケージを作り直します。リリースには、リコー由来のバイトを含まない`dist-release/koma-1.1.0.grmod.delta`として収録しています。

```sh
tools/koma/koma make-package /path/to/qrflect3 -o GRMOD.BIN
```

[ビルド](building.md)の手順で独自のパッケージを作ることもできます。

**2GB以下のカードで使う場合：** パッケージを`GRMOD.BIN`としてカードのルートにコピーし、電源を入れます。メニューのタブがSHOOTING、CUSTOM、SETUPになります。

**カメラ本体に入れて、どのカードでも使う場合：** インストーラーを使います。空の状態か、以前のKomaのリリースだけを置き換え、一度だけ動きます。

```sh
tools/koma/koma make-package /path/to/qrflect3 -o KOMAPKG.BIN
tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-install.grmod.delta -o GRMOD.BIN
```

1. 2つのファイルを、2GB以下の空のカードのルートにコピーします。
2. 電源を入れます。60秒以上たち、カードへのアクセスが止まってから電源を切ります。途中で電源を切らないでください。新しいコピーを書く前に、古いコピーを削除するためです。
3. カードの`IROMINST.TXT`を読みます。成功していれば、`result=installed`か`result=recovered`で`dst_valid=1`と`copy_rc=0`、または`result=same`で、いずれも最終行が`end=1`です。`unmounted`や`badsrc`は何も書き込まれていないことを、`restored`は以前のコピーに戻ったことを示します。
4. 以前のコピーである`KOMABAK.BIN`をパソコンに保管します。カードから`GRMOD.BIN`が消えていることを確認します。カードにあると、カメラ本体のものより優先されます。

途中で電源が切れた場合は、同じカードでインストールを完了します。

1. `IROMINST.TXT`と`KOMABAK.BIN`をパソコンにコピーし、`IROMINST.TXT`をカードから削除します。残っていると、インストーラーは何もしません。
2. `KOMABAK.BIN`のSHA-256が`dist-release/koma-1.1.0.json`の`previous`にあれば、カードに残します。なければカードから外すか、以前に保存した正しいコピーと置き換えます。
3. `KOMAPKG.BIN`は残します。最後にインストーラーを`GRMOD.BIN`としてコピーし、上の手順2〜4を繰り返します。結果は`recovered`になります。

別のカードを使う場合は、`KOMAPKG.BIN`、正しい`KOMABAK.BIN`、`GRMOD.BIN`の順にコピーします。

| `result=` | 対処 |
|---|---|
| `backup_fail` | カメラ本体は変わっていません。`KOMABAK.BIN`をカードから外して、もう一度行います。 |
| `unknown_prior` | カメラ本体は変わっていません。保存した`KOMABAK.BIN`をカードに加えて、もう一度行います。ない場合は、パッケージを`GRMOD.BIN`として小容量カードに入れ、そこからKomaを起動します。 |
| `verify_fail` | カメラ本体に使えるコピーがありません。もう一度行います。 |

## 更新

Koma 1.0からの更新に必要なのはパッケージだけです。カードの場合は`GRMOD.BIN`を置き換えます。カメラ本体の場合は、インストーラーの手順を繰り返します。ファームウェアの書き込みは不要です。

## 削除と復元

- カードの場合は、`GRMOD.BIN`を削除します。
- カメラ本体の場合は、空の小容量カードに削除用プログラムを`GRMOD.BIN`として置き、その横に`KOMARM.TXT`という名前の空のファイルを置きます。手順2と同じように起動し、`IROMINST.TXT`が`result=removed`と`end=1`になっているか確認します。

  ```sh
  tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-remove.grmod.delta -o GRMOD.BIN
  ```

- リコーのファームウェアに戻すには、先にカメラ本体のKomaを削除し、手を加えていない`qrflect3`を`QRFLECT3`として上の手順で書き込みます。

1.1のインストーラーと削除用プログラムは、カメラで試していません。[制限事項](limitations.md)を参照してください。

## うまくいかないとき

- メニューが変わらない：ファイル名、カードのルートに置いたか、ファームウェアタグを確認します。SDHC・SDXCカードでは、カメラ本体にKomaが必要です。
- カメラが固まった：バッテリーとカードを抜きます。

削除後もKomaの設定はカメラに残りますが、リコーのファームウェアはそれを無視します。
