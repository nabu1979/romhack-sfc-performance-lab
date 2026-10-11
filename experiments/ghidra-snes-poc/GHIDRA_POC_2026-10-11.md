# Ghidra + SNES 拡張の自作 fixture 実測

2026-10-11 UTC。前日の read-only 調査、および既存 bsnes fixture 実測に続く追補。ここでは Ghidra/JDK/第三者 SNES 拡張の取得と実行まで実施した。ゲーム ROM の解析・他者のゲーム移植コードの利用・恒久 MCP 登録は行っていない。

## 結論

- Ghidra 12.1.4 と ghidra-snes v1.3.0 は、この環境で headless 起動し、65816 の逆アセンブルと P-code の単命令実行ができた。
- **CPY の index 幅が逆になる意味解析不具合を再現した。** 表示される mnemonic と命令長が正しくても、演算が誤る。移植コードの正当性を、この版の擬似 C / P-code のみで判断しない。
- 同じ入力条件の CPX は 16/8 bit とも期待通り。既存 bsnes の S-CPU/SA-1 実測にある CPY 期待値とも比較した。単に Ghidra の context 設定を誤った結果ではないことを、field API と対照命令で確認した。
- 自作の正規 SA-1 ヘッダーを持つ 32 KiB ファイルを SNES loader が認識し、ROM・低 RAM・WRAM・I/O の静的ブロックを作成できた。これは SA-1 の並行実行、バンク切替、DMA、IRQ、PPU の再現ではない。

## 固定版と取得確認

| 対象 | 固定版 | 取得物 SHA-256 |
|---|---|---|
| Ghidra | 12.1.4 PUBLIC / 20260921 | ddac49f903da9d5bac833e5cc79395098b9c33cfd3279be5f31bd00387d2d4db |
| ghidra-snes | release v1.3.0 ZIP | 40265aeca0785f56437e40983e22ff209cb10ab31f75323fe696d54e21322cd3 |
| Temurin JDK | 21.0.12.1+1, Linux x64 | ce79869e1307ed8ee1e2baa86a412b1eb5b75d10a01006d788a6f968bcfaee94 |

出典: [Ghidra release](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.1.4_build)、[SNES 拡張 release](https://github.com/joshleaves/ghidra-snes/releases/tag/v1.3.0)、[Adoptium release](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.12.1%2B1)。取得物を公開配布へ含めない。独自 Java/Python fixture は MIT 表記、元の bsnes fixture generator は従来の GPL-3.0-only 表記を保持する。Ghidra/拡張/JDK のライセンスはそれぞれの配布物を参照する。

既存 Java 21 には jdk.compiler module があり自作 Java のコンパイルに成功していたが、Ghidra 標準 launcher は JDK として検出できず失敗した。その実測後に承認済みのフル JDK を取得した。SNES 拡張の extension.properties は version=12.0.4 と記載され、12.1.4 で Module.manifest の警告が出たが、本追補の処理は完了した。この組み合わせ全機能の互換性を保証するものではない。

## CPY/CPX の比較

native mode、M=8bit、DBR=0、DP=0 を明示。CZN は C | (Z << 1) | (N << 7)。

| 命令と条件 | Ghidra CZN | bsnes/CPU 期待 CZN | 結果 |
|---|---:|---:|---|
| X=16bit、Y=$1000、CPY #$0000 | $03 | $01 | 不一致 |
| X=8bit、Y=$00、CPY $3050、メモリ[$3050,$3051]=[$00,$10] | $80 | $03 | 不一致 |
| X=16bit、X=$1000、CPX #$0000 | $01 | $01 | 対照一致 |
| X=8bit、X=$00、CPX $3050、同じメモリ | $03 | $03 | 対照一致 |

4 命令とも長さ 3 byte と表示され、単命令 step 自体は正常終了した。ctx_MF/ctx_XF/ctx_EF を Ghidra の RegisterValue field API で設定し、contextreg の値がそれぞれ $80000000/$c0000000 であることを記録した。contextreg に CPU P register の bit 番号を直接当てはめてはいけない。

実行した release 内 658xx.sinc では、CPY 8bit constructor が ctx_XF=0、16bit constructor が ctx_XF=1 を条件にし、CPX と逆になっている。16bit CPY は YLow と1byte operand、8bit CPY は Y と2byte operand を用いた P-code を生成した。source 調査時の「疑い」を、今回の固定 release について実行で裏付けた。公開 upstream 修正や bug report 投稿は本作業に含まない。

証拠は context-results-valid.json の全 P-code、ContextProbe.java、resources/context-probe-3.json。validate_results.py は期待する不一致と正しい対照を検証し、semantic_conformance=false と明示する。「全命令正常」という合格記録ではない。

## SNES loader の確認範囲

generate_header_fixture.py は前段の自作 context-fixture に SA-1 mapmode=$23、chipset=$35、ROM32 KiB、RAM128 KiB 宣言と整合する checksum/complement を付ける。商用 ROM bytes は含めない。出力 SHA は header-fixture.json に保存。

- 実行時に `mode=SA_1 source=INTERNAL_HEADER romOffset=0 romSize=0x8000` と認識。
- 基本 ROM は $c00000-$c07fff。$c00000 と mirror 側 $008000 の読み取りはともに $78 で、生成 fixture と一致。
- 低 RAM $000000-$001fff、I/O $002000-$005fff、WRAM $7e0000-$7fffff、$008000-$00ffff の ROM mirror を合わせて5ブロック。
- `-noanalysis` で loader 単体を試したため MMIO symbol analyzer の効果は未評価。この最小 map では $808000、$400000 の block は存在せず、$003000 は I/O block に属する。SA-1 の動的マッピングや CPU 別 view を自動で完全に構成できたとは解釈しない。

全 block/site 出力は map-results-valid.json。ロード成功だけでなく、block の範囲と読み取り結果を残した。

## 実行制限・失敗の扱い

各本測定は 1 core、nice +10、90秒、アドレス空間2GiB、GUIなし、外部 runtime network 不使用。private HOME と XDG_CONFIG_HOME/XDG_CACHE_HOME/XDG_DATA_HOME、JVM heap384MiB、code cache32MiB、compressed class space64MiB、ActiveProcessorCount1 を使用。記録は resources/*.json。

準備中の失敗も隠さない。既存 Java の JDK 検出失敗、継承 XDG directory による保存失敗、初版スクリプトの context 初期化例外、contextreg 数値を直接設定した無効な試行、初版 header generator の1byte長超過は修正後に再測定した。これらを現結果の根拠には使わない。失敗一覧は attempt-summary.json。特に **analyzeHeadless は script 例外や import 失敗でも exit 0 を返した** ため、終了コードだけを成功判定にせず、出力 JSON と期待値を検査する。

## 今回の SA-1 研究への使い方

1. Ghidra は固定した ROM layout、関数ラベル、xref、明示的な mode context の整理に使う。trace から M/X/DBR/DP を供給し、独立 fixture で通った命令だけ意味解析の補助に使う。
2. CPY を含む逆コンパイル結果や PLP/RTI 後の自動 mode 推定は、そのまま信用しない。PLP/RTI と bank-wrap は先行 source 調査で制限を確認済みだが、この追補では runtime 再測定していない。
3. 実 SA-1 job、共有 RAM、IRQ/NMI/DMA 境界の判断は既存 bsnes observer を継続する。Ghidra P-code の CPU 単命令実行は、SFC のハードウェア検証を置き換えない。
4. REA の provider 接続・snapshot 往復は別追補で結果を報告する。本成果だけから REA/SFC 連携の成功を主張しない。

## 再実行の要点

公式取得物の SHA を確認後、SNES 拡張を private Ghidra install の Ghidra/Extensions に展開する。以下は取得物導入の許可がある環境でのみ実行する。既存 run_bounded.py または同等の制限を必ず使用する。

```sh
# HOME/XDG/JAVA_HOME/JVM flags を上記条件で設定した後
analyzeHeadless "$PROJECT_DIR" cpy \
  -import context-fixture.sfc -loader BinaryLoader -loader-baseAddr 0x8000 \
  -processor 65816:LE:24:snes -noanalysis -scriptPath scripts \
  -postScript ContextProbe.java context-results-valid.json -deleteProject
python3 generate_header_fixture.py context-fixture.sfc header-fixture.sfc
analyzeHeadless "$PROJECT_DIR" mapper \
  -import header-fixture.sfc -loader SnesRomLoader -noanalysis -scriptPath scripts \
  -postScript MapProbe.java map-results-valid.json -deleteProject
python3 validate_results.py .
```

バイナリ fixture、商用 ROM、RAM dump、Ghidra project、tool/JDK binaries は公開 package に含めない。自作 generator / test script / metrics / provenance のみを whitelist で保存する。
