# ログの置換規則

source / recipe / raw numerical report / resource JSON / LICENSE / patch は原本 bytes を保持。
ログにある私有の絶対ディレクトリ接頭辞だけを UTF-8 の文字列置換した。
原本と配布版の byte count・SHA-256・置換回数は manifests/copy-provenance.json に収録。
数値、エラー、stack frame、行番号、相対ファイル名、改行、空ログは保持する。

プレースホルダー:
- <SECOND_TITLE_INPUTS>: 第二タイトルの私有入力・出力を置いたルート
- <GRADIUS_REPLAY>: 比較用 Gradius replay の私有ルート
- <PRIVATE_INPUTS>: その他の私有入力ルート
- <SOURCE>: prefix source checkout のルート
- <ZIG_TOOLCHAIN>: Zig 0.16.0 toolchain のルート
- <RESEARCH_ROOT>: 上記以外のローカル研究ルート

この一覧は論理的な意味だけを示す。元の絶対パスとの逆引き表は含めない。
元ログにあった途中からの文や短い出力も補完しない。
原本 SHA が配布版と違うログは置換によるものと確認できる。
同梱の SHA256SUMS は置換後 bytes を検証する。

配布外ファイルの名前・ハッシュ・byte count を JSON に記す箇所はあるが、
ROM/state/movie/memory dump/image/audio/executable の内容は収録しない。
パッケージ作成時に全ファイルを UTF-8 として読み返し、私有絶対パス文字列、
配布禁止拡張子、symlink、実行権限がないことを検査した。
