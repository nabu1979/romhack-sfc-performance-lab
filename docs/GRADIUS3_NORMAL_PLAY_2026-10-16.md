# グラディウスIII：通常進行へのSA-1適用拡張

2026-10-16

## 結果

従来の「論理ステージ6だけでゲーム処理をSA-1へ渡す」条件を外し、通常のステージ順で遊ぶ構成へ拡張した。所有者の日本版ROMから独立に生成し、ステージ強制選択、無敵化、パワーアップコード、ホストからのRAM書換えは通常プレイ試験に使用していない。

これは全ステージを通して動作保証した完成版ではない。全ステージに適用される分岐を実装し、起動・通常開始・一時停止・死亡後の復帰と、有限のデモ区間を検証した版である。最初のデモで元ROMと同じ電源投入後の600映像フレーム窓を比較すると、590→600、560→600更新だった。同じRAM移設等を持つSCPU対照に対する、本体SA-1移管だけの上積みは0〜約0.334%。両者を混同しない。

- 配布ROM：GradiusIII-JP-SA1-Normal.sfc、4 MiB
- 出力SHA-256：`21d03ec606b069527859eaf48d613102a64f67bf2e99f889e91910f85575d26e`
- 入力ROM：512 KiB、日本版、SHA-256 `47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043`

## 実行の分担

通常ゲームの main=4 / substate=6 と、デモプレイの main=2 / phase=1 / substate=6 で、メインディスパッチとOAM処理をSA-1側で実行する。ステージ番号による制限はない。それ以外のメニュー、導入演出、ロード、死亡・復帰などの状態ではメイン処理をSCPUに残し、OAM処理だけをSA-1に渡す。NMIと画面へのDMA転送はSCPUが担当する。

起動時に元のWRAMをBW-RAMへ移す方式を維持し、命令単位でRAM参照・間接分岐・長距離呼出しを修正した。以前の無操作起動経路で見つかったロゴ演出の未移設WRAM参照と、導入演出・デモ入力経路の不足も補修した。ROMデータ参照とRAM参照を一律に置換する方式は採らない。第三者のSA-1移植ソースや素材は使用していない。

## 確認できたこと

- 最終ROMを無操作で新規起動し、5400フレームを自身の継続状態だけで実行。ロゴ・導入演出・最初のデモへ進み、4200フレーム時点でデモのSA-1本体処理を465回実行。
- 通常起動600フレーム、続く操作780フレームで、元の順序の論理ステージ0へ進行。
- 一時停止240フレームの試験では、停止中の120フレームにわたりワールドタイマーが固定され、解除後に再開。
- 通常操作600フレームで自然な死亡状態7に到達。続く600フレームで死亡・ロード処理を経て、346フレーム目に通常プレイ状態6へ復帰。以後253回の本体処理をSA-1で実行。
- 上記区間はSA-1の対象外コードへの逸脱、混在ポインタの不正な文脈、観測対象の不正WRAM参照、OAM・パレット転送の不一致を検出しなかった。起動時RAM移行の比較も合格。
- ツールの回帰テスト52件が合格（skipなし）。同一ソースからの再ビルドが同一SHA-256となり、BPS適用結果も配布ROMとバイト単位で一致。
- 最終ROMの通常起動600フレームで観測器ON/OFFを比較し、状態ファイル・BW-RAM・IRAM・最終画面・音声サンプル数とハッシュが一致。

起動試験は外部セーブ不要。後続試験には、その候補ROMを実際に起動して生成した状態ファイルを継続用に使う。元ROMのセーブを移植ROMに読み込む方式ではない。

## 元ROM・旧版・最終版の最初のデモ

元ROMと最終版をそれぞれ新規起動し、無入力で経過した映像フレームをそろえて比較した。

| 電源投入後の区間 | 元ROMの完了更新 | 最終版の完了更新 | 更新数の増加 |
|---|---:|---:|---:|
| 3600→4200、600フレーム | 600 | 600 | 0% |
| 4200→4800、600フレーム | 590 | 600 | 約1.69% |
| 4800→5400、600フレーム | 560 | 600 | 約7.14% |

これは版全体の実測比較であり、RAM移設・ROMアクセス配置等も異なる。4200フレーム時点のデモ内タイマーは元ROM453、最終版465と既にずれているため、同じ敵配置の厳密な対照とはしない。下記の同じ配置・同じ開始状態の対照は、SA-1本体処理の寄与と論理更新の一致を別に調べるもの。

以前の通常面順版（SHA-256 `6970833fe2409e442d6431155ef0bca165a6dcea2e04c721c25d2215467eeda7`）は、無操作1200フレームの観測でロゴ状態0に留まり、ロゴの未移設WRAM参照を検出した。旧版の最初のデモの速度値は得られていない。また旧ゲートはデモ状態2をSA-1本体処理へ渡さない。今回、放置起動経路とデモの実行条件をともに修正した。

## 同じ開始状態からの比較

比較相手は元ROMそのものではなく、同じ移設方式でメインディスパッチをSCPUへ戻した対照ビルドである。完了したゲーム更新の順番で main / phase / substate / stage / world_timer / object_hash を比較した。

| 区間 | SA-1側の完了更新 | SCPU対照 | 共通更新の一致 | 備考 |
|---|---:|---:|---:|---|
| 最終ROM・4200→4800、600フレーム | 600 | 600 | 600/600 | 最終フレームバッファも一致 |
| 最終ROM・4800→5400、600フレーム | 600 | 598 | 598/598 | 完了更新数は約+0.334% |

両比較は最終ROMを新規起動して到達した同じ開始状態から実施した。後者では同じフレーム数でも進行した更新数が異なり、最終フレームバッファは一致していない。共通更新の状態・ハッシュ一致は、全メモリや全ゲーム動作の完全一致を証明するものではない。

object_hashは更新完了時のRAMオフセット0200〜17FFを対象にしたFNV64である。全RAMやVRAMの完全一致ではない。

OAM 544バイトとCGRAM 512バイトのDMA元・公開内容は各更新で比較した。全VRAM・全HDMA効果を網羅した検証ではない。

音声出力は確認できるが、SA-1実行とSCPU対照の波形は異なる。音声・映像を含む普遍的なタイミング同等性は主張しない。

## 再現方法

以下は実験ディレクトリから実行する。SOURCE、PROBE、IPLには所有者が用意した入力ROM、ビルド済み計測器、IPLのパスを指定する。出力先は未使用の名前とする。

```sh
python3 tools/build_coldboot_resident.py \
  --source "$SOURCE" --output private/normal.sfc \
  --report private/normal-build.json

SFC_OWNER_SOURCE="$SOURCE" SFC_SOURCE_ROM="$SOURCE" SFC_OWNER_ROM="$SOURCE" \
  python3 -m unittest discover -s tools -p 'test_*.py'

python3 tools/run_coldboot_trial.py \
  --probe "$PROBE" --rom private/normal.sfc \
  --manifest source/coldboot-sa1.bml --ipl "$IPL" \
  --input inputs/coldboot-inputs-boot600.txt \
  --frames 600 --output private/repro-boot600

python3 tools/check_coldboot_accesses.py \
  private/repro-boot600.audit.tsv --allow-original-startup

python3 tools/run_coldboot_trial.py \
  --probe "$PROBE" --rom private/normal.sfc \
  --manifest source/coldboot-sa1.bml --ipl "$IPL" \
  --state private/repro-boot600.state \
  --input inputs/coldboot-inputs-stage2-select780.txt \
  --frames 780 --output private/repro-play780

python3 tools/check_coldboot_accesses.py private/repro-play780.audit.tsv
```

無操作デモは `inputs/normal-idle.txt` を入力に指定し、新規起動から600フレームずつ5400フレームまで継続する。比較用ROMは以下で生成し、SA-1版が自然到達した4200・4800フレーム時点の状態からそれぞれ600フレーム実行する。対照ROMは配布しない。

```sh
python3 tools/build_normal_scpu_control.py \
  --source private/normal.sfc --output private/normal-scpu-control.sfc
```

`--plant-start` は付けない。操作ファイル名に残る「stage2」はステージ強制指定ではなく、今回の通常開始結果は論理ステージ0である。起動直後の元メモリ配置だけを例外にする `--allow-original-startup` は、継続試験には使用しない。計測器の構築は `tools/build_coldboot_resident_harness.py` と既存のbsnesビルド環境を使う。

各エミュレータ試験は同時に1本、1コア、nice=10、最大90秒、アドレス空間2 GiBに制限し、実行中のネットワークは使用しない。入力・ROM・計測器のハッシュと観測ログを保存する。

## 未確定事項・適用範囲

全ステージ・全ボス・エンディング、2人プレイ、ゲームオーバー／コンティニュー、各種ソフトリセット、実機SA-1は未認証。今回通過しなかった分岐には追加の移設修正が必要な可能性がある。旧ROMのセーブは流用しない。ROM本体、状態ファイル、画面・音声の生データは公開リポジトリへ含めず、所有者向けの差分パッチと実装・集計結果を区別して扱う。

## 記録

機械可読集計は `experiments/gradius3-sa1-rom/results/normal-play-summary.json`。再ビルドとBPSのラウンドトリップ、観測器対照、各区間の入力・ROM・計測器SHA-256、処理数、音声出力指標を収録した。実行途中の失敗候補は最終版の合格集計へ含めていない。
