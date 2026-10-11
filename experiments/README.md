# 実験・実装の索引

[全体案内](../docs/REPOSITORY_GUIDE.md) / [実行方法](../docs/USAGE.md)。各directoryは入力・固定source・再現条件を持つ。名前が似ていても置換可能な実装ではない。

| Directory | 位置付け |
| --- | --- |
| [sa1-profile-runtime](sa1-profile-runtime/README.md) | 現行共通worker・profiles・自然job・公開/保存契約。今後のSA-1共通部の正本 |
| [gradius3-sa1-rom](gradius3-sa1-rom/README.md) | 固定した実ゲームOAM版の独立生成器と回帰基準 |
| [sa1-partition](sa1-partition/README.md) | 2つの固定した広いjob、保持状態、制御されたNMI境界。live全ゲーム移植ではない |
| [sa1-kernel](sa1-kernel/README.md) | 先行する個別kernel・CPU校正 |
| [sa1-resident](sa1-resident/README.md) | 値の寿命、所有権、状態常駐、ordered trace |
| [bsnes-sa1](bsnes-sa1/README.md) | 固定bsnes基盤と合成転送費用。emulator本体は別に用意 |
| [retro-re-tools-poc](retro-re-tools-poc/POC_2026-10-10.md) | 自作65816/SA-1の比較基準、native/Java環境の有限実測 |
| [ghidra-snes-poc](ghidra-snes-poc/GHIDRA_POC_2026-10-11.md) | Ghidra CPY幅の不一致、CPX対照、loaderの実測。意味解析が正しいという結果ではない |
| [rea-native-poc](rea-native-poc/README.md) | REA CLI/ELF解析、環境制約によるbridge未完了を記録 |

runtimeの `source/profile-harness-capture-v02.cpp` は旧capture再現用に残す。現行observerは `source/profile-harness.cpp`。各旧build/verify scriptを最新一括実行器とみなさない。
