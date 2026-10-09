# 同じ開始状態からのCPU時間モデル比較

Gradius III日本版の既存1面射撃ケースで、1倍→CPU側2倍→1倍を比較した。更新カウンタで対応付けた106処理すべてで、観測対象160バイトの結果ハッシュが一致した。その範囲にあった設定VBlank超過13件は2倍側で全て解消した。

これは、指定した処理とCPU時間モデルに対する改善応答である。ゲーム全体の同等性、実機のCPUクロック変更、SA-1移植効果の証明ではない。出力のCPU原因・SA-1有効性は引き続き `unknown` とし、部分的な観測事実を別の項目で記録する。

## ケースと結果

ROM、開始state、装備、入力は [通常速度のcheckpoint](NORMAL_SPEED_REPLAY_2026-10-08.md) と同じ。1面導入部、通常ショット・ミサイル・4オプション・SHIELD、Bを120フレーム保持する。装備はゲーム内コマンドで用意した。ROMやRAMを外部から書き換えたケースは使用していない。

| 観測 | 1倍 A | CPU側2倍 B | 再度1倍 A |
| --- | ---: | ---: | ---: |
| 完了した処理 | 106 | 119 | 106 |
| 共通106処理の結果ハッシュ一致 | 基準 | 106/106 | 106/106 |
| 共通処理の設定VBlank超過 | 13 | 0 | 13 |
| 共通処理の経過master cycles合計 | 30,385,968 | 15,186,952 | 30,385,968 |
| 全測定区間のGDMA cycles | 1,154,832 | 1,298,200 | 1,154,832 |

経過時間はほぼ半分になった。全測定区間のGDMAは、進んだ処理数が増えたため同じ総量とはならない。対応付けたロジック区間内では両側ともGDMA/HDMAが0だった。共通する106個の映像フレームについて、予定VBlank時刻の相違もなかった。

最初と最後のAレポートはバイト単位で一致した。旧版の通常速度reportとも、状態ハッシュ・clock・区間・結果ダイジェスト等の既存観測が一致した。2倍側だけで完了した末尾13処理と、各runの末尾未完了1処理は明示し、比較対象へ混ぜていない。

## 実装と比較の条件

追加パッチ [0004](../patches/0004-anchored-cpu-counterfactual.patch) は、既存のpower-on限定実験とは別に、検証したmovie anchorからの入口を追加する。状態を読み込んだ後、以下を検査してからCPU倍率を設定する。

- plain cart、fast core、自動region、scanline 0、通常倍率1、剰余0
- movie内のanchor、一定の両コントローラー入力、sidecarなし、合計120フレーム以内
- 明示した介入前state SHA-256、movie/ROM/core/regionの一致
- APUの追従時刻がbus.clockより未来になっていないこと

介入の単体試験では、1倍は保存状態がバイト一致し、2倍は倍率の1バイトだけが変わった。APU/DSP・PPU・IRQの保存された位相を保持し、固定DMAコスト、DMA所有アクセス、周辺機器の公称時計は倍率の対象にしない。DMA/HDMAがAPUポートへアクセスした収録の拒否も維持する。今回のanchorではbus.clockがline_startより42 cycles先行しており、その差を保持した。過去の出力画像や未読音声bufferの保存を主張するものではない。

CPU命令・内部時間に加え、CPUが行うROM/WRAMアクセス待ちも短縮する診断モデルである。CPUによる機器書込みやイベントを観測する命令境界は変わり得る。

処理probeへ、結果範囲内の任意の2バイトを開始・終了時に読む `sequence_u16_offset` を追加した。今回のoffset 8はWRAM `$003A`。このカウンタは受理された更新の開始側で増える。warm-up後の配列番号だけでは別の更新を対応付ける恐れがあるため、実カウンタの連続性・重複・wrap・開始位置を検査する。collector自身はその値の意味を決めない。

開始PC `$829C` と終了PC `$82BA` の意味・限界は前checkpointを引き継ぐ。終了はoverrun guard消去命令の直前であり、NMI全体の終了ではない。160バイトは代表的な状態にすぎず、他のWRAM、描画・音声、ゲームロジック全体が同等であるとは結論しない。

## 再現

1. [通常速度の手順](REPRODUCE_SCENE.md) を0001〜0003までのsourceで行い、開始stateと検証済みmovieを生成する。旧版headless実行ファイルを非公開領域へ保存する。これは後の1倍比較用である。
2. 0004を適用し、同じZig 0.16.0でDebug版を再buildする。既存 `scripts/check-phase2b.sh` を使える。新sourceの識別情報は [UPSTREAM-ANCHORED.json](../metadata/upstream/UPSTREAM-ANCHORED.json) を参照。
3. 新しい比較器を1回実行する。以下の `OLD_HEADLESS` は手順1の旧版、`NEW_HEADLESS` は0004適用版、`PRIVATE_RUN/checked` は前手順の結果を指す。

```bash
python3 "$LAB_ROOT/tools/check_anchored_cpu_counterfactual.py" \
  --headless "$NEW_HEADLESS" --reference-headless "$OLD_HEADLESS" \
  --rom "$PRIVATE_RUN/gradius3-jp.sfc" \
  --movie "$PRIVATE_RUN/checked/private-inputs/verify.ymv" \
  --probe "$LAB_ROOT/recipes/gradius3-jp-nmi-tail-sequence-probe.json" \
  --expected-state-sha256 6afaa658218ceb9088a17070a4857cef3399cace95726f325767256bebb0c85f \
  --output-dir "$PRIVATE_RUN/anchored-comparison"
```

出力先は未使用のディレクトリにする。比較器は入力を固定して逐次実行し、各processを1コア・低優先度・90秒・2 GiB以内に制限する。ROM、anchor入りmovie、実行ファイル、stderrは非公開領域へ保管する。`result.json` と各runの数値reportはパスを含まないが、共有前に内容を確認する。passは定義した比較条件の成立を表し、160バイトの一致を全ゲームの同等性へ昇格させない。

## 検証と保存した根拠

観測器9件、入口・状態検査7件、比較器20件が成功。既存5組のA/B/A、14不正条件、31拒否条件もそのまま成功した。通常速度1倍の互換性、state適用順、APU/DMA時計、カウンタ対応と実結果を独立に読み取りレビューし、この診断範囲の阻害事項は残らなかった。

実ゲーム試行は参照runを含め4process、計15.5秒、最大約218 MiB。各processは約3.4〜4.0秒だった。

- [比較結果](../results/2026-10-08/anchored-cpu/comparison.json)
- [A1](../results/2026-10-08/anchored-cpu/A1.json)・[B2](../results/2026-10-08/anchored-cpu/B2.json)・[A1再試行](../results/2026-10-08/anchored-cpu/A1-repeat.json)・[旧版通常参照](../results/2026-10-08/anchored-cpu/ordinary-reference.json)
- [固定source・patch・検証概要](../metadata/upstream/UPSTREAM-ANCHORED.json)・[資源記録](../results/2026-10-08/anchored-cpu/resources.json)
- [比較器](../tools/check_anchored_cpu_counterfactual.py)・[異常系試験](../tools/test_check_anchored_cpu_counterfactual.py)

2面の泡密集場面は今回の比較対象に含めない。次に判定を強めるには、この1面でゲーム上重要な結果の一致を広げるか、既存コードを到達補助に使い、解除後の通常状態を確認した泡場面を別ケースとして作る。SA-1へ移す処理と転送・同期費用はさらに別の検証である。

追記: この1面記録の後、同じ実装で2面泡場面を比較した。[別ケースの結果](GRADIUS3_BUBBLE_CPU_COMPARISON_2026-10-08.md)を参照。
