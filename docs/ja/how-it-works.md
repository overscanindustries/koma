[English](../how-it-works.md)

# 仕組み

以下のアドレスは Ricoh GR DIGITAL 2.40 の実行時アドレスです。詳細な解析資料は [docs/internals/](../internals/README.md) を参照してください。

## ローダーとパッケージ

フラッシュメモリーを書き換えるのはファームウェア更新時のみです。Komaファームウェアは最小限のローダー・SDHC/SDXCドライバー・内部メモリーフォールバックのみを含み、機能本体は起動時にRAMへ読み込まれる単一のパッケージファイル `GRMOD.BIN` として動作します。

## 起動とローダーフック

Monitorブートローダーが本体をRAMへ展開して `0x1c000` へジャンプします（[internals 02](../internals/02-boot-chain-and-monitor.md)）。初期化後の `0x281ee` にある `bl 0x282cc` を未使用領域（`0x57f74..0x580cc`）のローダーへ差し替えています。ローダーは元の `0x282cc` を呼んだ後、`/ATA1/GRMOD.BIN`（SDカード）、見つからなければ `/IROM/GRMOD.BIN`（内部メモリー）の順にパッケージを読み込みます。

パッケージは最大64 KiBで、ヘッダーとチェックサムを検証してからRAMへ展開します。ファイルが無い場合や異常時は純正2.40のまま起動します。`0x281ee` より前のコードは一切変更していないため、純正アップデータは常に動作します。

SDHC/SDXCカードはKomaファームウェアのSD 2.0ドライバーと `widefs` 機能の組み合わせで動作します。ローダー実行時点では大容量カードがまだマウントされていないため、SDHC/SDXCカード使用時は `GRMOD.BIN` を `/IROM` に配置します。

## `GRMOD.BIN` とビルド時検証

パッケージ内のインストーラーは全変更箇所の変更前バイト（before-bytes）を事前検証し、常駐ブロックを `0x3dae00`（16バイトのカナリア付き）へ配置・再配置したうえで、割り込みをマスクして一括適用します。途中失敗時は何も書き込みません。

`koma build`（`tools/koma/linker.py`）は、フラッシュ／調整領域書き込みルーチンへの参照、未宣言の純正設定バイト変更、`0x281ee` 以前で実行されるキャッシュラインへのパッチ、バイト不一致や重複書き込みをビルド時に拒否します。

## 設定保存・画像処理・メニュー・USB

- **設定保存：** 4,096バイトのユーザー設定ブロック（`0x1b000..0x1bfff`）の未使用領域にKoma設定（`0x1b8b0`〜）とルックデータ（`RCP6`、`0x1b900`〜）を保持します。電源オフ時の純正保存ルーチンに任せるため、Komaから直接フラッシュへ書き込むことはありません（[internals 05](../internals/05-settings-and-adjustment-store.md)）。
- **画像処理：** 2パスの現像処理（`0x96436` / `0xafd3e`）をフックしてモノクロカーブ・フィルター・調色やカラーマトリクス・彩度・WB倍率を適用します。`SELECT`・粒状感・周辺減光はJPEG圧縮前のYUVバッファ（`0x117382`）で処理します（[internals 06](../internals/06-image-pipeline-and-color.md)）。
- **メニュー：** タブ表・ヘッダー描画・項目表を差し替え、純正レンダラーとフォントで `SHOOTING`・`CUSTOM`・`SETUP` を構成します（[internals 04](../internals/04-application-architecture.md)）。
- **USB拡張：** `0x1fb400` の未使用コマンドエントリを再利用して `-LVFR`（ライブビュー）、`-KSET`/`-KGET`（RAM設定）、`-KSTA`（状態取得）、`-PEEK`（RAM読み取り）を追加し、リモート操作と2回目接続時のストールを修正しています（[internals 07](../internals/07-usb-protocol.md)、[internals 13](../internals/13-display-live-view-and-usb-streaming.md)）。
- **エミュレーター：** 開発時はUnicornベースのエミュレーター（`tools/koma/emu/`）で `koma selfcheck` と `koma smoke` を実行します（[internals 10](../internals/10-emulator-and-tooling.md)）。
