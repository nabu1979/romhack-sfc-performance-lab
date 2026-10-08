# Gradius III 日本版の通常速度ケースを再現する

研究repoを `LAB_ROOT`、固定原版＋0001〜0003のcheckoutを `YAMA_SRC`、ゲーム入力と出力を保存する非公開ディレクトリを `PRIVATE_RUN` とする。以下で作るROM、state、movie、画像、音声、dumpをGitHubへ追加しない。共有する結果はcheckerの `result.json` と、個別に確認した数値・ハッシュに限る。

## 1. ソースと実行プログラム

[第2Bの再現手順](PHASE2B_CPU_MODEL.md) に従い、原版 `be4edb712f5c7c0f9c9a8688085f1dd39f6f4843` と既存3パッチ、Zig 0.16.0でDebug版を作る。第2Aの比較参照を保存してから0003を適用し、`scripts/check-phase2b.sh` を実行する。大規模test-dataを取得する必要はない。

本文では実行ファイルを `$YAMA_SRC/.research-check/yamabuki-headless` とする。[ソースmanifest](../results/2026-10-08/scene-source-manifest.json) と一致することを確認する。checkerは状態形式などに関係するソースを別途ハッシュ固定しているため、更新した原版を無条件で受け入れない。

## 2. ROM本体を非公開領域へ用意する

受領した `Gradius III (J).zip` 内の `Gradius III (J).smc` は512バイトのcopier headerを含む。以下はその受領版を検査して本体を別ファイルに保存する例。

```bash
python3 - "$PRIVATE_RUN/Gradius III (J).zip" "$PRIVATE_RUN/gradius3-jp.sfc" <<'PY'
import hashlib, pathlib, sys, zipfile
archive = pathlib.Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(archive).hexdigest() == '76799f483beadaa2b110d094d505e7be280114414494dde6b5a56af5aa5089d4'
with zipfile.ZipFile(sys.argv[1]) as z:
    raw = z.read('Gradius III (J).smc')
assert len(raw) == 524800
assert hashlib.sha256(raw).hexdigest() == '934ed75cc9138bac92a96338e7addbdce545903661aa6262fb4c2add9df38814'
image = raw[512:]
assert hashlib.sha256(image).hexdigest() == '47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
with open(sys.argv[2], 'xb') as out:
    out.write(image)
PY
```

## 3. 開始状態を再生成する

準備レシピは1PLAYER・TYPE SELECT先頭・SHIELDを選び、1面開始後にゲーム内のポーズコマンドを入力する。自然にカプセルを取得したプレイ記録ではなく、装備を作るスクリプトである。面番号やRAMを外部から書き換えない。

```bash
python3 "$LAB_ROOT/tools/make_frame_movie.py" \
  --rom "$PRIVATE_RUN/gradius3-jp.sfc" \
  --recipe "$LAB_ROOT/recipes/gradius3-jp-stage1-four-options-setup.json" \
  --output "$PRIVATE_RUN/setup.ymv"

CPU_CORE=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
timeout --kill-after=5s 90s nice -n 10 taskset -c "$CPU_CORE" \
  prlimit --as=2147483648 -- \
  "$YAMA_SRC/.research-check/yamabuki-headless" "$PRIVATE_RUN/gradius3-jp.sfc" \
  --movie "$PRIVATE_RUN/setup.ymv" --frames 1560 \
  --save-state-at "1560=$PRIVATE_RUN/start.state"
```

開始stateは668,940 bytes、SHA-256 `6afaa658218ceb9088a17070a4857cef3399cace95726f325767256bebb0c85f`。後続checkerがこの値と実際のCPU倍率・region・scanlineを検査する。一致しなければ、そのまま比較を続けずソース・core・入力・状態形式を確認する。

## 4. 同じ区間を2回再生する

```bash
nice -n 10 taskset -c "$CPU_CORE" prlimit --as=2147483648 -- \
  python3 "$LAB_ROOT/tools/check_scene_replay.py" \
  --headless "$YAMA_SRC/.research-check/yamabuki-headless" \
  --rom "$PRIVATE_RUN/gradius3-jp.sfc" \
  --recipe "$LAB_ROOT/recipes/gradius3-jp-stage1-four-options-capture.json" \
  --anchor "$PRIVATE_RUN/start.state" \
  --output-dir "$PRIVATE_RUN/checked"
```

`checked` は存在しないディレクトリ名にする。checkerは入力・実行ファイルを非公開領域へ固定し、逐次2回を実行する。各実行に1コア・低優先度・90秒・2 GiB制限を適用する。最初の実行から得た終端ハッシュを2回目で検査し、全フレームハッシュ、音声、state、メモリ等の一致も調べる。

`checked/result.json` のpassは再現性に限定する。採用ケースでは120フレーム、更新カウンタ107増分、隣接画像の同一ハッシュ13回だった。CPU原因やSA-1効果のpassではない。

## 5. 同じ入力を処理probeで観測する

```bash
timeout --kill-after=5s 90s nice -n 10 taskset -c "$CPU_CORE" \
  prlimit --as=2147483648 -- \
  "$YAMA_SRC/.research-check/yamabuki-headless" "$PRIVATE_RUN/gradius3-jp.sfc" \
  --bottleneck-report --movie "$PRIVATE_RUN/checked/private-inputs/verify.ymv" \
  --work-probe "$LAB_ROOT/recipes/gradius3-jp-nmi-tail-probe.json" \
  --skip 1 --frames 119 > "$PRIVATE_RUN/probe.json" 2> "$PRIVATE_RUN/probe.log"
```

先頭区間を外し、119区間を測定する。採用結果は時間会計一致、完了106件、設定上の次VBlank超過13件、末尾未完了1件。開始stateのハッシュが再生checkerと一致することも確認する。既存report側のmovie同期ラベルは `sync_unverified` で、ここでは別の通常再生checkerによる検証を併記している。

probeの終了位置はguard消去命令の前なので、NMI全体の終了を表さない。対象処理と締め切りの意味、ゲームの画面、装備、未完了記録を確認せず数値だけを判定へ使わない。2面の泡密集場面はこのレシピの対象に含まれない。

## checkerの合成試験

```bash
cd "$LAB_ROOT/tools"
python3 -m unittest -v test_check_scene_replay.py
```

12件の異常系・形式・比較試験を含む。ROMを必要としない。試験で生成するstate等は合成データであり、実プレイの証拠には使わない。
