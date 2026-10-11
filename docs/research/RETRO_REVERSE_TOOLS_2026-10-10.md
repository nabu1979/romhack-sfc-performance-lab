> この本文は初期の一次資料調査です。その後の実測は [bsnes自作fixture](../../experiments/retro-re-tools-poc/POC_2026-10-10.md)、[Ghidra/SNES拡張](../../experiments/ghidra-snes-poc/GHIDRA_POC_2026-10-11.md)、[REA/native ELF](../../experiments/rea-native-poc/README.md) に追補しました。GhidraのCPY疑義は固定版で再現し、REA bridgeは環境のUnix socket制約で未完了です。以下の「未実行」はこの初期調査時点を指します。

# SFC・PS1・N64ゲーム改造のための逆解析ツール調査
調査日: 2026-10-10 UTC

## 1. 結論と実証範囲
REAはAIから解析エンジンを扱い、入力identity・証拠・未解決事項を引き継ぐ仕組みとして研究価値が高い。ただし、現在SFC・PS1・N64のゲームを直接取り込める万能な逆解析環境ではない。

長期基盤は「機種別loader/decoder」「機種別エミュレータ」「再現可能なpatch build」「AI操作層」に分ける。今回のSA-1 ROMでは既存observer/address auditとbsnesを継続し、REAの導入評価は小さな自作fixtureで並行する。最短SA-1だけを理由にREAを切り捨てず、どの層で役立つかを明確にする。

本調査は公式repository/docs/実装ソースの読み取りのみ。ツール取得、インストール、実行、ROMを用いた新たな動作試験は未実施。「対応」は公開実装・仕様で確認した能力を意味し、今回の環境での成功を意味しない。

## 2. Versionを固定して評価する
- REA最新GitHub releaseは6.3.0。公開2026-10-09T23:56:42Z、commit 74cf9e1401fcd89482fe39c27cc898f5858e9b72。
- 調査時REA main確認点は26038912f6ce55cf3ce887b6f522969febec6721。
- bethington/ghidra-mcpはdefault branchがdev。確認点9cc29c0f1efb6c63a7d6898c9a23aff39397f992。最新GitHub releaseはv6.0.0。
- ghidra-snes確認点はd33ce5dbfbc3645f00449be1c7ca1c1c65e81756。

検索結果の古いREADME抜粋と実際のdefault branchに差があった。main/devの能力をreleaseで使えると仮定しない。導入時にはtag/commit、配布物hash、実際のMCP tool schemaを記録する。

## 3. REAの3機種対応判定

| 対象 | REA 6.3.0 | 調査時main | 理由 |
|---|---|---|---|
| SFC 65816 / SA-1、raw SFC ROM | 直接非対応 | 直接非対応 | CPU列挙に65816がなくSNES loader/profileもない |
| PS1 R3000 / MIPS I、PS-X EXE | 直接非対応 | 直接非対応 | mainのMIPS laneはPS-X EXE/MIPS Iを含まない |
| N64 VR4300 / MIPS III、raw N64 ROM | 直接非対応 | 直接非対応 | ROM loaderなし、MIPS IIIは許可profile外 |
| 条件を満たすMIPS32r2 ELF | 非対応 | 条件付き対応 | REA自体のfixtureにできるがPS1/N64対応の証明にはならない |
| 対応host-native ELF/PE/Mach-O | 対応範囲あり | 対応範囲あり | AI連携とsnapshotの初期評価に使う |

6.3.0のBinaryArchitecture/GhidraProviderはx86、x86_64、arm、arm64だけ。mainにはmipsが追加されているが、GhidraMipsProfileはELF32 ET_EXEC、明示o32、MIPS32r2、標準命令、特定のGPR/FPR・ABI flagsを要求する。ELF64、n32/n64 ABI、MIPS16/microMIPSや機種固有拡張は対象外。

N64用binaryがELF32/o32でもMIPS IIIと機種のload mapという問題が残る。64-bit CPUとELF file classを混同せず、MIPS32r2へheaderを偽装して通すことを対応とは扱わない。

Ghidra本体のprocessor対応、REAの入力admission、機種全体のruntime再現は別問題。Hopper/IDAへ切り替えてもREAの対象ISA/format対応は自動拡張されない。

根拠:
- [REA 6.3.0 release](https://github.com/morluto/rea/releases/tag/rea-agents-6.3.0)
- [6.3.0 CPU/format型](https://github.com/morluto/rea/blob/74cf9e1401fcd89482fe39c27cc898f5858e9b72/src/domain/binaryTargetTypes.ts)
- [main Ghidra admission](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/src/ghidra/GhidraProvider.ts)
- [main MIPS profile](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/src/ghidra/GhidraMipsProfile.ts)
- [MIPS laneの検証限界](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/ghidra-mips.md)

## 4. REAの強みと状態引継ぎ
REAはCLI/MCPで同じ分析workflowを利用し、providerをsessionへ束縛する。関数命令列、擬似C、CFG、resolved call/xref、型、data、loaded memoryをGhidraから取得する。Evidenceは入力identity、source location、観測・推論・不明点を区別する。命令列のみを取得するfast pathもある。

ただしGhidra backendは対象を一時projectへimportする。既存の手作業Ghidra projectへattachして育てる仕組みではない。Linux/macOSではsession内の関数名/コメント等を変更できるが終了時に破棄される。active queryのcancelもDB/annotationを破棄し、次回queryで再importする。

snapshotはGhidra DBではなく、入力bytes・操作・引数・provider・profileが一致するときの観測キャッシュ。新queryはengineを必要とする場合がある。現在のnative guideはmetadata編集後sessionのsnapshot save/importを不可としている。snapshotだけを長期解析DBの代わりにしない。

長期保存すべきもの:
1. 元ROM hash、header有無、mapping、地域/revision
2. label/type/comment/entry pointの機械可読manifest
3. trace由来のCPU状態と観測場面
4. Ghidra import/context設定script
5. 自作patch source、build/check手順
6. tool version/hash
7. 観測済・未到達・推測の区別

REAに新機種profileを足すなら、ISA名だけでなくloader、file offsetとruntime address、CPU context、overlay identity、loaded-image検証、snapshot invalidation、fixtureを一緒に実装する必要がある。

根拠:
- [CLI/snapshot](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/cli.md)
- [Ghidra backend](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/ghidra-provider.md)
- [annotationとcancel](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/native-investigation.md)
- [MCP/Evidence契約](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/mcp-contracts.md)

## 5. bethington/ghidra-mcpとの使い分け
REAは証拠付きの再解析、ghidra-mcpはGhidra programを操作して解析DBを育てる方向に向く。ghidra-mcpには関数作成、rename、型/struct、comment、memory block、analysis制御、script、GUI/headlessがある。機種別loaderで正しくimportした後、その結果をAIで整理する用途は横展開しやすい。

processor/loaderは別途必要。MCP導入で65816/MIPSの意味解析が正しくなるわけではない。P-code emulationはSNESの二CPU、NMI、DMA、PPU/APUの協調を再現する機種エミュレータではない。live debuggerにもemulator側のendpointとaddress/register mappingが必要。

最初はGhidra+loader単体のdecodeを確認し、後からMCPを一つずつ足す。ツール数より「同じ関数を調べて必要な証拠が欠けずに取得できるか」で評価する。devとv6.0.0の機能差は実導入時に確認する。

根拠:
- [ghidra-mcp dev README](https://github.com/bethington/ghidra-mcp/blob/9cc29c0f1efb6c63a7d6898c9a23aff39397f992/README.md)
- [v6.0.0](https://github.com/bethington/ghidra-mcp/releases/tag/v6.0.0)

## 6. SFC/SA-1で実際に有効な道具

### 既存bsnes / observer: 今回の主検証系
既存のSA-1 job、同期復帰、次NMI DMAという観測形式をcold bootから継続するのが最優先。別ツールで既存証拠を置換しない。bsnes-plusの公式READMEはSA-1 disassembly/debug、SA-1 bus/BW-RAM閲覧、部分usage loggingを明記している。GUIで独立確認が必要なときに使える。

### Mesen Community Edition: 独立実行確認に有効
SourMesen/Mesen2はarchive化され、現行はnesdev-org/MesenCE。LuaにcpuType.sa1、SA-1 memory/IRAM、CPU別exec/read/write callback、getState、access counters、screenshotがある。

cold bootからtitle、代表場面まで進め、SA-1開始/完了とS-CPU復帰、次NMI DMAを観測する。観測readにはsnesDebug/sa1Debugを使い副作用を避ける。memory callbackは整数をreturnすると値を書き換えるので、観測callbackは値を返さない。getStateのkeyはversion依存、savestate作成/読込はexec callback内限定。

### Ghidra-SNES: 条件付き静的補助
joshleaves/ghidra-snesは65816:LE:24:snes、LoROM/HiROM/SA-1等のstatic mapping、MMIO/vector labelを提供する。SA-1はmemory-layout対応でfull hardware実装ではない。

現d33ce5dのSLEIGH冒頭にも、bank末尾を跨ぐ命令operandとstackから戻るM/X contextの制限が残る。さらにCPXは8bit条件ctx_XF=1/16bit条件0なのにCPYは逆に見える。これはsource静的確認で見つけた不整合疑義で、実行再現は未実施。擬似C/P-codeを等価性の判定器にしない。

採用時は既存traceのPC/raw bytes/M/X/E/DBR/DPをseedし、命令境界、branch target、memory referenceを比較。不明な復帰contextは未知として止める。旧achan1989/ghidra-65816の作者もdecompile品質を低く評価している。

### DiztinGUIsh: S-CPUのtrace-backed disassemblyに有効
M/X/DBR/DPとcode/data分類、bsnes usage/BizHawk CDL・trace import、Asarで再構築可能なassembly exportがある。注釈共有に向くがWinForms依存。live captureは指定custom bsnes-plusが必要で、公式文書はSA-1 trace importを未対応とする。SA-1実行証明には使わない。

### Yamabuki: 一般的な観測能力を選んで使う
公式CLIにclock-window CPU trace、SA-1 trace、DMA source/destination/size、DMA bank書込、usage map、call graph、movie/stateがある。既存observerの失敗地点を別出力で確認する用途がある。

自動SA-1 generatorは今回の自作移植の代わりにしない。conversion研究文書は人手のGradius III版を比較基準にしたと明記している。その出力やゲーム固有変換規則を独自研究成果扱いせず、一般trace能力と移植実装を分ける。独立検証の強さはcoreの共通性も考慮する。

### Asar + BPS: 再現可能なROM生成に有効
Asarは65c816、SA-1 mapping、assert/read1、symbol出力、checksum生成を持つ。hook前bytes、書込範囲、領域上限をassert化する。既存assemblerで十分なら追加導入不要。

FlipsのBPS実装はpatch/source/outputのCRC32を確認する。独立SHA-256と、clean inputへBPSを再適用してbuild ROMへ一致する試験を加える。checksum一致は動作正しさの証明ではない。

根拠:
- [bsnes-plus](https://github.com/devinacker/bsnes-plus)
- [Mesen移行案内](https://github.com/SourMesen/Mesen2)
- [MesenCE Lua API](https://github.com/nesdev-org/MesenCE/blob/master/UI/Debugger/Documentation/LuaDocumentation.json)
- [Ghidra-SNES限界](https://github.com/joshleaves/ghidra-snes/blob/d33ce5dbfbc3645f00449be1c7ca1c1c65e81756/FEATURES.md)
- [Ghidra-SNES SLEIGH](https://github.com/joshleaves/ghidra-snes/blob/d33ce5dbfbc3645f00449be1c7ca1c1c65e81756/data/languages/658xx.sinc)
- [DiztinGUIsh](https://github.com/DizTools/DiztinGUIsh)
- [Diz capture制限](https://github.com/DizTools/DiztinGUIsh/blob/master/TRACE%20CAPTURE%20INSTRUCTIONS.md)
- [Yamabuki CLI](https://github.com/oldmachines/yamabuki/blob/main/docs/CLI.md)
- [Asar manual](https://github.com/RPGHacker/asar/blob/asar_19/docs/manual/index.html)
- [BPS実装](https://github.com/Sir-Walrus/Flips/blob/master/libbps.cpp)

## 7. PS1/N64へ持ち運べる構成

### PS1
Ghidra + ghidra_psx_ldr + PCSX-Reduxを候補にする。loaderはPS-X executable、PsyQ library/object、PSX GTE解析補助を持つ。disc全体を平坦programとせず、実行fileと後からloadされるoverlayを分ける。

PCSX-ReduxにはMIPS debugger、Lua、VRAM/SPU/GPU観測、GDB serverがある。公式Ghidra接続文書はinterpreter/debugger/gdbを指定し、break/resume/register/memory観測まで説明する。ただし文書の一部はGhidra10.3時代であり、12系との接続は実証待ち。GTEは通常MIPS CPUと分けて確認する。

最小試験: 自作PS-X EXE一つでentry/RAM/branch delay/load delayを確認し、固定入力整数処理のstatic表示とruntime stateを比較。その後overlay一つを別identityとして取り込む。将来REAのPSX profileを作るならこれを受入れ試験にする。

### N64
N64LoaderWVは.z64/.n64/.v64のbyte-order正規化、RAM/ROM/boot mapping、symbol/signatureを扱う。展開/再配置コードには4MiB/8MiBのRDRAM dumpを読める。dumpは一時点なので同addressのoverlayには別project/snapshotが必要。

spimdisasmはMIPS I-IV、N64 RSP、PS1 GTE、endianness、hi/lo pairing、matching assemblyに対応。splatはN64/PSX等をsection/assetへ分割する。完全なC化より先に「再assembleで元bytesに戻る」基盤を作れる。spimdisasmのsame-VRAM overlayは実験的と明記されている。

aresのN64 coreにはGDB hookが実装され、target XMLはmips:4000、address正規化も行う。Ghidra接続では過去にsign extension/mapping問題の報告があり、現組合せで解決済とは未確認。最初はGDB単体でPC/register/breakpoint/memoryを確かめ、その後Ghidra/MCPへつなぐ。

最小試験: 自作N64 ROMをbyte-order variantsから同じcanonical imageへ変換し、VR4300命令/branch delayを確認。RSPは別processor。runtime RDRAMの関数bytesとstatic viewを照合し再assemble一致を確認する。

根拠:
- [PSX loader](https://github.com/lab313ru/ghidra_psx_ldr)
- [PCSX-Redux](https://github.com/grumpycoders/pcsx-redux)
- [公式Ghidra接続](https://pcsx-redux.consoledev.net/Debugging/ghidra/)
- [N64LoaderWV](https://github.com/zeroKilo/N64LoaderWV)
- [spimdisasm](https://github.com/Decompollaborate/spimdisasm)
- [splat](https://github.com/ethteck/splat)
- [ares N64 GDB実装](https://github.com/ares-emulator/ares/blob/master/ares/n64/system/system.cpp)
- [Ghidra/ares既知論点](https://github.com/NationalSecurityAgency/ghidra/discussions/6787)

## 8. 最小実証計画

### 今回SA-1 ROMの完了条件
1. 元ROM hash/header/前提bytesを固定。
2. 自作sourceから生成しhook/空き領域/header/checksumを機械確認。
3. cold bootからtitleとSA-1初期化を確認。savestateだけでboot成功としない。
4. 代表泡場面で実SA-1命令 → job完了 → S-CPU復帰 → 次NMI/DMAを観測。
5. 主要state/描画/音声の異常有無を比較。timing変更時はframeだけでなくlogic tick/同期boundaryを使う。
6. 可能なら別coreでもboot/代表場面を確認。未実施は明記。
7. clean inputへのBPS再適用がbuild ROMとSHA-256一致。
全場面完走や完全逆アセンブルは今回の完了条件に含めない。

### REA自体のPoC
1. 許可された環境で固定版REA + Ghidra/JDK。CLIを先行し恒久MCP登録は後段。
2. 対応host-nativeの自作ELFで3関数、条件分岐、global access、call/xrefを取得。
3. snapshotあり/なし、再起動後の同一queryでidentity/結果を比較。
4. 入力1byte変更やprovider/profile変更で旧cacheが再利用されないことを確認。
5. annotation後save拒否、close/reopen、cancel後状態を実測。
6. main MIPS laneは必要なら別pinで正しいMIPS32r2 fixtureを追加。6.3.0と混ぜない。
7. SFC/PS-X/N64のunsupported reasonも保存。非対応の再現も有益な評価。

### Ghidra機種loaderのgate
最初のSFC fixtureにREP/SEP、PLP/RTI、CPY8/16、bank境界、DBR/DPを含める。命令bytes/長さ/branch target/P-code stateをbsnes/Mesenと比較。loader単体の合格後にMCPを足し同じ結果が得られるかを確認する。

## 9. 導入、安全、ライセンス
本調査では新規ソフトを実行していない。実行時は環境、tool/tag、変更先を示して取得・実行・恒久登録の許可範囲を確認する。最初から全クライアントへのsetupやHopper導入をしない。setup --dry-runは計画確認だが、npx自体はpackage取得/実行である。

REAはGhidra/JDKを自動導入しない。skill追加だけではMCP/engineは接続されない。登録変更後はrestart/reconnectと実tool一覧を確認する。

REAのcurrent-user socket/capability、一時project、resource制御はsandboxではない。未知binaryのparserも同OS権限で動く。最初は使い捨て解析workspace、元ROM読取専用、出力分離がよい。ghidra-mcpはDB変更と任意Java scriptが可能なので、loopback限定、script無効、file root限定から開始する。外部公開や恒久access拡大を初期PoCに含めない。

公開licenseの観測:
- REA: MIT
- ghidra-mcp: Apache-2.0
- ghidra-snes / 旧ghidra-65816: MIT
- Mesen系: GPLv3系、bsnes-plus: GPLv2、Yamabuki: GPL-3.0-only
- Asar: LGPLv3-or-later。公式LICENSEは生成input/outputへのcopyrightを主張しないと記載
- spimdisasm / splat: MIT、PCSX-Redux: GPL-2.0、ares: ISC
- ghidra_psx_ldr / N64LoaderWV: 調査時rootに明示LICENSEを確認できず、GitHub license metadataも空。改変再配布やvendoringの可否は未確定
- SA1-Root: root/README/treeに明示LICENSEを確認できない。公開だけで自由再配布とは仮定しない。今回の独自研究では人手のゲーム固有実装を流用しない

tool利用とsource/binary再配布の条件は異なる。商用ROM/BIOS/assetsの権利はtool licenseと別。repoには原本/assetsを含めず、入力hash、自作source、差分、検証記録を残す。

根拠:
- [REA security](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/SECURITY.md)
- [REA installation](https://github.com/morluto/rea/blob/26038912f6ce55cf3ce887b6f522969febec6721/docs/installation.md)
- [Asar LICENSE](https://github.com/RPGHacker/asar/blob/asar_19/LICENSE)
- 各tool公式repositoryのLICENSE/README、GitHub repository metadata

## 10. 未実証
- 本環境でのREA、ghidra-mcp、各loaderのbuild/起動/接続
- Ghidra-SNESのCPY疑義の実行再現/修正効果
- 現Ghidra12とPCSX-Redux/aresのlive接続
- 実ROMに対する自動function recoveryのcoverage/精度
- 今回ROMの実機、全場面、未実行の別core検証
- 明示licenseのない候補の改変再配布許諾

記録では「source静的確認」「作者が報告する試験」「今回実際に実行した試験」を分ける。この区別と入力identityの固定は3機種共通で再利用できる。

