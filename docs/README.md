# 文書索引

[repo入口](../README.md) / [歴史段階](history/RESEARCH_STAGES.md) / [結果](../results/README.md)

## 現在の案内
- [SFCメモリ拡張の方式比較・一般エミュレータ対応](SFC_MEMORY_EXPANSION.md) — 通常SRAM・SA-1 BW-RAM・Super FX、容量と保存互換、実証水準。
- [CURRENT_STATUS.md](CURRENT_STATUS.md)
- [SA1_APPLICABILITY_MATRIX.md](SA1_APPLICABILITY_MATRIX.md)
- [USAGE.md](USAGE.md)
- [REPOSITORY_GUIDE.md](REPOSITORY_GUIDE.md)

## 設計・段階報告
日付付き資料はその時点の測定範囲を保持する。過去の「次の課題」は現在の未完了を意味しない。
- [同じ開始状態からのCPU時間モデル比較](ANCHORED_CPU_MODEL_2026-10-08.md)
- [bsnesで測った転送・同期・競合と、次に検討する配置](BSNES_SA1_COSTS_2026-10-09.md)
- [OAM作成区間だけの2倍モデル：時間短縮はあるが、拒否された処理数は変わらない](CANDIDATE_CLOCK_RESULTS_2026-10-08.md)
- [データ配置と乗算依存から見た候補の制約](CANDIDATE_DATA_CONSTRAINTS_2026-10-09.md)
- [超魔界村 $0379 publication-order addendum](CHOU_PUBLICATION_STATIC_AUDIT_2026-10-11.md)
- [魂斗羅palette候補の到達性追補](CONTRA_DYNAMIC_PALETTE_AUDIT_2026-10-11.md)
- [第1段階の評価と、SA-1効果を判定するための条件](FEASIBILITY_CRITERIA_2026-10-09.md)
- [FF6 JP: caller / NMI publication 境界の独立監査](FF6_JP_CALLER_NMI_PUBLICATION_AUDIT_2026-10-11.md)
- [Gradius III 日本版: 2面泡場面への到達とコード解除](GRADIUS3_BUBBLE_ARRIVAL_2026-10-08.md)
- [Gradius III 2面泡場面: 同じ開始状態での限定CPUモデル比較](GRADIUS3_BUBBLE_CPU_COMPARISON_2026-10-08.md)
- [Gradius III: 既存 SA-1 Root と OAM ROM v0.1 の比較](GRADIUS3_EXISTING_SA1_COMPARISON_2026-10-11.md)
- [Gradius III Japan: probe and busy-guard semantics](GRADIUS3_JP_PROBE_SEMANTICS.md)
- [Gradius III Japan: OAM preparation dependencies](GRADIUS3_OAM_OFFLOAD_DEPENDENCIES.md)
- [Gradius III 日本版 SA-1 OAM ROM v0.1](GRADIUS3_SA1_ROM_2026-10-11.md)
- [実際の更新拒否と、部分加速の限界](GUARD_AND_CANDIDATE_EVIDENCE_2026-10-08.md)
- [Bottleneck evidence, first research iteration](IMPLEMENTATION.md)
- [独自評価の範囲と参照履歴](INDEPENDENCE_AND_SCOPE.md)
- [通常速度での実ゲーム再現チェック](NORMAL_SPEED_REPLAY_2026-10-08.md)
- [条件付きオフロード費用評価](OFFLOAD_COST_ASSESSMENT_2026-10-08.md)
- [第2A段階: 論理処理の観測点](PHASE2A_PROBES.md)
- [第2B段階: CPU 側の時間だけを変える比較実験](PHASE2B_CPU_MODEL.md)
- [実ゲーム入力の受領と次の検証条件](REAL_GAME_INTAKE_2026-10-08.md)
- [Reproduce the bounded checkpoint](REPRODUCE.md)
- [Gradius III 日本版の通常速度ケースを再現する](REPRODUCE_SCENE.md)
- [SA-1 共通契約の拡張：動的メモリ参照と割込み下の結果公開](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)
- [FF6: 五つのpalette仕事とNMIへの結果公開](SA1_FF6_PUBLICATION_CONTRACT_2026-10-11.md)
- [4タイトルで検証した SA-1 共通 runtime と残る境界](SA1_FOUR_TITLE_GENERALIZATION_2026-10-11.md)
- [Finite HiROM-to-SA-1 ROM-layout feasibility audit](SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)
- [Gradius III: 同じkernelの論理結果・呼出し契約・費用](SA1_KERNEL_2026-10-09.md)
- [自然な仕事量から選ぶ SA-1 adapter: FF6 / ロマサガ1](SA1_NATURAL_JOB_ADAPTERS_2026-10-11.md)
- [Gradius III: actual combined partition and resident state](SA1_PARTITION_2026-10-09.md)
- [常駐状態・値の引渡しと具体的な配置案](SA1_RESIDENT_CONTRACT_2026-10-09.md)
- [RS1 scatter job: 共通runtimeの次の適用条件](SA1_SCATTER_JOB_ADAPTER_2026-10-11.md)
- [6タイトル: source mapper・混合幅ABI・保存RAMの境界](SA1_SIX_TITLE_SOURCE_SAVE_CONTRACTS_2026-10-11.md)
- [通常速度の転送費用と、OAM単独候補の条件付き評価](SA1_TRANSFER_COST_2026-10-09.md)
- [Yamabuki source audit for reusable SFC bottleneck research](SOURCE_AUDIT.md)
- [作業に必要だった本人の関与](USER_INVOLVEMENT_2026-10-08.md)
- [広いゲーム処理範囲と、更新全体の条件付き予算](WIDE_GROUP_EVIDENCE_2026-10-09.md)

## 追加の個別改修
- [Gradius III 第6面の残存負荷調査（2026-10-15）](GRADIUS3_STAGE6_RESIDUAL_2026-10-15.md) — 試遊後の絶対更新頻度、CPU・転送・待機の内訳、局所改善の限界と次の有限な実証案。
- [Gradius III 第6面の当たり判定FastROM試用版（2026-10-15）](GRADIUS3_STAGE6_COLLISION_2026-10-15.md) — 限定した触手場面の測定、再現手順、音声転送照合と未検証範囲。6タイトル基礎研究の完了とは別の追加依頼。

## ツール研究と履歴
- [REA/Ghidra等の静的調査](research/RETRO_REVERSE_TOOLS_2026-10-10.md)。後続実測は[実験索引](../experiments/README.md)
- [旧入口の原文・hash](history/README.md)

- [Gradius III 第6面: resident SA-1 dispatchの限定試作](GRADIUS3_STAGE6_RESIDENT_DISPATCH_2026-10-16.md)
