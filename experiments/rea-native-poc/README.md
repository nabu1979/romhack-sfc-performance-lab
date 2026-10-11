# REA 6.3.0 + Ghidra 12.1.4：自作 ELF 最小実証

## 結論

REA CLI の起動、および Ghidra による自作 x86-64 ELF の読み込み・自動解析までは確認できた。REA の bridge が必要とする一時的な Unix-domain socket は環境で拒否された。同じ実行を追加の実行許可付きで試しても EPERM が残ったため、REA が返す関数解析・逆コンパイル・raw byte mapping・snapshot・annotation lifecycle の実証は未完了である。

これを「REA による逆解析成功」とは扱わない。権限設定、別 transport、恒久 MCP 登録による迂回は行っていない。

## 入力と既存の正解

自作 native-fixture.c のみを使用。ゲーム ROM、商用バイナリ、ユーザーデータは使用していない。ELF は 11,264 bytes、SHA-256 は 8e72e408a879d6950ef9f0f5f295e8337ddf59369b283adb5936bc1d85b4e0f1。

既存 gcc/objdump/readelf 基準では evaluate は rotate_xor と choose_path を呼び、salt を読み、入力 0x1234 に対して 0xa5581c3d を返す。自作実行ファイル内の比較は exit 0 で終了済み。この既存基準は REA の検証結果とは区別する。ELF は debug symbols 付きで、stripped binary の能力評価ではない。公開パッケージには ELF 自体を含めない。

## 実行条件

- REA 6.3.0 npm package。npm --ignore-scripts による導入済みファイルを使用
- Ghidra 12.1.4、Temurin JDK 21.0.12.1+1、Node 24.19.0、Debian 13 x86-64
- 各実行は既存の bounded runner 経由：1 CPU affinity、nice 10、wall 90秒、RLIMIT_AS 2 GiB。上限の拡大なし
- RLIMIT_AS は各 process の仮想 address-space 制約であり、全 process 合計 RSS の上限ではない
- Node：--jitless --max-old-space-size=256。--no-expose-wasm はこの Node で拒否された
- Ghidra：heap 384 MiB、code cache 32 MiB、compressed class space 64 MiB、ActiveProcessorCount=1
- MALLOC_ARENA_MAX=2 で Java の仮想メモリ不足を解消
- 専用 HOME/XDG/TMPDIR と独立一時 project。REA と JDK の導入済みファイルは変更なし

REA 6.3.0 は Java 環境オプションを消去して起動するため、小メモリ flags は自作 Node preload から Java launch の argv にだけ加えた。これは resource-adapted CLI harness であり、stock 実行と分けて記録した。添付 adapter は再現用に path を環境変数へ一般化したもの。解析結果や入力 identity 検証を改変していない。

## 実測

- rea-help：未対応Nodeオプション --no-expose-wasm。exit 9、0.019 秒、最大 RSS 7.4 MiB
- rea-help-jitless：CLI help成功。exit 0、2.373 秒、最大 RSS 253.8 MiB
- rea-doctor：標準JDK probe失敗、Debian13 unsupported_host。exit 1、2.733 秒、最大 RSS 289.9 MiB
- java-default：標準JVM compressed class space 1GiB予約失敗。exit 1、0.019 秒、最大 RSS 13.0 MiB
- rea-inspect-adapted：小メモリJava flags追加。解析後bridgeコンパイル時にmetaspace mmap失敗。exit 1、25.495 秒、最大 RSS 416.4 MiB
- rea-inspect-arena2：MALLOC_ARENA_MAX=2追加でメモリ問題解消。Unix-domain socket作成拒否。exit 1、20.227 秒、最大 RSS 442.7 MiB
- rea-inspect-escalated：同一コマンドの許可済みescalationでもUnix-domain socket作成拒否。exit 1、20.125 秒、最大 RSS 431.7 MiB
- rea-binary-layout：bridge不要CLIだが外部Python依存未設定のためprovider_unavailable。exit 1、2.225 秒、最大 RSS 258.3 MiB
- python-packages：既存Pythonのpwntools/pyelftools/Unicorn未導入を確認。exit 0、0.252 秒、最大 RSS 15.8 MiB

最大 RSS は runner の子 process 計測値。すべて timeout なし。Ghidra の script failure は OS exit code だけでなく、REA error envelope、診断ログ、期待する snapshot の有無も確認した。

## 確認した失敗と制約

1. Stock JDK は compressed class space 1 GiB の予約に失敗した。REA doctor では java dependency failed。
2. Stock doctor は Debian 13 を unsupported_host と判定した。Ghidra platform/architecture/version/native decompiler checks 自体は通過した。環境を公式 supported host と主張しない。
3. 小メモリ flags のみでは REA bridge の javac 処理時に metaspace 64 MiB の mmap が失敗した。MALLOC_ARENA_MAX=2 を追加した試行ではその失敗は解消。
4. 最終失敗箇所は ReaGhidraBridge.serveUnixSocket → ServerSocketChannel.open → UnixDomainSockets.socket0。java.net.SocketException: Operation not permitted。追加実行許可でも同じ。
5. Ghidra ログには ghidra-snes Module.manifest の形式警告と DWARF の DW_OP_reg5 3件の回復不能報告が残る。自動解析成功ログがあるからといって解析情報が完全とは限らない。
6. 初回 JVM crash の診断ファイルが継承 cwd に自動出力された。専用 evidence directory に移し、以後の cwd と ErrorFile は /tmp に固定した。repository のソース変更はない。

## Source inspection でのみ確認した事項

REA 6.3.0 の配布物を読んだ結果であり、今回の live runtime 実証ではない。

- Ghidra provider の target architecture gate は x86/x86_64/arm/arm64。MIPS や 65C816/SA-1 を対応済みと解釈しない
- snapshot は target SHA-256/kind/format/architecture と provider identity/version/analysis profile に結びつく
- annotation などの metadata mutation 後は snapshot を invalidation し、保存/import を拒否する設計
- CLI は一回ごとに session を開閉する。関数名/comment の永続化を一回の CLI annotation から期待しない

対応する配布物内ファイルの SHA-256 は results.json に保存した。latest main の仕様とは混同していない。

## 再開条件と確認項目

ユーザーが許可した、private Unix-domain socket を利用できる環境で同一 fixture と同一 REA release を再検証する。その際も resources を広げず、まず inspect が Evidence を返すことを確認する。続いて function/decompile/read-bytes/address-to-file-offset を objdump/readelf と照合し、snapshot の保存・同一入力 replay・入力変更拒否・annotation 後 invalidation を実測する。今回これらは未実証。

## 公開範囲

自作 C source、再現用 resource adapter、aggregate JSON、hash、実測値のみ。ELF/ROM/memory dump/project/raw logs/一時認証 token/第三者 tool binaries は含めていない。成果物は自作の小さいテストケースに限定する。

参照：
- https://github.com/morluto/rea
- https://github.com/NationalSecurityAgency/ghidra
- https://adoptium.net/

## 独立 ELF layout CLI の追加試験

Ghidra bridge を使わない inspect-binary-layout も実行したが provider_unavailable で停止した。REA 6.3.0 のこの機能は内蔵単独 parser ではなく、REA_PWNTOOLS_PYTHON で指定した外部 Python に pwntools 4.15.0、pyelftools 0.33、Unicorn 2.1.2 を厳密一致で必要とする。既存 Python には 3 パッケージともなかった。追加インストールは行わず、readelf との layout 照合は未実証として残した。
