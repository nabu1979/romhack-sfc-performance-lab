# 次の開発を選ぶための課題

[現在地・完了条件](docs/CURRENT_STATUS.md) / [6タイトル表](docs/SA1_APPLICABILITY_MATRIX.md) / [利用手順](docs/USAGE.md)。6タイトルから処理退避の適用条件を把握する研究は有限な範囲で完了した。以下は未対応条件を閉じるための候補であり、自動的に実装を開始する作業一覧ではない。

## 適用したい改造・タイトルが決まったら

| 次の問い | 有限な完了判定 | 現在との違い |
| --- | --- | --- |
| FF6で共通workerを安全にlive接続できるか | 対象caller/consumerの所有権を固定し、workerを含む回収・公開・遅延/故障対照、代表入力の出力/ABIを照合 | 元CPUの公開試験から、実workerを含む移植へ進む |
| RS1 scatterをHDMAと共存させられるか | 対象tableの読み出し位相、最悪回収費用、期限超過時の拒否方針を定め、位相/負例を検査 | 隔離費用比較から、走査線consumerとのlive契約へ進む |
| FF6のHiROM配置を起動可能にできるか | 未保持40–7Dアクセスの扱い、reset前後MMC、patchのalias伝播、通常.sfcのheader判定を個別に確認 | 記号的ROM read関係から、bootstrap/board実装へ進む |
| FF6/RS1の元saveを守れるか | mapper別の全saveアクセス、8KiB容量/battery/alias、load/save/reload、非重複と故障を確認 | 合成save fixtureから、タイトルのsave adapterへ進む |
| 他の大きいjob形状を扱えるか | 入口/出口と実効ROM/RAM/MMIOを監査し、自然入力・全出力・転送込み費用・負例を比較 | 新しい形状/個別adapterの追加。既存小leafの成功だけで承認しない |

全ゲーム完成版を作る場合は、上の関連gateを組で閉じる。単にHiROMの配置式が通った、または小kernelが動いたという理由でlive builderの拒否条件を緩めない。

## 研究対象を広げる場合

特殊chip併用、別mapper、別CPU機種、実機校正は今回の6入力とは異なる条件を増やす。対応する入力・tool・完了範囲を別に定める。全場面網羅や全作品変換を今回の完了条件へ後付けしない。

## 維持するもの

- [Gradius実ゲームOAM版](docs/GRADIUS3_SA1_ROM_2026-10-11.md)と入力原本
- [共通runtime](experiments/sa1-profile-runtime/README.md)、受入拒否・負対照・旧profile回帰
- [集計証拠](results/README.md)と固定commitに結び付くmanifest
- [研究経緯](docs/history/README.md)と既存ソースの出典・ライセンス

改造で選べる計算の退避先を用意する目的は維持する。処理余裕や追加機能の量を未測定のまま約束しない。
