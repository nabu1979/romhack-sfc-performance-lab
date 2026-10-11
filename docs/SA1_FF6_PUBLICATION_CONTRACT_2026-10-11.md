# FF6: 五つのpalette仕事とNMIへの結果公開

2026-10-11。[前段の固定commit](https://github.com/nabu1979/romhack-sfc-performance-lab/tree/a30fa975be7a6fe305471a60a9cdec4bd17b8704)から、共通workerを安全に組み込むためのcaller/consumer契約を調べた。将来の改造で選べる処理退避手段、その適用条件を把握する基礎研究である。

## 結論

元のframe-ready gateを保つことが重要だった。自然なpalette計算の途中を検査用に約1frame遅らせても、gate `$17=0` なら本物のNMIは途中のpaletteを転送しなかった。処理完了後に元callerへ戻り、残りの仕事を終えてから公開される。反対に、同じ途中状態で故意に `$17=81` を早立てすると、新旧が混在したpaletteが実際にCGRAMへ転送された。

最終の計算結果が一致するだけでは、表示consumerへ渡す順序の正しさを保証しない。この負対照で、公開順序を壊したときの失敗を検出できた。

本試験は原ゲームの公開契約に対する有限の遅延試験である。SA-1をFF6の実ゲームに差し込んだ試験、全位相・全場面・実機の保証ではない。HiROM boot/aliasやbattery保存のadapterは引き続き別課題とする。

## 五つの自然な仕事を同じcoreで扱う

前段は同じpointer pairの異なるfade段階4入力だった。今回は原本coldboot、無入力520framesから最初2群の10入力を採取した。

| task slot | 出力32B | target32B | 採取fade |
|---|---|---|---|
| 0 | 7E:30C0 | 7E:7BC5 | 31, 30 |
| 2 | 7E:3040 | 7E:7BE5 | 31, 30 |
| 4 | 7E:3060 | 7E:7BE5 | 31, 30 |
| 6 | 7E:30E0 | 7E:7C05 | 31, 30 |
| 8 | 7E:30A0 | 7E:7BA5 | 31, 30 |

共通coreは変更せず、既存の二window profileに、観測された正確なpointer定数を指定した。任意pointerを許すようguardを弱めてはいない。10入力すべて、72B入力/42B出力、CPU/SA-1のABI・実return・順序bus・命令値・合成save検査を通過した。転送込みinterfaceは13,966–14,266 clocks、同じ入力の元CPU oracleは24,094–25,106、約42.0–43.2%短い。この10入力の値を全体のFPSや別場面へ一般化しない。

全155 rootsで5組のpointer順序を確認した。各組31回、31framesに5 jobsずつ。rootがないframeにも別producerがpaletteを更新するため、root数だけで公開の完全性を判定できない。

## callerが所有する公開境界

元の継続は `$7E:7334 → 731E → 74C8 → 50B8`。kernelからreturnした後、task側がcounter/stateを処理し、残りのtaskを実行する。frame待機routineが `$17=81` を公開する。

NMIは選択された32Bだけでなく、palette全512B `$7E:3000–31FF` をDMA0で `$2122` へ転送する。gateはOAM、palette、条件付きVRAM等もまとめて許可するframe-ready byteであり、palette専用のworker mailboxではない。

自然baselineでは150回の公開について、512B連続DMAと値、clearの順序を確認した。合計76,800B。最後の公開1件は観測窓終了時に未消費なのでpendingとして残す。readyが立っている間のpalette書換は0だった。frames498–515には別copy routineによる96B/frameの更新があり、root無し公開を「palette不変」とは扱わない。

最小の将来のadapter契約は次の通り。

1. callerの未公開状態を確かめ、入力をworker専用領域へ渡す。
2. 演算と結果のcopybackを同期的に終えるまで、caller-owned readyを立てない。
3. 元のcaller continuationへ戻す。workerがframe-readyを代わりに公開したり、他taskを飛ばしたりしない。
4. 拒否時の元処理へのfallbackと、consumer deadline/遅延時の挙動を別に規定する。

gate0の間もNMIそのものは動く。frameカウンタ等の副作用があり、他のWRAMまで元runと全部同じになるとは限らない。S-CPUのI flag変更でNMIを隠す方式では検証しない。

## 有限の位相試験

原本ROMは変更せず、エミュレータ内の自然実行からjob6、fade30、9番目のword store直前を選んだ。この時点では前半8wordsだけが完了している。最初のfade31のjobでは前半に実値の変化がないため、混在を検出できるjob6を選んだ。

検査専用の明示modeで、対象WRAM命令byteを1命令の間だけNOPに置き換え、通常のCPU命令処理で実行する。各命令のafter callbackで元byteとPCを戻し、計30,000 NOPだけ遅延させる。CPU/PPU scheduler、NMI vector、interrupt stack/RTI、IRQ/NMI許可状態は元coreのまま。レジスタを戻して不具合を隠さず、各NOPとNMIを挟む区間の不変性をassertする。これは受動観測とは分けた、エミュレータ内の能動的な試験介入である。

| 試験 | 観測結果 |
|---|---|
| 介入なしcontrol | 既存自然10 capturesと一致 |
| 30,000 NOP、gate0維持 | native NMI 1回、途中paletteのDMA0件 |
| 同じ遅延、gate81の故意早期公開 | native NMIが部分更新の512BをCGRAMへ転送 |
| 372frameで故意打切り | challenge未完了・一時byte残存を検出してexit48、成功扱いしない |

有効側の遅延境界は433,588 master clocks、早期公開側は444,332だった。後者には元NMIの転送等が追加される。これは検査介入の時間であり、SA-1費用や許容deadlineではない。

独立checkerは、30,000回の実NOP fetch、native vector read、4-byte interrupt stack、実RTIと復帰先、元kernelの命令列への復帰、32Bの最終計算結果、コード復元を照合する。native interruptのdummy readを実行命令数に数えない。

早期公開ではDMAのsource read `$7E:3000–31FF` の各byteと、直後の `$2122` writeを512対で照合する。消費されたpaletteはphase開始時の混在snapshotと一致し、旧一式とも完成一式とも異なる。最終paletteだけを比較すると見逃す故障を、consumerで検出する。

故意のgate変更は検査介入としてsummary/configに記録し、元ゲームのstoreだったとは記載しない。NMIはそのgateを自然にclearし、繰り返し早立てはしない。短く切ったrunの不完全なstateを、再開用または成功ROMとして出さない。

## 検証範囲と次の条件

- NMIの実行/復帰、途中データ非公開、故意の早期公開検出を、選択した1job/1遅延条件で確認する。
- workerの10入力同値性と、原ゲームの公開位相試験は別実験。両方の成功をもってlive SA-1組込み済みとはしない。
- 原本、元の完成Gradius版、本人のsaveは不変。試験はrun-localの合成VFS saveのみを使う。元ゲームが行う初期化と、隔離workerのsave無アクセスを区別する。
- 今回のconsumer契約はpalette以外のframeデータも含む。異なるproducerや場面ではowner/ready/consumerを改めて追う。
- 複数producerが同じreadyを共有する場合、job単位で勝手にpublishしない、という選別条件を再利用できる。特定gateのアドレスや値はtitle profileに属する。

[独立caller/NMI監査](FF6_JP_CALLER_NMI_PUBLICATION_AUDIT_2026-10-11.md)、[実行・負例・provenance集計](../results/2026-10-11/sa1-ff6-publication/README.md)、[再現手順](../experiments/sa1-profile-runtime/README.md)。ROM、RAM、raw bus、画像、binary、本人saveは公開しない。
