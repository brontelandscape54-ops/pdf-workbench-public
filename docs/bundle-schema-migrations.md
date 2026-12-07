# OCR Bundle 保存形式とマイグレーション方針

## 互換性の基準と現行形式（2026-11）

OCR Bundleの `manifest.json` は `format: "pdf-workbench-ocr-bundle"`、
旧形式が `version: 1`、現在の書き出し形式が **`version: 2`** である。
作業再開用の `workspace.json` は `format: "pdf-workbench-workspace"`、
引き続き **`version: 1`** である。
アプリのバージョンや編集UIの変更だけでは、保存形式の番号を上げない。

両JSONは別々にバージョン管理する。manifestはOCR結果の再配置を担い、
workspaceは元PDFパス、現在頁、固定頁、UI設定などを担う。
manifestの座標・出力頁の対応はOCR復元との契約である。

`core/schema_migrations.py` はJSONごとに `SchemaSpec` と
`MIGRATIONS`（旧バージョン番号 → 次への変換関数）を用いる。
読込時にコピーして段階的に変換するため、古いBundleを開いた時点で
ディスク上のJSONを書き換えない。未知の将来バージョン、数字でない
バージョン、変換手順の欠落はエラーとし、推測して読まない。

## Custom splitへの移行と保存形式の変更を区別する

旧Bundleのmanifest v1では `split_mode: "four"`、
`"horizontal_2"`、`"none"`、`"custom"` が既存の有効な表現である。
現在のGUIはCustom splitを用いるが、これは**編集時の読み替え**であり、
manifest v1の定義自体の変更ではない。

`core/custom_presets.py:as_custom_settings` が、
固定分割を元の座標・重なり・OCR順を維持したCustom分割木へ変換する。
`core/workspace.py:settings_from_manifest` はこの変換を経て編集用設定を返す。
一方、OCR復元は保存済みmanifestの `pieces` をそのまま読み取る。
既存Bundleに保存されたOCR出力との対応を読み込み時に書き換えない。

## manifest v1 → v2：OCR用コマの回転情報

2026年11月、Custom領域ごとに `0`、`90`、`180`、`270` 度の回転を指定し、
外部OCR向けに書き出せるようにしたため、manifestのみversion 2へ移行した。
`pieces[]` の各要素に `rotation_degrees`（時計回りの角度）を保存する。
Custom分割木の末端領域にも同フィールドを保存し、作業再開時に回転を復元する。
`workspace.json` 自体の形式変更は不要なのでversion 1のままである。

manifest v1を読み込む場合、`pieces[]` の回転指定が存在しない箇所は
`0` 度として扱う。Custom分割木の旧leafも同様に `0` 度を既定とする。
移行はメモリ上のコピーに対して実行し、元のmanifestを書き換えない。
回転を記録したコマはOCR向けPDFで向きを変え、復元時には記録済みの角度と
所有領域（ownership）の座標変換を使って元の配置へ戻す。
外部OCR側で追加のページ回転、トリミング、順序変更を行うケースは対象外である。

## manifest v2の任意フィールド：分割PDFの同一性

新規書き出しでは `split_pdf` に分割PDFの `filename`（ベース名）、`sha256`、`size_bytes`、`page_count` を記録する。既存のv1・v2にはこのフィールドがなくてもよく、欠落は入力の一致を示すものではない。OCRジョブ側で記録した入力PDFのSHA-256と比較するための情報であり、OCR結果PDFそのものとのハッシュ一致を求めるものではない。復元時にOCR後のページ順を自動検証する機能ではない。

新規書き出しでは元PDFのハッシュとサイズを処理前後に照合し、同梱する場合は原本コピーも照合する。既存Bundleを更新すると分割PDFとmanifestは置き換わる。旧OCR結果の再現に必要な組は更新前に別途保全する。自動世代管理は行わない。

## 今後保存形式を変更するときの手順

1. 実際のディスク上の変更がmanifestとworkspaceのどちらに必要か特定する。
2. 変更が必要な方の `FORMAT_VERSION` または `WORKSPACE_VERSION` を
   1だけ増やし、その形式の `MIGRATIONS[旧番号]` を実装する。
3. マイグレーションは元の辞書を改変せず、次バージョンの辞書を返す。
   復元に必要な情報・OCR順を欠落させない。
4. 移行前後の代表的な実データまたは固定fixtureをテストに残す。
   座標、OCR順、検索可能PDF復元、workspaceの固定頁と設定、
   不正なバージョンと未知の未来バージョンを検証する。
5. 新形式の書き出しと旧形式の読み込みを区別する。
   古いBundleの読み込みだけで元のファイルを上書きしない。
   更新書き出しには明示的な確認を要求し、元Bundleの保全を考慮する。

`version` を増やすだけ、または古い `version` を新しい値に
書き換えるだけではマイグレーションにならない。実際のフィールド変換と
互換性テストが必要である。
