# 第2B段階: CPU 側の時間だけを変える比較実験

## 結論の範囲

合成プログラムでは、同じ処理と結果を保ったまま CPU 側の時間を短くすると締め切りに間に合うケースと、転送時間だけで締め切りを超えるケースを区別できた。

ここでの `high` / `low` は、生成ソースを確認できる小さな fixture に対する「指定した CPU 時間モデルで、設定上の締め切り超過を取り除けるか」の応答である。実ゲームの CPU 不足判定、実機オーバークロック、SA-1 有効性を表していない。単独レポートと任意のゲーム用レシピは依然として意味未検証であり、SA-1 はすべて `unknown` とする。

## 変更したモデル

`--experimental-cpu-speed 1|2` は S-CPU の命令・内部サイクルと CPU からのバスアクセスに課される master cycle を変更する。2 を指定すると、その時間が半分になる。CPU が行う ROM/WRAM アクセスの待ち時間も短縮されるため、実現可能な物理的 CPU クロック変更と同義ではない。

GDMA/HDMA が所有するバスアクセスは倍率の対象外にした。転送後の合計時間だけでなく、転送中に MMIO が見る時刻も1xと2xで同じ相対関係を保つことを検査する。PPU/APU の公称クロック・スケジューラ定数や補助チップの時間倍率は変更しない。

実験倍率は reset vector 読取後に設定する。したがって初期 master clock は16で、A/B間の初期状態ハッシュは倍率フィールドの違いにより異なり得る。1xの基準については、保存した第2A段階の実行プログラムと初期状態・フレーム・集計・probe観測が完全に一致することを別に検査した。

## 観測結果

A1 → B2 → A1再実行。各実行は入力なし、power-onから4フレーム。単位はエミュレートされた master cycle。

| 合成処理 | 処理区間 A1 | B2 | A1再実行 | 限定的な応答 |
|---|---:|---:|---:|---|
| 短い CPU ループ | 74,018 | 37,009 | 74,018 | unknown: 元から締め切り内 |
| 長い CPU ループ | 592,018 | 296,009 | 592,018 | high: 同じ結果で締め切り超過が解消 |
| 意図的な2回の VBlank 待ち | 664,396 | 664,322 | 664,396 | unknown: 待ちが同じでもCPU原因の low とはしない |
| 64 KiB GDMA | 524,398 | 524,351 | 524,398 | low: 固定転送時間だけで締め切りを超える |
| HDMA を伴う CPU ループ | 592,048 | 296,009 | 592,048 | unknown: 混合ケースは今回の判定範囲外 |

すべて生成ソースに基づく結果バイトを SHA-256 で照合した。基準Aの再実行はレポート全体が一致した。純粋なCPUループの時間は `74×反復回数+18` とその正確な半分に一致する。これは当該 core の INC/DEX/BNE/LDX の時間から導いた fixture の確認であり、実機の精度校正ではない。

GDMA はどの倍率でも524,304 cycle。初期時刻から最初の設定上の締め切りまでの最大予算306,900 cycleを転送だけで超える。この固定された仕事を残す限り、CPU側の時間をゼロへ近づけても間に合わない。この下限評価から限定的な `low` を出しており、「2倍で変わらなかったから low」という規則にはしていない。

HDMAの比較は処理区間内の値ではなく、同じ4フレームの全体で行い、90 → 90 → 90 cycleだった。処理が早く終わると、その処理区間に重なるHDMA回数は変わり得るためである。

## 失敗側を含む条件

- A/B/A の ROM・レシピ・完了処理数・結果列が一致
- 累積値、区間のCPU/GDMA/HDMA内訳、独立クロックと残差が整合
- nominal VBlank の設定時刻と、固定収録区間のDMA量が一致
- 不完全な処理、観測エラー、異なる結果、非再現、非対応条件は `unknown`
- 第2Aプログラムを参照する場合、参照側の識別情報も検査し、1xの既存観測をそのまま比較

CLIは fast core・自動region・補助チップなし・power-onに限定。movie、state、SRM、patch、自動patch、auto-FastROMや他の診断ノブとは併用しない。明示的な1〜120フレーム、skip=0、ROMに結び付けたwork probeを要求する。

## APU と timing の残る制限

既存GDMAは一括実行され、途中のバス時刻を最終の固定コストへ戻すことがある。既存 Apu.catchUp はその巻き戻し後に時間を再計上し得るため、この実験ではDMA/HDMAが実際のAPUポート `$2140–$217F` を読み書きした収録を、JSONの出力前に拒否する。ミラーと転送方向の両方を対象とし、WRAM内の同じ下位アドレスは誤ってAPUと扱わない。APU自体の修正は行っていない。

命令・DMAの原子的実行、WAI/STPの内部ステップ、イベント配送の遅れは依然としてある。公称PPU/APU時間を変えていないことから、任意の映像・音声が完全一致すると推論してはいけない。予定VBlankと観測された配送時刻は別々に出力する。

SA-1では配置、転送、同期、競合、並列実行の構造も変わる。この実験の `low` も、SA-1 を使った別の処理配置まで否定するものではない。

## 再現

原版へ0001と0002を順に適用した状態で、まず第2Aプログラムを保存する。

```sh
ZIG=/path/to/zig-0.16.0/zig bash /path/to/research/scripts/check-phase2a.sh /path/to/yamabuki
cp /path/to/yamabuki/.research-check/yamabuki-headless /path/to/yamabuki/.research-check/phase2a-reference

git -C /path/to/yamabuki apply --check /path/to/research/patches/0003-cpu-timing-counterfactual.patch
git -C /path/to/yamabuki apply /path/to/research/patches/0003-cpu-timing-counterfactual.patch
ZIG=/path/to/zig-0.16.0/zig bash /path/to/research/scripts/check-phase2b.sh \
  /path/to/yamabuki /path/to/yamabuki/.research-check/phase2a-reference
```

処理は逐次・1コア・nice +10・90秒上限・2 GiB上限。新しいソフトウェアやROMを取得しない。生成ROM・レシピは一時ファイルにし、リポジトリにはソースと数値結果だけを残す。

この段階の検証は合成fixtureに限る。実ゲームの場面・本当の論理更新の区切り・締め切り・代表する結果状態は、別途検証が必要である。
