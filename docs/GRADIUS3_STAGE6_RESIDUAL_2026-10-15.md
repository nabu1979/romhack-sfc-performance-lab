# Gradius III 第6面: 残る処理落ちの再調査

2026-10-15。本人が追加版を試し、体感の改善が小さいこと、比較相手がVitorVilela7/SA1-Rootであることを確認した後の調査。対象は納品済みOAM＋Stage6 collision FastROM版。新しい高速化ROMは作成・納品していない。

## 結論

改善余地は大きい。現行版は触手冒頭で371/600更新、密集区間で297/600更新にとどまる。OAMのみのSA-1化と当たり判定のFastROM化は、先行版が行う広いゲーム処理のSA-1実行・RAM再配置とは範囲が異なる。

次の有力な対象は、**当たり判定・敵処理を含むゲーム本体dispatchを、常駐する共有RAMと一緒にSA-1へ移す構成**。転送と同期も含めて評価する。触手角度計算やFastROMの局所的な変更を続ける優先度は低い。ただし、以下の予算モデルは実装の速度保証ではない。

## 実測条件と基準の区別

- bsnes固定版 `78474e5d39f58872dc21aca18cf9eb583b147fe7`、CPU/SA-1 100%、accurate PPU/DSP、既存の補助機能無効設定を維持。
- 前回と同じprivate state、B連射、4 options等の準備、無敵維持。各600 video frames。開幕と密集区間のみ。全編、全武器、ボス、実機は対象外。
- 現行ROM SHA256: `913b25be957538689b15475168f68f7547d3a80fce5d02aaec2aa9c504afeaf5`。
- OAM v0.1 SHA256: `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124`。
- S-CPU OAM対照 SHA256: `fb24fa6dc38650e01ea14facde39cb1fd9496264277531864e57183bc2e58f62`。同じSA-1配置・bootでOAM呼出しだけ元S-CPU側に戻した既存builderの対照。**無改造512KiB ROMそのものの測定ではない**。
- 先行SA1-Rootはsource比較だけで、今回そのROMを実行していない。本人が使用した正確な版・Base/Origin等の設定は未同定。

### 600表示フレームの更新回数

| 区間 | S-CPU OAM対照 | OAM v0.1 | 納品済み追加版 | 追加版の処理未完了による更新見送り |
|---|---:|---:|---:|---:|
| 触手冒頭 |279|355|371|229/600 =38.2%|
| 密集区間 |今回未測定|280（前回）|297|303/600 =50.5%|

冒頭の追加版はv0.1比+4.51%、S-CPU対照比+32.97%。この二つの基準を混同しない。過去の泡場面299→350も別の区間・対照であり、今回の数値ではない。

現行版の連続する更新間隔は、冒頭で1/2/3表示フレームが144/223/3回、密集区間で30/230/36回だった。600表示フレームを描けていても、ゲームが600回進んだわけではない。今回の見送りはすべてbusy flag=1で、意図的同期flag=128はゼロ。

固定600フレームでは高速な版ほど先の場面へ進む。この偏りを避ける費用比較は、同じ開始状態からの**同じ更新番号のprefix**で行った。冒頭の3版を最初279更新で揃えると、NMI開始からbusy解除までの平均は対照538,163、v0.1 471,904、追加版448,500 master clocks。OAM平均は180,668→114,376→114,393、collision平均は154,386→154,387→130,946。追加版の利益はcollision側で、OAMの費用はほぼ変わらない。

## 何が時間を使っているか

現行版の各区間の最初280更新。単位はmaster clocks/更新の平均。敵passとcollision passは交互に実行されるため、両方とも全更新数で割った値。

| 区分 | 冒頭 | 密集 |
|---|---:|---:|
| NMI開始からbusy解除まで |448,090|503,030|
| うちゲーム本体dispatch |303,899|321,731|
| ├ collision pass |130,478|158,211|
| └ enemy update pass |52,559|63,915|
| OAM一式（SA-1計算の完了待ち・受渡しを含む） |114,377|124,439|
| ├ 完了ポーリング命令 |58,079|67,860|
| └ DMAを伴う命令区間 |51,309|51,309|
| `$009768`で呼ばれるdecode系処理 |881|27,936|
| NMI前処理 |23,161|23,155|

子行は内数であり、表全体を足し合わせない。instruction別の時計にはDRAM refresh、DMA等の停止時間が含まれる。DMAの開始が次命令まで遅延するbsnes実装のため、OAM側の`$10826C/$1082A3/$108377`を「DMAを伴う命令区間」として集計した。これは純粋なbus転送時間だけの厳密値ではなく、該当3命令自身の微小費用も含む。

OAMは毎回5,664 bytesを送り、578 bytesを回収する（うち34 bytesはCPU copy）。本体はその完了を待つ。SA-1を使っていてもこの受渡しは無料ではない。一方、foregroundの音声worker/no-work pollingには大きなPC回数があるが、更新が終わって次のNMIを待つ時間を含む。単純な全PC回数ランキングを「重いゲーム処理」と見なさない。

1表示フレームの名目予算は約357,368 master clocks。平均だけでなく長い更新が問題で、最初280更新の最大は冒頭754,304、密集862,306。平均費用だけを予算内に下げても滑らかさは保証されない。

## 単独改善の限界と次の設計目標

実測した各更新の費用から、指定区間の費用を差し引いた**反実仮想の予算計算**。エミュレータのCPU速度変更や新しいSA-1 portの実行結果ではない。仕事量・分岐・同期時刻を固定しており、新しい受渡しや競合の費用も加えていない。

| 仮定 | 冒頭280更新の予算超過 | 密集280更新の予算超過 |
|---|---:|---:|
| 実測費用のまま |201|258|
| OAM一式を完全に無料にする |106|117|
| collision passを完全に無料にする |69|130|
| collisionだけ3倍速、追加費用ゼロ |148|229|
| 本体dispatchを3倍速、追加費用ゼロ |0|31|
| 本体dispatchを3倍速、さらにOAM DMA区間を除く |0|0|

最後の行は「この形の予算に入るなら狙う余地がある」という設計目標であり、3倍速の達成やDMA全廃を検証したものではない。特にSA-1のROM/BW-RAM/I-RAM待ち時間、S-CPUとの競合、MMIO callbackと公開順序を実測する必要がある。元の費用で推定したnested NMI数は、各prefixの実観測とすべて一致した（冒頭204回、密集294回）。ただし時計境界や将来の状態変化まで保証しない。

### 推奨する次の有限な実証

1. `$00878E`配下のactive game dispatchを、collision・enemy処理を含む一まとまりとして監査する。状態をSA-1から使える領域に常駐させ、OAMとの間で毎回往復コピーする設計を避ける。
2. S-CPU専用MMIO、hardware multiply、NMI/IRQ consumer、音声・描画データ公開を分ける。SA-1実行へ移すだけで元S-CPUのMMIO命令がそのまま動くと仮定しない。
3. 今回と同じ2状態・同じ更新番号で、受渡し・待機・競合込み費用と更新間隔を比較する。平均短縮だけでなく、3フレーム間隔の消失と1フレーム予算超過の減少を採否基準にする。
4. 状態・ABIを対応する更新境界で照合し、音声転送の非同期差はpayload/完了と時刻を分けて扱う。今回の原ROM・現行版・前回ログは保持する。

これは次の実装案であり、この調査では広いRAM remapやゲーム本体の移植を行っていない。全編QAへ対象を広げる必要もない。

## 先行実装との構造比較

本人が比較先として確認したSA1-Rootの固定commitは`5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe`。`Gradius-III/sa1.asm`ではmain dispatcherと、OAMを含む五つの後続callをSA-1側へ回す構造が確認できる。WRAM参照をBW-RAMへ再配置する仕組みもある。S-CPUの待機とcallbackは残るため、「完全並列だから速い」「待ちがない」と説明しない。

- [dispatch hook](https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L241-L249)
- [五つのcall](https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L540-L545)
- [main dispatcherと例外](https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L732-L749)
- [S-CPU wait/callback](https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L623-L646)

これはsource構造による説明であり、今回の同一場面で先行版と速度比を測ったものではない。先行sourceをコピー・組立・適用・再配布していない。外部閲覧履歴と独自評価の区別は[既存方針](INDEPENDENCE_AND_SCOPE.md)を維持する。

## 観測器・再現・未検証

追加した観測器はROM/CPU速度/入力を変更しない。冒頭現行版、密集現行版、冒頭v0.1について、前回の対応する実行とWRAM、IRAM、画像pixels、serialized stateがすべてbyte一致した。追加の二種類の観測器間でも同じ3組が一致した。OAMのcontext/DMA guard、collisionのMEMSEL/ABI guardは全実行で失敗ゼロ。S-CPU対照との先頭OAM入出力は一致したが、全更新の完全状態同値を今回新たに検証したとは言わない。

- [集計JSON](../results/2026-10-15/gradius3-residual/summary.json)
- [観測器の非干渉照合](../results/2026-10-15/gradius3-residual/observer-equivalence.json)
- [プロファイラ](../experiments/gradius3-sa1-rom/source/stage6-residual-harness.cpp)
- [build](../experiments/gradius3-sa1-rom/tools/build_stage6_residual_harness.py)
- [集計器](../experiments/gradius3-sa1-rom/tools/summarize_stage6_residual.py)

既存の`SFC_BSNES_WORK`、`SFC_KERNEL_WORK`、`SFC_BOUNDARY_WORK`を指定し、前回と同じobject setでbuildする。既存`run_bounded.py`を通して、プロファイラに`ROM manifest IPL 600 output-prefix input-file load-state`を渡す。`SFC_POKES=346=2,350=2`を維持。区間stateは前回の`tentacle-window1.state`と`clone-w2-base.state`。対照は既存`build_rom.py --baseline`でownerの元ROMから生成する。実行は1 CPU affinity/nice10/90秒/2GiB上限。原ROM・生成ROM・state・raw trace・画像・実行binaryは保存先repoに含めない。

新しいプロファイラのcompile/linkと7本のbounded実行が成功した。追加版の広い回帰試験をやり直したという意味ではない。全repoのaggregate suite、実機、先行版実行、新しいresident portは今回未実施。
