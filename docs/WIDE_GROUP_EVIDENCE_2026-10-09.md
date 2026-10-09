# 広いゲーム処理範囲と、更新全体の条件付き予算

同じ泡場面の1更新では、広いゲーム処理範囲と、その直後のOAM作成を合わせたCPU時間が約99.1%を占めていました。広い範囲だけを2倍にしても、OAM出力を保ったまま約31.6%短縮するものの、設定期限には間に合いません。

両範囲が実効2倍になり、A1の開始予定と残り時間が変わらないと仮定すると、追加の転送・同期等に使える予算は13,687 master cyclesです。これは次に調べる費用の条件を数値化したもので、両範囲を同時に速めた実リプレイや実SA-1の結果ではありません。広い範囲の必要データ、MMIO依存、配置、起動・同期・共有バス競合の費用は未確認です。

## 観測が停止していた理由を修正

既存レシピの境界は`00829E→00878E→0082A2`です。以前の1倍試行は`return_stack_mismatch`で拒否されました。元のCPU traceとROMの該当箇所から、内部のPHB→PLA→PLA（16-bit）→RTLが戻り先1段を意図的に捨て、外側の呼出元へ戻ることを確認しました。間違った外側境界やSA-1不適合を示す失敗ではありません。

[追加パッチ0010](../patches/0010-validated-nonlocal-returns.patch)では、RTLの現在SPと合う、記録済みのroot/JSLフレームが割込み境界内で一意な場合だけを候補にします。実CPUが戻った後のPCとSPも、そのフレームと一致して初めて観測用stackを縮めます。曖昧なSP、不明なフレーム、不正な戻りPC/SP、割込み境界の横断は失敗のままです。RTS/RTIの厳密な検査は維持します。レポートschemaとゲームROMは変更しません。

pure moduleの21テスト、Consoleの35テストが成功しました。重複して呼ばれる宣言を含むので56種類の固有テストとは数えません。実CPUの合成例はPHB/PLA/PLA/RTLの途中にNMIを入れ、通常1倍の全serialized stateが観測なしと同一、候補2倍では候補時間だけが半減して割込み時間が不変であることを確認しました。異常経路も限定テストで拒否します。実装の別担当による読取レビューに阻害指摘はありません。

## 通常1倍からの比較

新binaryで6フレームを1倍実行すると、既存の候補指定なし通常1倍と、全frame・probe・集計等の列挙項目が一致しました。書込みwatchも全byte一致です。sourceのcollector labelと実験メタデータは異なります。末尾の未完了候補は完了とみなしません。

続く同一3フレーム入力の1倍→広い候補2倍→1倍では、共通する更新4204→4205について次の結果でした。

| 項目 | A1 | B2 | A1反復 |
|---|---:|---:|---:|
| 更新の経過時間 | 631,178 | 431,415 | 631,178 |
| 広い候補のCPU時間 | 399,526 | 199,763 | 399,526 |
| 設定期限までの余裕 | −298,976 | −99,213 | −298,976 |

単位はmaster cyclesです。160バイト管理領域はSHA-256が一致し、WRAM上の544バイトOAM出力は直接再構成して全バイトが一致しました。各watchは2228件で上限未満、当該更新が全544バイトを書き直し、その間のGDMA/HDMAやWRAMポート書込みはありません。A1反復はJSONとwatchのbyte列も同一でした。

これは1更新分のWRAM出力です。PPU OAM・画面pixel・全ゲームstate・全58更新の同等性ではありません。またB2のguard/割込みを新しい命令traceで直接照合していないため、ここで示す超過は設定期限の判定です。候補内の割込み時間が0になっても、割込みが消失したとは主張しません。

## 重ならない2範囲を合わせた条件式

新A1の広い窓と、以前の[OAM候補比較v2](../results/2026-10-08/candidate-clock/comparison-v2.json)の同じ更新を照合しました。絶対開始・終了時刻、frame、結果ハッシュ、期限、区間内の時間差分が一致します。両窓は同じ更新内で重なりません。

- 広い窓のCPU：399,526
- 後続OAMのCPU：225,800
- 合計：625,326 / 更新631,178（約99.1%）
- 残すA1時間：5,852（割込みや窓の外の処理を含む）
- 更新開始から設定期限まで：332,202

選択したCPUだけを実効2倍、追加費用を0と置く固定予定の算術は、625,326 / 2 + 5,852 = 318,515です。したがって追加費用の予算は332,202 − 318,515 = **13,687**です。実際の予定が変わる再生では、割込みや次の開始時刻も変わり得ます。この値を実際の処理落ち回数やSA-1有効性に変換しません。

最初の照合では、累積CPU counterを含むsnapshot全体は一致しませんでした。新しいskip=0記録の最初の部分frameが306,850 CPU cyclesで、旧skip=1記録はこれを除いてcounterをresetしています。新旧のstart/endの差はこの同じ値で、区間差分と絶対時刻は一致します。累積counterを足さず、候補が区間内で所有したCPU時間だけを使います。この不一致の原因と採用条件も証跡に記録しました。

前の576バイト入力・544バイト出力のコピー案はOAM単独の仮定です。より広い処理へそのまま流用できません。この条件を受けて実施した通常1倍のデータ読書き・割込み・MMIO観測は、[データ配置と乗算の制約](CANDIDATE_DATA_CONSTRAINTS_2026-10-09.md)にまとめました。共有メモリへの配置と受渡し方式の成立性は、観測した集合だけでは確定しません。

## 再現と制限

[統合証跡](../results/2026-10-09/wide-group/evidence.json)にA/Bの元JSON、反復・watch・binaryのハッシュ、候補記録、条件式の元値、テストログ、各runの資源記録があります。[manifest](../results/2026-10-09/wide-group/manifest.json)はsource、パッチと成果ファイルを対応付けます。ROM、state、入力movie本体、raw RAM、raw game traceは含めません。

パッチの親sourceは`ba51a1ae7d7d2d11ec3d1d699fa5405543e189f5`、変更後は`cbf24c8290ef1416d63883d559528e3af48d464d`です。親へのapply-checkは成功しました。使用binaryはこのsourceからZig 0.16.0で作り、ハッシュを固定しました。

今後の限定headless buildは**全module Debugを既定**にします。ReleaseFastでは90秒上限に到達し、完成binaryとして使っていません。上限を増やさずDebugへ切り替えると5.327秒、RSS上界208,488 KiBで成功しました。テストと実ゲームrunもCPU 1 core、nice +10、90秒、2 GiB上限を維持しています。

次のコマンドは、patched source checkoutから実行するDebug buildの形です。`ZIG`と`PERF_OPTIONS`は手元の承認済みZig 0.16.0と、`enabled=false; diagnostics=true`を定義した既存のoptionsファイルに置き換え、同じ資源上限を適用してください。

```sh
"$ZIG" build-exe -O Debug --cache-dir .zig-cache --global-cache-dir .zig-global-cache \
  --dep snes_core --dep util -Mroot=src/frontends/headless/main.zig \
  -O Debug --dep perf_options --dep patch_registry.zon --dep fastrom_compat.zon \
  -Msnes_core=src/core/core.zig -O Debug --dep snes_core -Mutil=src/frontends/util.zig \
  -Mperf_options="$PERF_OPTIONS" -Mpatch_registry.zon=patches/registry.zon \
  -Mfastrom_compat.zon=patches/fastrom-compat.zon -femit-bin=yamabuki-headless
```

実SA-1の演算速度、メモリ配置、転送・同期・競合費用は未確認です。CPU時間の分布と仮定の成立条件は示せますが、実SA-1のhigh/low判定はunknownを維持します。
