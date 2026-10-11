# 先行診断checker

rootのtoolsはYamabuki系のbottleneck/probe、場面再現、CPU counterfactual、guard、candidate、費用算術のcheckerと118件の単体試験。現在の共通SA-1 workerは [experiments/sa1-profile-runtime](../experiments/sa1-profile-runtime/README.md) に置く。

repo rootで:

```sh
python3 -m unittest discover -s tools -p 'test_*.py'
python3 tools/check_unsigned_multiply_contract.py
```

checker一つだけを別directoryへコピーせず、隣のimportとrepo内fixtureを保つ。後者は8-bit operandのゼロ拡張乗算・byte順だけの数値検査で、SA-1実行やhardware待ちを検証しない。

[対応する歴史段階](../docs/history/RESEARCH_STAGES.md) / [レシピ](../recipes/README.md) / [現行の全体利用手順](../docs/USAGE.md)。
