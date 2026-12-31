[English](../manual-install.md)

# 手動インストール

ガイド付き手順は [docs/ja/install.md](install.md) を参照してください。ファームウェア2.40の初代GR DIGITAL、リコー2.40ファイル（`qrflect3` または `gr-240.exe`、[リコー公式サイト](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)）、満充電バッテリー、カードリーダー、空の2 GB以下SDカード、[ビルド環境](building.md)が必要です。

| ファイル | SHA-256 |
|---|---|
| `gr-240.exe` | `e9257cbd89cd3f07163ef8700a9143121ecb69ecee94c1c935c7b7486fafa555` |
| `qrflect3` | `de00e03d563fd1bdd0a2a925761b1a029993425049841119e3e83eef990c783b` |

## 1. ファームウェアの構築と書き込み

```sh
tools/koma/koma make-firmware /path/to/qrflect3 -o QRFLECT3
```

`gr-240.exe` を直接読むには `bsdtar` が必要です。

1. `QRFLECT3` を2 GBカードのルートへコピーします（他の更新ファイルや `QRFLECT7` は置かないでください）。
2. モードダイヤルを**動画**にし、**▲ フラッシュ**と **Zoom +** を押しながら **▶ 再生**を約3秒押して液晶を点灯させます。離して約5秒待ち、**右** → **MENU/OK** を押します。
3. 緑ランプ点滅中は触らず電源を切らないでください。
4. 再起動後、サービス画面は `02.40` のままですが、新しく撮った写真のMakerNoteタグは `240K1.0` になります。

## 2. Komaのインストール

```sh
tools/koma/koma make-package /path/to/qrflect3 -o GRMOD.BIN
```

**方法A（2 GB SDカードから起動）：** `GRMOD.BIN` をカードルートへコピーして起動します。

**方法B（内部メモリーへインストール）：**

```sh
tools/koma/koma make-package /path/to/qrflect3 -o KOMAPKG.BIN
tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-install.grmod.delta -o GRMOD.BIN
```

1. 両ファイルを空の2 GBカードのルートへコピーします。
2. 通常通り電源を入れ、60秒以上待ちカードアクセスが止まったら電源を切ります。
3. カードの `IROMINST.TXT` を確認します。`result=installed` または `result=recovered`（`dst_valid=1`、`copy_rc=0`）または `result=same` で末尾が `end=1` なら成功です。
4. `KOMABAK.BIN` をパソコンに保存し、カードから `GRMOD.BIN` が消えていることを確認します。

### 電源が切れた場合の復旧

1. `IROMINST.TXT` と `KOMABAK.BIN` をパソコンへコピーし、カードから `IROMINST.TXT` を削除します。
2. `KOMABAK.BIN` のSHA-256が `dist-release/koma-1.1.0.json` の `previous` と一致すれば残し、そうでなければ削除（または保存済みの正常コピーと置換）します。
3. `KOMAPKG.BIN` を残したままインストーラーを `GRMOD.BIN` として最後にコピーし、手順2〜4を繰り返します（結果は `recovered`）。

| `result=` | 対応 |
|---|---|
| `backup_fail` | カメラ内部は未変更。`KOMABAK.BIN` をカードから退避して再試行。 |
| `unknown_prior` | カメラ内部は未変更。保存済み `KOMABAK.BIN` を追加して再試行、または2 GBカードの `GRMOD.BIN` から起動。 |
| `verify_fail` | 内部コピーが破損。手順を再実行。 |

## 1.0からの更新・削除・純正復元

- **更新：** パッケージの差し替えのみでファームウェア再書き込みは不要です。
- **削除：** SDカード版は `GRMOD.BIN` を削除。内部版はリムーバーを空の `KOMARM.TXT` と共に2 GBカードルートへ置き60秒起動して `result=removed` を確認します。
  ```sh
  tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-remove.grmod.delta -o GRMOD.BIN
  ```
- **純正2.40復元：** 内部コピーを削除してから、未改変の `qrflect3` を `QRFLECT3` として手順1で書き込みます。
