# 検査scriptの範囲

repo rootで `python3 scripts/check_repository.py` は文書のlocal link/anchor、案内の必須file、公開treeの禁止拡張子を検査する。stdlibのみ。外部サイトへアクセスせず、エミュレータを実行しない。自己試験は `python3 -m unittest discover -s scripts -p 'test_*.py'`。

旧 `check.sh`、`check-phase2a.sh`、`check-phase2b.sh` は別途用意する固定YamabukiとZigを使う初期段階専用。現行runtime/全成果の一括testではない。既存binaryやreferenceを保存した私的作業directoryへ `RUN_DIR` 等を指定し、[各段階の説明](../docs/history/RESEARCH_STAGES.md)を守る。

[現行の検査一覧](../docs/USAGE.md)。
