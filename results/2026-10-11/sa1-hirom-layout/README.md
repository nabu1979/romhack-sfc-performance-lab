# HiROM → SA-1の限定的な配置設計

[結論と未対応gate](../../../docs/SA1_HIROM_LAYOUT_FEASIBILITY_2026-10-11.md)。

```sh
python3 experiments/sa1-profile-runtime/tools/check_hirom_layout.py
```

標準libraryだけの純粋な記号検査。ROMのinput pathを受け取らず、ROMを生成しない。8,388,608対象ROM address、4誤設定/範囲負例、262,144 BW-RAM page aliasを確認する。`check_result.json`は成功出力、`resource.json`は1core/90s/2GiB上限と実行結果、`provenance.json`はsource/checker識別。

成立するのは指定したMMC設定後のread内容対応。起動、通常.sfc自動検出、40–7D alias、save persistence、open-bus、timingやlive SA1移植は未検証。ROM/header編集を実施していないので、元byte同一性から除くべき将来patch箇所もまだ決定していない。
