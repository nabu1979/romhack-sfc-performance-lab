# 再現条件と確認手順

この手順書は保存済み evidence と現 CLI ソースから構成したもの。
パッケージ作成時は実行していない。配布外の入力が必要で、このパッケージ単独では
ROM を含む再実行はできない。今回の package 作業として実行する指示でもない。

## ソース

元 repository は https://github.com/oldmachines/yamabuki 。
本研究の親 e67555b2464f17886a357d5770d73928974f1877 を別途ローカルで用意する。
upstream へ patch 0007 だけを直接適用して同じソースになるとは限らない。
既存 working tree を変更せず、別コピーで patch の適用を確認する。

    git apply --check <CHECKPOINT>/patches/0007-explicit-unknown-initial-probe-prefix.patch
    git am <CHECKPOINT>/patches/0007-explicit-unknown-initial-probe-prefix.patch

元 prefix commit/tree と適用後のファイル内容は SOURCE-MANIFEST.json で比較する。
git am の committer 情報により、新 commit ID 自体は保存済み ID と異なる場合がある。
必要な toolchain は Zig 0.16.0、headless は diagnostics=true / perf_counters=false。
同梱物は full source/build bundle ではない。既存の全 checkout と必要資材を使う。
過去 focused 25/12 tests の正確な呼出 argv はログに残っていないため、ここでは捏造しない。

## 入力

- 超魔界村 日本版、ROM SHA-256:
  514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378
- fast / NTSC、patch なし、auto FastROM なし、CPU multiplier 1
- anchor は emulated frame 1800、scanline 0。SHA-256:
  deacd63bcdc837bf02be50894e5b62bf490fb1cd7507ad57b369839b2d7c34c8
- 120-frame per-frame movie は zero input、tail 0。SHA-256:
  b53a0c0133c43fccbb0ddd2daa1f566b4f5ecb3fbceeba082ea368b3c4441f7e
- recipe の正確な bytes の SHA-256:
  fb89ab7c220e187b747cdd8c4ee4f0154da835a136afcbda5003d8fd2e1f2820

anchor は setup600 → continue600 → start-after-loading600 の各 recipe による
到達状態。元 state/movie を手元で持つ場合は上記 SHA を先に確認する。
ROM、sidecar、state、movie の内容を公開領域へコピーしない。

## Probe の再現コマンドの形

<HEADLESS> は対象 source に対応した私有 headless binary、<ROM> / <VERIFY_MOVIE>
は上の hash を満たす私有ファイル、<CHECKPOINT> はこのフォルダ、
<REPORT> は私有出力先、<CPU> は利用可能な単一 CPU 番号に置き換える。
下のコマンドは未実行のテンプレートで、山括弧をそのまま shell へ渡さない。

    timeout --kill-after=5s 90s nice -n 10 taskset -c <CPU> prlimit --as=2147483648 -- <HEADLESS> <ROM> --bottleneck-report --work-probe <CHECKPOINT>/recipes/probe-prefix-recipe.json --movie <VERIFY_MOVIE> --frames 120 --skip 0 --json > <REPORT>

シリアルに二回採取し、JSON の全 bytes / SHA を比較する。
期待値は 119 完了 + 1 未完了、excluded_initial_prefix は end のみ、
120 samples、frame/job accounting が一致、failure=null。
--skip 0 は必須。プロセス終了コードだけでは有効な測定と判定しない。
report capture は movie end hashes を照合しないため sync_unverified のままが正しい。
過去 normal-replay の run2 は別途 end hashes を照合しており、その証拠も同梱した。

## Renderer 比較の条件

同じ 1,800-frame 生成入力: port0 mask 4096 を zero-based/end-exclusive の
[240,243), [500,503), [1200,1203) にだけ保持し、その他の両 port は 0。
recipe の input payload SHA、各 core-tag movie SHA を照合する。
fast 用 movie の tag を無視して accurate で読ませない。

    timeout --kill-after=5s 90s nice -n 10 taskset -c <CPU> prlimit --as=2147483648 -- <HEADLESS> <ROM> --accurate --movie <ACCURATE_MOVIE> --frames 1800 --ppm <PRIVATE_PPM>

--dump-ppu は accurate で union panic が記録されているので、この比較では使わない。
現保存済み結果は fast 三段階の最終 PPM と accurate の最終 PPM が一致するだけ。
crowded gameplay、独立 emulator、実機の確認として用いない。

## このパッケージ自身の検証

パッケージ内で sha256sum -c SHA256SUMS を行うと、同梱 bytes の破損を確認できる。
これは emulation の再実行や意味論の証明ではない。
リソース記録の RSS は wrapper の max_child_rss 上限値。
従来実行は一 core、nice +10、90秒 timeout、address-space limit 2 GiB。
