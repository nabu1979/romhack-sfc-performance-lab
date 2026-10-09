# 常駐状態・値の引渡しと具体的な配置案

## 結論

Gradius IIIの固定した泡場面では、広い更新処理とOAM作成を同じ側に置き、状態をBW-RAMに保持する案を次の実装候補にできる。ただし**実SA-1有効性はunknown**のまま。ゲームの選択処理をSA-1で実行した時間T、完全なABI、全体の描画・音・入力の同等性はまだ測っていない。

今回分かったのは以下。

- 6フレームの通常1倍観測で、結合した処理を2回完了まで追跡。2回目の入力1,706アドレスのうち、1回目の開始後に外側で書かれ、更新が必要だったものは8バイト。454バイトは先の候補処理が作った値、1,244バイトはそれ以前の状態だった。
- 同じ側で続けることにより、1回目では更新処理からOAMへ渡る146バイトの中間受渡しを省ける。
- 外への出力はOAMだけではない。1回目はCPU消費25、OAM DMA544、palette DMA8、tile DMA56の計633アドレス。2回目は28、544、2、60で計634アドレス。
- 小区間までGDMAを使うと設定費用が大きい。小区間をCPU word copy、大区間をGDMAにした自作の受渡し手順の方が、この形では速かった。
- 連続2ジョブの通知・再受付と、変更したI-RAM値の戻しも合成試験で確認。戻しを故意に省いた場合は誤った出力を検出した。

これは**二つの観測ジョブの常駐仮説と、自作手順の費用**であり、最小入力の証明や、他の場面でも8バイトで足りるという主張ではない。

## 回復・観測器の検証

現在の作業環境に以前のローカルworktree/toolchain/anchorが見つからなかったため、保存済み固定ソース・差分・入力レシピから必要部分を復元した。原因や保存済み成果の喪失は推定しない。

公式Zig 0.16.0の配布物SHA-256を公式indexと照合。Yamabuki固定版と既存0001–0012差分を復元し、元の操作レシピから11個の中間stateを再生成、すべて既存ハッシュに一致した。最終anchorは `6c7f7844db90268c5b2cc22804aa348460bd3d26232b0666fa77e0e35987383d`。この場面には保存済みレシピに記載されたstage-select/無敵設定等の準備履歴があり、自然な無加工プレイとは扱わない。

[0013差分](../patches/0013-private-live-contract-observer.patch)は通常1倍の既存candidate観測に、明示的opt-inのprivate traceを追加する。実際のCPU read結果、write引数、各step直前の全register、DMA開始時のchannel記述子を記録し、観測のための追加bus readは行わない。instruction byte列は収録しない。上限は250,000 steps、600,000 CPU events、128 DMA channel記述子。超過は隠さず記録する。

3フレームは36,009 steps / 39,748 CPU events、6フレームは71,823 / 80,721。どちらもA/off/Aで、trace以外の全report項目と最終serialized machine hashが一致し、A同士はtraceも一致。6フレームのwide/OAM観測もowner/call label以外のstep・register・CPU events・DMAが一致する。合成CPU試験ではNMIあり/なしの完全serialized bytes一致、DMA記述子の順序、$2180を一回だけ読むこと、上限検出を確認した。

生のROM、state、入力movie、trace値、バイナリは非公開ローカル入力として扱い、このrepoには入れていない。ここにあるのは独自コード、設定、集計、ハッシュ、検証結果。

## 所有権と寿命

[6フレーム集計](../results/2026-10-09/sa1-resident/residency-analysis.json)は、同値のwriteも新しいversionとして扱う。CPU readは直前の観測writeへ結び付ける。GDMAは$420Bの実行前記述子をCPU write直後へ挿入し、A-bus sourceの消費を追跡する。現在の入力ではHDMA有効化、$2180アクセス、B→A DMAはなく、DMAを行ったstepと記述子の集合も一致する。未知方向・間接WRAM経路を無言で安全とみなさない。

2回目で外から更新が必要だった範囲は `$7e:0020–0021`、`0028–0029`、`004e–0051`。全8バイトの最後の外部writeはdispatch前にあり、観測上は開始時に更新できる。1回目・2回目とも、結合処理の終了前に外部CPU/DMAがその出力versionを消費する例はなく、終了時にまとめて公開する案と矛盾しなかった。

ただし、初期anchor以前のwriterは不明。初回の状態準備は必要であり、初回の1,506バイトを8バイトに置換できるわけではない。2回目には1回目で入力に現れなかった値もあるため、常駐領域を最初から正しく初期化する前提が必要。最後の3回目は途中で収録終了し、消費されなかった値をdeadと判定していない。

register、stack、ROM table、MMIOはこのWRAM入力数に含まない。両entryでnative mode、M/X=16-bit、D=0、DBR=1を観測。A/X/Y/Pは結果として変化し、snapshotの一致/不一致だけでlive-inやclobber許可を決めない。保守的に全register境界を契約に残す。元のcaller S=$1df2、entry S=$1defで、事前JSLが置いたreturn bytesをSA-1の入力データとしてコピーする案は採らず、別のnative call stackを用意する。対象1回目ではstack-relative addressingやSPの明示的操作を観測しなかったが、他経路まで証明したものではない。

各完了wide処理にはS-CPU `$4202/$4203` → `$4216/$4217` の乗算が10回ある。SA-1の演算器への置換・mode/幅・結果待ち・register復元が別途必要。bsnesのSA-1算術は即時計算のため、文書上の5 SA-1 cycle待ちを守った実装でも実機精度をこのemulatorだけでは保証できない。

## 一つの配置候補

| 用途 | 候補位置 | 条件 |
|---|---|---|
| 通常のgame state | BW-RAM `$40:0000–3fff` に論理WRAM低16KiBを対応付け | 一回限りの正しい初期化。少数の外部更新をdispatch前に反映。範囲は容量案で、最小RAMではない |
| direct page | I-RAM `$0000–00ff` | 256 bytesをBWから準備し、結果をBWへ戻す。S-CPUへは観測した必要範囲だけを公開し、interrupt-ownedなWRAMを丸ごと上書きしない |
| SA-1専用stack | I-RAM `$0100–01ff` | 元S-CPUのreturn stackを共有しない。最大深さとreturn変換を別途検証 |
| sequence mailbox | I-RAM `$02e0–02e3` | 合成2ジョブ試験で使用。S-CPUはWRAMからpollし、mailbox readによるI-RAM競合も計測に入る |
| 選択したhot code | I-RAM `$0400–04ff` の予約領域 | ゲームkernelの移設は次の検証。残りのcodeはROMを基本にする |

具体的な小kernel候補は `$00:ed71–edb4`（68 bytes、二つのentry）。過負荷の1回目では210呼出し・4,053 instructions・121,670 S-CPU MCで、選択処理625,326 MCの約19.5%。2回目の完了jobではこのkernelは実行されず、場面依存である。固定A1予定のままこのkernelを費用ゼロにしても、全更新は509,508 MCで期限332,202 MCを177,306 MC超える。このkernelだけを移す案は当該期限の解決策にはならず、配置・ABI・計算費用を検証する最小単位として使う。

これは**そのまま移せる68 bytesではない**。観測されたindexed direct-page readは `$0986–1107`、DBR=1のindexed absolute readは `$01:020a–076b`。前者の一部はSA-1で未mapping、後者はI-RAMへ別aliasになる。BW-RAMへの明示的再配置、二entryのbranch/return修正、A/X/Y/PとDBRの契約を保つ処理が必要。単にD/DBRを変更して済むとは扱わない。読み出すscratch `$0008–0017` 等はI-RAMに保持できる候補。

## 独自の受渡し測定

公式bsnes pin・設定・資源上限は[前回](BSNES_SA1_COSTS_2026-10-09.md)と同じ。DelayedSync=false、両CPU100%、高速化hack/OpenMP無効。各processは1 core、nice+10、90秒、2GiB以内、GUI・runtime networkなし。

以下の一回型試験はすべて、**2回目で観測した8-byte refresh形状を入力に使う仮説**。出力形状は行ごとに異なる。resident stateは合成値で事前配置し、ゲーム計算・初期配置・再受付・caller保存は含まない。

| 入力/出力の形 | copy方式 | DP往復なし | DP256往復あり |
|---|---|---:|---:|
| job2入力8 / job1出力633 | 全span GDMA | 13,732 | 15,956 |
| job2入力8 / job1出力633 | 小span CPU word、大span GDMA | 8,894 | 11,158 |
| job2入力8 / job2出力634 | 同上 | 8,866 | 11,130 |

同じjob1出力形状でcopy方式を比較できる。job2形状の結果を、job1の変更後の実測と混同しない。[一回型集計](../results/2026-10-09/sa1-resident/resident-job2-hybrid.json)

次に、cold setup後に**実際に連続2ジョブ**を実行した。request/done sequenceを使い、2回目の入力を変更。SA-1側で1 byteを増やし、値とsequenceを別の2 bytesへ出力する小さな依存確認処理を加えた。

| 同じjob2入出力形状を2回使う合成手順 | 第1回 | 第2回 |
|---|---:|---:|
| BWのみ | 8,966 MC | 8,934 MC |
| DP256往復 | 11,182 MC | 11,250 MC |

これは「空計算の純粋H」ではなく、小さい依存確認処理込みのprotocol区間。初回readyまで、caller register/context保存、実ゲーム計算は除外。DPからBWへの戻しを省くnegative controlでは変更値が外へ届かず、期待契約の失敗を検出した。whole-WRAMの非出力領域はmarker1 snapshotと照合し、意図した次ジョブの入力変更以外に変化なし。A/off/Aの全memory dump・serialized stateも一致。[連続試験](../results/2026-10-09/sa1-resident/reusable-handoff.json)

過負荷job1の `T+H ≤ 326,350 MC` と、仮定2×時のH枠13,687 MCは固定A1予定の感度計算である。上の**異なる入力時点/shapeのHをそのまま差し引いてjob1の可否としない**。例えば11,158 MCを同じjob1実装の全追加費用と仮置きすれば残り2,529 MCだが、未計上のABI・演算置換・競合と実際のTがある。実効2×を達成した証拠ではない。

## 検証・残る判定

- 既存Python118 testsがpass。存在しない旧recipe名を参照していた3 subtestsを、実在する同じ意味のrecipe名へ修正。評価条件・recipe内容は変更していない。
- 観測器の合成検証、A/off/A、payload/source/guard、連続sequence、戻し省略negativeを確認。実行資源と失敗履歴も[集計](../results/2026-10-09/sa1-resident/resources.json)に残す。
- 初期のCLI試行は--jsonの値/skip既定値/movie長の不一致で拒否され、結果として採用していない。巨大trace配列のJSON値コピーによるstack faultはslice viewで修正し、再実行で確認。初期合成guardはreset時のstack値を仮定していたため、marker1の実snapshotを全WRAM guardへ用いる方式に直した。資源上限の拡大はしていない。

次の有限な技術単位は上記68-byte kernel。両entry・観測分岐を対象に、元の独自traceから得た入力/出力契約と、明示的なBW/I-RAM再配置後のSA-1実行を比較する。出力RAMだけでなくA/X/Y/P、必要なDBR/stack契約も一致すること、同じ実装の費用と競合、A/off/Aを検査する。不一致や上限超過ならその原因を結果とし、全ゲーム変換へ拡張しない。

それが通っても625,326 MC全体のT、全58更新・別場面、描画/音/入力の同等性は未確定。第1段階の共通基盤については、他の既存対象タイトルで場面/境界を成立させることと、CPU/DMA/意図的待機の既知合成例で誤分類しないことを別に確認する。現在の一場面だけで汎用判定器の完成とはしない。
