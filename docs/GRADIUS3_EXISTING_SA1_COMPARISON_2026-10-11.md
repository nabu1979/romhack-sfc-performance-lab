# Gradius III: 既存 SA-1 Root と OAM ROM v0.1 の比較

調査日: 2026-10-11 UTC。ソースと公式資料の読取比較。既存パッチのダウンロード・適用・実行、別のゲーム ROM の取得は行っていない。

## 結論

既存の **Vitor Vilela / SA1-Root は、ゲームの広い処理を SA-1 に移す成熟した移植**。今回の **OAM ROM v0.1 は、共通の OAM 生成だけを実ゲームへ接続した、小さい移植と検証基盤**である。移植範囲と公表された互換性実績では既存版が先行している。今回の +17.1% は、その既存版に対する成績ではない。

両者が対象とする日本版の元 ROM ハッシュは完全一致する。既存版には今回と同じ OAM routine も含まれるが、RAM の置き場所と移す処理量が大きく違う。したがって、既存版を「今回と同じ処理の別実装」と見るのも、今回を「既存版と同等の全体移植」と見るのも正確ではない。

今回の独自の到達点は、特定 ROM に対する限定 relocation、実入力を毎回渡す ABI、same-input oracle、DMA/HDMA と観測器の検査、同一カート構成の対照によって、局所移植の正しさと効果を切り分けたこと。SA-1 化自体の新規性、全ゲームの処理落ち解消、汎用自動移植は主張しない。[今回の実測報告][our-report]

## 1. 比較対象を固定する

| 項目 | 既存 SA-1 Root | 今回 OAM ROM v0.1 |
| --- | --- | --- |
| 正本 | `VitorVilela7/SA1-Root` | `nabu1979/romhack-sfc-performance-lab` |
| 読取 commit | `5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe` | `9ebc465d2b5fc8f4fd4ec0cf3df22cd844fb6489` |
| ゲーム版 | Gradius III v1.7、2022-09-19 | OAM ROM v0.1、2026-10-11 |
| 配布全体の版 | SA1-Root bundle v1.9、2026-10-01。Gradius の版とは別 | 今回の実装・実測 checkpoint |
| 対応地域 | 日本版・米国版を公式に列挙 | 指定ハッシュの日本版のみ |
| 日本版 source SHA-256 | `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043` | 左と同一 |
| 日本版 source CRC32 | `BCA9AB02` を公式掲載 | 同一 SHA-256 の headerless 524,288-byte source |
| 生成 ROM 容量 | この比較では未生成・未計測 | 1,048,576 bytes、1 MiB |
| 生成 ROM SHA-256 | Base 日本版は公式掲載 `a844154bd3887386779e8b796ea9c4fe41715bc03b19c2deb9b6d1f3ad642540`。今回は照合していない | `d3be649c1e26c62cab0f3091dfa80cb7107169646526df3c3bbfd55183b9e124` |

日本版の細かな revision 名を推測せず、上のハッシュで指定する。既存の `sa1.asm` 冒頭コメントは USA 向け表記だが、公式 README と配布物は JPN/USA を区別している。ソース読取だけで日本版パッチの再現ビルドまで済んだとは扱わない。[既存 README][up-readme] [bundle v1.9][release19]

固定 commit での直近変更は Asar 1.9 の非推奨記法への対応であり、Gradius v1.7 を新しいゲーム版番号へ更新したものではない。[2026-10-07 commit][up-commit]

## 2. どの処理を移しているか

### 既存版

`sa1.asm` の `$00:829E` hook は `$00:878E` を S-CPU に残し、その後の処理列を SA-1 へ渡す。`sa1_code` には次の入口が並ぶ。

- `$00:8EF1`: 今回も対象にした OAM 生成
- `$00:9D7E`
- `$00:9768`
- `$00:9F19`
- `$00:9265`

このほかロード処理、RAM 初期化、一部のゲーム状態 dispatch も SA-1 側へ寄せる hook があり、S-CPU 専用処理へ戻す callback が各所に置かれている。OAM だけの置換ではない。ただし今回の比較では各入口以下の全 call graph を再監査していないため、「敵・弾を含む全 routine が例外なく SA-1」という網羅的主張は避ける。[主 hook][up-hook] [SA-1 呼出し列][up-chain] [ロード・callback hook][up-callback-hooks]

### 今回

元 ROM の `$00:8EF1–9196`、678 bytes の OAM 生成全体だけを、SA-1 I-RAM の `$0400–06A5` に置く。元の共通 caller `$00:82A2` を置換し、毎回の実 WRAM を渡す。314 instruction sites と M/X 状態を静的確認し、元 routine から変更するのは限定した relocation の28 bytes。

敵・弾のゲームロジック、OAM 後の処理、PPU/APU、controller、NMI と busy flag は S-CPU に残る。「泡専用パッチ」ではなく共通 OAM 経路の変更だが、「全場面で検証済み」とは異なる。[今回の builder][our-builder] [実装範囲][our-report]

## 3. メモリと CPU の役割

| 項目 | 既存 SA-1 Root | 今回 OAM ROM v0.1 |
| --- | --- | --- |
| ゲーム RAM の基本方針 | ゲーム側 RAM 参照を広く BW-RAM へ変更 | S-CPU WRAM を正本に維持し、OAM の入出力だけコピー |
| low RAM / direct page | `$0000–1FFF` → `$6000–7FFF` | OAM 実行時の direct page を `$6000` に変更 |
| long RAM | `$7E:0000–7F:FFFF` → `$40:0000–41:FFFF` | OAM の必要範囲だけ bank `$40` に置く |
| 間接参照 | データ内の bank `$7E/$7F` 等を実行時にも変換。静的 remap ファイル8種を併用 | 対象 routine の内部 call/jump と限定した data operand を変換 |
| BW-RAM | ゲームが128 KiBを必要とする構成 | header は同じく128 KiBを宣言するが、OAM 契約で使うデータ範囲は限定 |
| SA-1 実行 code | 元の ROM routine を remap して実行 | 678-byte OAM と95-byte workerを I-RAM へ配置 |
| CPU間の引渡し | 主状態は共有 BW-RAM に常駐。I-RAM mailboxで呼出しとcallback | 入力5,664 bytes、出力578 bytesを毎call転送 |
| S-CPU待機 | WRAM `$1D00` のループで完了またはcallbackを待つ | SA-1完了フラグをpollして待つ |

既存版も主経路では S-CPU が待つ。チップ一般の「2 CPU が並行動作できる」「最大5倍」という説明を、Gradius のこの実装で常時達成した実測倍率と解釈しない。大きな相違は、同時実行の有無より、**共有 RAM を中心に広い処理をまとめるか、局所処理の前後にコピー費用を払うか**である。[既存メモリ仕様][up-readme] [既存待機コード][up-wait] [今回の転送コード][our-builder]

これは構造からの評価であり、既存版の正確な総cycle数や今回に対する速度比を測った結論ではない。

## 4. DMA・PPU/APU・同期

既存版は SA-1 が直接扱えない PPU/APU/DMA の処理を S-CPU callback へ戻す。mailbox `$3000` は job/完了と callback 要求に使い、`$3002` に実行先、`$3012` に direct page を渡す。S-CPU が callback を終えるまで SA-1 が待ち、その後 SA-1 を再開する。元 DMA のデータbankを `$40` へ変える箇所、HDMA の direct-page補正、VRAM clear の S-CPU DMA がソースにある。[callback実装][up-callback] [待機と復帰][up-wait] [bank/DMA remap][up-dma]

今回の DMA0 は主に `$2180` WRAM port を介した WRAM ↔ BW-RAM の搬送に使う。SA-1 は PPU/APU へ触らず、完了を SA-1 のフラグで通知する。S-CPU は `$2300` をpollし、出力を戻し、DMA0の7 register bytesと呼出しABIを復元する。最終泡窓の350呼出しでは、S/D/DBR/E と DMA0 復元差、OAM中の HDMA 有効 instruction 数は0だった。ただし不可読な WRAM port 内部addressの全場面安全性は未証明である。[今回 builder][our-builder] [live guard と限界][our-report]

既存版の方式は広い I/O 接点への対処実績がある。一方、今回の小さい境界には、同じ入力の出力を元 routine と直接照合しやすい利点がある。互換性の優劣をこの設計だけで証明することはできない。

## 5. 性能根拠を混ぜない

### 既存版について確認できたこと

公式説明は大部分の slowdown と loading の改善。Gradius README は実機の sd2snes/SA-1 cart と Snes9x、bsnes/higan/ares を対応先として挙げる。これは作者側の公表情報であり、今回の比較で再実測した結果ではない。今回と同じ泡 anchor、入力、無敵維持条件、600 video frames、busy集計による公開値は、確認した資料にはなかった。[既存 README][up-readme]

### 今回の測定で分かったこと

泡を維持する同一開始stateの600 video framesで、受理したゲーム更新は299→350、**+17.1%**。busy拒否は301→250、**16.9%減**。対照は元 LoROM 自体ではなく、今回と同じ SA-1 hardware/bootstrap/interface で OAM 呼出しだけ S-CPU に戻した ROM。両者に同じ無敵RAM設定をharnessから与えた。[今回実測][our-report]

メニューの OAM 区間合計は45.5%減ったが、更新件数は双方同じだった。軽いboot区間は転送固定費で遅くなった。候補の泡窓にも250回のbusy拒否が残る。これらは「OAMだけでは残る負荷が大きい」「処理費削減と画面上の改善率は一致しない」ことを示す。[今回実測][our-report]

以前の独立性記録にある OAM 候補の「58→58」は、固定58更新に対する診断用CPU時計モデルの別実験である。今回の +17.1% は通常起動から新たに準備した600-video-frame泡窓の実 SA-1 実行であり、同じ58jobの再測定ではない。

したがって現時点では「既存の何%」「何倍差」「既存に勝った／同等」とは言えない。移植範囲の広さと公表された実機実績で既存版が先行する、という比較と、実測速度の順位は区別する。

## 6. 速度調整と互換性の歴史

### Base と Origin を分ける

既存 Base は処理落ち低減により実時間あたりのゲーム進行が速くなり、難しくなる。Origin は GuyPerfect の `spdwn` を追加し、対象ボスなどの挙動速度を調整する別バリエーション。

コードでは対象 entity の既存偶数frame処理から1/4を間引くほか、移動vectorを概ね75%へ調整している。最終面の特定区間では通常敵弾の速度も下げる。一律に SA-1 clock を75%へ落とす方式ではなく、全ボスが対象でもない。[Origin の処理][up-origin]

今回 v0.1 にこうしたゲームバランス調整はない。処理落ちが減れば元のlogicの更新回数が増え、体感速度や難易度が変わり得る。比較実験では Base を主対照にし、Origin は「遊びやすさの調整」として別枠にするのが適切。

### 既存版で修正済みとされるもの

- v1.2: 武器選択画面のcrash
- v1.3: 動的なgraphics切替、主にbossでの問題
- v1.4: ending cutsceneのcrash
- v1.5: stage終了後のdissolve effectの描画とslowdown
- v1.7: I-RAM書込み許可より先に stack を使い、DBRが不定になる起動問題

前4件は [changes.txt][up-changes]、最後は [bundle v1.8の説明][release18] と [実際のboot順序][up-boot] による。今回も「I-RAMへstackを書いてから許可する」順序を避けているが、それだけで実機互換性を保証しない。

### 未解決issueは最新コメントまで読む

- Canoe のsuspend/save-state復帰後の描画崩れは [issue #1][issue1] に報告がある。作者は128 KiB BW-RAM等のstate保存不足を疑っている。これは原因の確定や、現在の全環境への一般化ではない。
- [issue #34][issue34] は最初「sd2snes firmware 1.11.1/1.11.2で起動しない」と報告されたが、2026-10-09の報告者の追記では別の本体で同じROMが動き、元本体の電源系を疑う方向へ変わっている。firmware回帰が確認された事実として引用しない。
- [issue #23][issue23] も特定カートでの不具合報告と、別のFXPAK Proでは動作したという追記がある。open状態だけで一般的な非互換性と断定しない。

今回側は固定bsnes一系統でのcold boot、menu、stage1/2、泡、破壊後復帰などを実測した段階。全ステージ・全ボス・実機・別coreは未確認であり、既存の長年の互換性実績と同列の保証にはしない。[今回の限界][our-report]

## 7. 再利用許諾と独自成果

調査した固定treeに `LICENSE` / `COPYING` ファイルはなく、GitHub APIのlicense欄も `null`。root/Gradius README、main assembly、Origin assembly、8つのremap sourceにも明示的な再利用licenseを見つけなかった。公開されて読めることだけで、今回のGPL-3.0-onlyソースへ自由に転載・改変・再配布できると判断しない。ソース転用を進める場合は、作者からの明示許諾または適用licenseを別途確認する。これは確認結果と作業上の留保であり、個別の法的結論ではない。[固定tree][up-tree] [GitHubのlicense案内][github-license]

今回builderのGPL表示は今回のコードに関するもので、SA1-Rootや原ゲームの権利を変更するものではない。技術比較は独自に記述し、既存source本体やゲームROMを今回repoへ取り込まない。

独立性には既知の閲覧履歴がある。研究全体では2026-10-08に既存 `sa1.asm` / remap 等を読んでおり、その履歴は記録済み。今回ROM実装担当は、その既存portコードを閲覧・コピーして実装したものではないと報告している。したがって「研究全体が完全盲検」「既存sourceを誰も一切読んでいない」とは書かない。**今回完成ROMと実測のhash/commitを固定し、その後の比較として既存の構造・成熟度を評価した**と区別する。[参照履歴][our-independence]

固定commitの参照履歴文書末尾に残る「SA-1へ移した実行は未測定」は初期段階の記述であり、今回v0.1の最新到達点を表すものではない。最新実測は [今回報告][our-report] を参照する。

今回から再利用できる中心は「既存版を再発明した」ことではなく、hash指定、CFG/MX監査、live入出力契約、ABI、same-input照合、同一layout対照、DMA/HDMA所有権確認、観測器noninterference、negative controlの工程である。他タイトルでは境界とメモリ契約を改めて導く必要がある。

## 8. 次の比較実験案（未実施）

1. 本人提供の同一hashの元ROMから、既存Base日本版を独立した出力先へ生成し、公式出力hashを確認する。今回候補・対照・元ROMは変更しない。
2. 同一のbsnes revision、100% clock、accurate PPU/DSP、FastMath/DelayedSync/Hotfixes無効で、各ROMを別々にcold bootする。
3. 既存版のRAMはremap済みなので、今回のserialized stateをそのまま移植しない。入力再生と各版のRAM対応を確認して、同じstage・装備・敵配置・乱数状態などの意味的開始条件を作る。
4. 通常プレイと泡維持条件を分け、video frame、受理update、busy拒否、意図的wait、各routine/転送/callback費用を測る。ゲーム更新回数が違う終端画面の全面一致を必須条件にしない。
5. 可能な範囲で同一のjob入力を各メモリ配置へ写し、OAM出力とregister状態も別に照合する。性能比較と意味的同等性を分ける。
6. 初期メニュー、泡、boss、stage遷移、ending、復帰・save stateを回帰確認の候補にする。全場面網羅を条件にはせず、比較目的に必要な代表条件を選ぶ。Origin はBaseとは別に体感速度と挙動変更を評価する。

これは次段階の設計案である。この文書の比較範囲に、既存パッチ適用や実行の実績は含まれない。

[our-report]: https://github.com/nabu1979/romhack-sfc-performance-lab/blob/9ebc465d2b5fc8f4fd4ec0cf3df22cd844fb6489/docs/GRADIUS3_SA1_ROM_2026-10-11.md
[our-builder]: https://github.com/nabu1979/romhack-sfc-performance-lab/blob/9ebc465d2b5fc8f4fd4ec0cf3df22cd844fb6489/experiments/gradius3-sa1-rom/tools/build_rom.py
[our-independence]: https://github.com/nabu1979/romhack-sfc-performance-lab/blob/9ebc465d2b5fc8f4fd4ec0cf3df22cd844fb6489/docs/INDEPENDENCE_AND_SCOPE.md
[up-readme]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/README.md
[up-tree]: https://github.com/VitorVilela7/SA1-Root/tree/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe
[up-commit]: https://github.com/VitorVilela7/SA1-Root/commit/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe
[up-hook]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L235-L249
[up-chain]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L540-L545
[up-callback-hooks]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L365-L469
[up-callback]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L501-L529
[up-wait]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L623-L647
[up-dma]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L147-L201
[up-boot]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/sa1.asm#L649-L726
[up-origin]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/addons/spdwn.asm
[up-changes]: https://github.com/VitorVilela7/SA1-Root/blob/5c84a7b2cd4c4983ebeea78c9f013ca541ff93fe/Gradius-III/changes.txt
[release19]: https://github.com/VitorVilela7/SA1-Root/releases/tag/v1.9
[release18]: https://github.com/VitorVilela7/SA1-Root/releases/tag/v1.8
[issue1]: https://github.com/VitorVilela7/SA1-Root/issues/1
[issue34]: https://github.com/VitorVilela7/SA1-Root/issues/34#issuecomment-6090595404
[issue23]: https://github.com/VitorVilela7/SA1-Root/issues/23#issuecomment-1272335813
[github-license]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository
