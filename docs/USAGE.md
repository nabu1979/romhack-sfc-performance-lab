# 検査と再現の使い分け

[現在地](CURRENT_STATUS.md) / [コード案内](REPOSITORY_GUIDE.md)。以下の最初の節は **repo root** から実行する。Python 3の標準libraryを使う。検証環境はLinux/Python 3.12で、一部runner/checkerはUnix機能を使用する。単体試験の成功をエミュレータ/実機の再実行成功に読み替えない。

## 1. 公開repoだけで行う検査

```sh
python3 scripts/check_repository.py
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 -m unittest discover -s experiments/sa1-profile-runtime/tools -p 'test_*.py'
python3 -m unittest discover -s tools -p 'test_*.py'
python3 -m unittest discover -s experiments/gradius3-sa1-rom/tools -p 'test_rom_tools.py'
python3 -m unittest discover -s experiments/bsnes-sa1/research -p 'test_fixtures.py'
python3 -m unittest discover -s checkpoints/oam-output-equivalence-2026-10-09 -p 'test_*.py'
python3 experiments/sa1-profile-runtime/tools/check_hirom_layout.py
```

- runtimeは194件、root診断系は118件。両方が`tools`という名前なのでdirectoryを省略しない。
- Gradiusは11件中、ROMなしでは7件を明示skipし、4件の自作BPS試験だけを実行する。skipをROM成功に数えない。
- bsnesの6件はfixture生成側、OAMの7件は保存checker側の試験。どちらもエミュレータ実行ではない。
- HiROMは原本を入力しない記号検査。主要ROM窓8,388,608 address等を比較する。起動・save・timingは未検証。
- repo検査はMarkdownの相対リンク/見出しと現在mainへの同repoリンク、案内の必須file、禁止拡張子を検査する。外部URLの稼働、全自然言語の正しさ、ROM秘匿の完全な保証はしない。

最終整理時の実行記録は [repository-maintenance](../results/2026-10-11/repository-maintenance/README.md)。過去stageのテスト件数はその固定版の数値として残す。

## 2. 元ROMからGradius完成版を再生成

[Gradiusの生成手順](../experiments/gradius3-sa1-rom/README.md)。対象hashの本人提供日本版のみを入力し、別private出力へ生成する。Python generatorの再生成/BPS roundtripと、bsnesでの動作比較は別手順。元ROMを上書きしない。

## 3. 共通runtimeのエミュレータ再現

[共通runtimeの手順](../experiments/sa1-profile-runtime/README.md)へ進む。ROM、64-byte SPC IPL、承認済み固定bsnes source/objects/probeを私的に準備する。自動download/installは行わない。

| 再現CLI | 必要入力 | 得られるもの |
| --- | --- | --- |
| `reproduce_dynamic.py` | 最初の4本の指定名ROM directory、IPL、probe | 魂斗羅4動的入力とguard負例 |
| `reproduce_publication.py` | 同ROM directory、IPL、probe | 超魔界村の限定公開probe・NMI/IRQ・負対照 |
| `reproduce_six_title.py` | FF6/RS1、IPL、probe | 小leaf、source mapper、合成save契約 |
| `reproduce_natural_jobs.py` | FF6/RS1、IPL、probe | FF6初期4自然jobとRS1元CPU監査。RS1 worker比較は次行 |
| `reproduce_scatter_jobs.py` | RS1、IPL、probe | RS1自然4入力・境界・実行故障・証拠改変 |
| `reproduce_ff6_publication.py` | FF6、IPL、新phase対応probe | 5組10隔離入力と元CPUの有限NMI位相試験 |

出力には存在しない新しいprivate directoryを使う。原本hashを前後確認し、ユーザーsaveを実験入力にしない。1 processは1 core / nice +10 / 90秒 / 2GiBで、再現CLIは順番に実行する。既存記録を上書きしない。生成fixture/probeを完成ゲームROMとして配布しない。

## 4. 保存済み証拠を読む・再検査する

[結果索引](../results/README.md)から、報告・集計・provenance・実行resourceを組で読む。公開集計だけからprivate raw traceを復元したり、未観測を成功値で埋めたりしない。

歴史的manifestの対象は[固定版索引](history/RESEARCH_STAGES.md)で確認する。例えばpartitionの`verify_published_evidence.py`は現在treeのREADME/ROADMAP/guideが変わると不一致になる。これはそのmanifestを更新する理由ではない。固定treeの保存対象と照合する。

`verify_saved_evidence.py`、partitionの`verify_saved_isolated.py`、reuse/residentの`verify-existing`等はprivate ROM/dump/trace/旧buildを要求し、一部は集計を再書込みする。公開repoだけのread-only quickcheckには入れない。旧 `verify_saved_isolated.py` は空の入力でも0件の成功集計を作り得るため、元の29 runsが揃ったことを別途確認し、0件成功を検証済みと扱わない。address-auditのvalidatorは再現workspaceでanalyzerと生成JSONを同じdirectoryに置いて実行する。任意のPython scriptへ一括で`--help`を渡しても安全とは限らないため、上記の明示した入口を使う。

## 5. 先行Yamabukiを復元する

[歴史段階の索引](history/RESEARCH_STAGES.md)と[パッチ案内](../patches/README.md)へ。固定sourceとパッチ親のhash、段階ごとの参照binaryを守る。`scripts/check.sh`等は初期段階専用で、現行runtimeを一括検証しない。上流sourceへ適用する差分をこの研究repoへ適用しない。
