# Repo整理の検査

2026-10-11。基準main `ef273cb65301aef211c4bcce821fdabcc278dd56`。README、現在地、利用手順、コード/証拠/歴史の索引を整理した。新しいゲーム測定やROM生成ではない。

[現在地](../../../docs/CURRENT_STATUS.md) / [再現コマンド](../../../docs/USAGE.md)。

単体試験・記号検査・リンク検査はすべてexit 0。[verification.json](verification.json)と[checks](checks/)に記録した。元の1000ファイル、runtime/profile/既存結果の保持、変更対象と新規索引は `change-manifest.json` で識別する。過去のmanifestを今回の本文に書き換えていない。

旧入口4文書は[履歴](../../../docs/history/README.md)へ元byteで保存。旧partition保存validatorは入力が空でも0件成功になり得るため現在のquickcheckから除外し、必要な29 runsと私的入力を利用手順に明記した。historical validatorの現在treeでの不一致は、固定保存commitで確認する。

この検査はROM動作・実機timing・全場面・外部サイトの可用性を保証しない。エミュレータ再実行は行っていない。

## 今回の検査結果

| 検査 | 結果・範囲 |
| --- | --- |
| runtime | 194 tests成功 |
| root診断 | 118 tests成功 |
| 新しい案内checker | 15 tests成功。欠落/逃避path/禁止拡張子等の負例を含む |
| Gradius generator補助 | 自作BPS 4 tests成功、ROM依存7件はskip |
| bsnes fixture / OAM checker | 6 / 7 tests成功。エミュレータ未実行 |
| HiROM / unsigned multiply | 記号配置と算術の有限検査成功 |
| CLI入口 | 明示allowlist 33本のhelp/importが成功。処理全体の再現成功ではない |
| 元tree保持 | 1000 filesに欠落なし。992 files byte不変、変更8本はMarkdownのみ。旧入口4本の保存hashも一致 |

合計は344成功・7skip。これは351ケースのPython試験をまとめた数で、351ゲーム場面の確認ではない。既存runtime・profile・generator・patch・recipe・結果の実データは変更していない。旧段階のhash不一致は対応する固定commitを使う。

案内検査はinline Markdownのlocal/mainリンク・ATX見出し等に限定。外部サイトの可用性は検査していない。原ROM・ユーザーsave・stateを読み込まず、compiler/emulatorは起動しなかった。
