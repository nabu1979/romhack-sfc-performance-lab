# 魂斗羅palette候補の到達性追補

実装前の静的監査記録。[後続の実測結果](SA1_DYNAMIC_AND_PUBLICATION_CONTRACTS_2026-10-11.md)とは区別する。

2026-10-11 05:30 UTC。ROMのread-only追跡と既存900-frame結果の確認のみ。emulator実験、repo変更、phase/RAM pokeは実施していない。writerの1800-frame capture/bus observer作業と重複していない。

## 結論

元候補 $00:9A53–9A80 はpalette type2専用だった。通常初期化の参照を追った範囲でtype2使用箇所をまだ特定できず、待ち時間の延長だけで到達すると保証できない。代替として、実ROMの導入経路から参照されるtype3/4共通tail $00:9ACA–9B36 を確認した。Start入力で導入経路が省略されるため、入力なしcold bootでこのtailを観測するのが根拠ある次の実験候補。現時点では静的経路候補であり、未到達を合成fixtureの成功に置き換えてはいない。

## 900-frameの既存証拠

writer共有 sfc-dynamic-contracts-20261011/private/palette-initial.{state,wram,ppm}、resources/palette-initial-capture.json/log。0 calls、900frames、終了画面はwriter観測でSTAGE1開始表示。末尾WRAMを独立read-only確認すると$1200–127Fのpalette slotsはすべて0。DP$32=8、$34=1、$3A=0x01D3、$3C=1だった。これは終端時点の値であり、それ以前にslot type3/4がなかったという証明ではない。

既存入力はStartを240/300/600以降300frameおきに与えるrecipe。調査側から変更・実行はしていない。

## palette dispatcherと元46-byte leaf

source offsetsはheaderless ROM file offset、bank0ではCPU=$8000+offset。

1. 初期化入口$009982 (offset0x1982) はslot X=$1200を選ぶ。$009985はcaller指定Xで入る別入口。
2. $009985で$009971をcallし16-byte slotを0初期化。$009989 LDA $0000,Y; AND #$00FFでdescriptor byte0=typeをslot+0に入れる。Y++をslot+2に保存する。従ってslot pointerはdescriptorのspeed byteを指す。
3. $009995 (0x1995) は$1200–127Fを16-byte刻みで巡回し、slot+0が非ゼロなら$0099B3へ。
4. $0099C1の4-word tableはtype1→$99C9、type2→$9A19、type3→$9AA5、type4→$9A81。
5. type2入口$9A19はslot+4 progressをspeedに応じて加算する。整数部の差分が非ゼロのときだけ$9A4A JSL $009A53を反復する。従ってslotがtype2でも常にleafが呼ばれるわけではない。
6. $009A53へのliteral JSLはROM全体でoffset0x1A4Aの1箇所を確認。その他のcall/jump経路全般がないという証明ではない。

### type2 descriptorの現状

bank5 ROM offset0x28234 ($05:8234) に6-byte形のdescriptorがある: type2、speed0、WRAM start$2200、end$23E0。周辺には別table/dataが並ぶ。$8234/$8235への有効なコード参照を見つけられなかった。未使用残存の可能性はあるが、未使用と断定しない。

literal JSL $009982/$009985とJML $009982の周辺LDY即値から参照したdescriptorは、bank5解釈ではtype1/3/4だった。DBRの全call-path解析はしていないため「全ゲームでtype2未使用」の根拠にはしない。

## 通常の導入経路にあるtype3

mainstateはDP$32を$00:A377でtable-dispatchする。table $A38Aでstate2は$A403。

- $A403からDP$34によるsubstate table $A40Aへdispatch。
- substate入口$A455は$28|$2AのStart bit$1000を検査する。Start時はDP$42/$46を消し$AAB1へ進む。通常の導入描画処理をskipする経路。
- 後続substate$A4ABはMode7 matrix values $1E9E/$1EA4を加算し、$0100に達すると$A4CD LDY #$83F6; $A4D0 LDX #$1210; $A4D3 JSL $009985。
- descriptor $05:83F6 (ROM0x283F6): type3, speed$10, bank8 source$810C, WRAM destination$2260。
- $A4DFはslot$1210が0になるまで待ち、その後$A4E4 LDY #$83FC; $A4E7 LDX #$1210; $A4EA JSL $009985。
- descriptor $05:83FC (ROM0x283FC): type3, speed$10, bank8 source$8AF6, WRAM destination$2380。

現在のStart240等がこの経路を飛ばしている可能性がある。正確な起動frame到達時刻、操作なしで必ず到達することは未計測。推奨は「入力なしcold bootで$9ACAをcapture、通常導入のtype3実入力を得られるか確認」。新たにphase pokeで到達させた結果をnormal-play captureと呼ばない。

他のtype3/4参照も確認した: $00:ED64→$05:A7FF(type3)、$00:ED92→$05:A805(type4)、$00:EE1D→$05:A814(type3)、$00:EFA0→$05:A7F9(type3)。これらがゲーム上のどの場面かは動的未特定で、到達レシピとはしない。

## 代替kernel: $00:9ACA–9B36

source offsets0x1ACA–0x1B36 inclusive、109bytes、59命令site、全bytesを重複なくCFG解析、外部callなし、単一RTL。block SHA256 3ca4da51c4dc745ee4556ec1c23c2c20d6901f9eeec7c04abdfcdaf895ad4887。

結果JSON: [static CFG summary](../results/2026-10-11/sa1-dynamic-publication/contra-palette-cfg-summary.json)。

入口はtype3/4の共通tailであり、実ゲームではJSR/JSL直後ではない。上位$0099B3のJSL frameを最終RTLで返すtailなので、fixtureはこの入口へ通常のJSLを与えられるが、live置換時は元tail/frameとの整合を別確認する。

入口契約案:

- E=0、M16/X16、D=0、DBR=$05、decimal=0。
- Aはattenuation 0..31。
- Yはbank5 descriptor+1、つまりspeed byteの位置。
- Y+1 wordはbank8 source pointer、Y+3 wordはWRAM destination。
- 元WRAMのold paletteはreadしない。ROM paletteから計算してdestinationへ上書き。

処理:

- $9ACA–9AD8でattenuationと5bit/10bit shiftをDP$08/$0A/$0Cへ保存。
- $9ADAでdestination→X、$9ADDでROM source→A→Y。
- $9AE1–9AE7でDBR=$08。
- $9AE9でsource header wordをDP$02へ。
- $9AEE–9B2CでRGB各成分をattenuation分減算・0 clampし、$7E0000,Xに2bytesずつ書く。X/Yを2ずつ進め、DP$02を2減算しBPLで続く。
- $9B2E–9B36でDBR=$05、M16へ戻してRTL。

write集合はoutput paletteとDP$00–03/$08–0D。A/X/Y/Pが変化、DBRは明示5、D/Eは不変。A low byteは帰還時のLDA #$05により5、high byteは最後のcolor由来なので、比較はfull16-bit Aを含める。scratch$02の終了値も結果として比較する。

### countのoff-by-oneに注意

source headerはこの実例では奇数len−1。count Nが0<=N<$8000なら、実出力bytesは2*(floor(N/2)+1)。loopが最低1回実行されるため、単純にN bytesとしたり常にN+2 bytesとすると誤る。supported-profileでodd countだけ許可するならN+1 bytes。

実ROMで確認した導入descriptor:

- source$08:810C (ROM0x4010C) header=$001F、16colors/32bytes。source読取$08:810E–812D、dest$7E:2260–227F。
- source$08:8AF6 (ROM0x40AF6) header=$001F、16colors/32bytes。source読取$08:8AF8–8B17、dest$7E:2380–239F。
- 参考$08:8254 header=$005Fは48colors/96bytes、dest$23A0なら$23A0–23FF。

### adapter/guard案

- codeはrelative branchesだけなので内部absolute code relocation不要。
- long store operand0x1B21–23を$7E0000→$400000に限定relocate。
- DP scratchは現共通coreのI-RAM低位D=0を優先。absolute低位mixed-memory参照がないので、D=$6000は必要ない。scratchとmailbox/stack/workerの非重複を確認する。BW-windowへ置くD=$6000案も可能だが、不要なadapter変更を増やさない。
- DBR5/8はROM descriptor/source用に維持する。大域的なDBR40置換は禁止。
- descriptor readがROM内、source header+color payloadがbank8 ROMの許可範囲内、countが非負・奇数・上限内、destination+computed_output_bytesが許可WRAM span内でbank crossingしないことをread-onlyで事前にguardする。
- 実行後のwrite traceがdynamic declared rangeとDP scratchのみに収まることを別検証する。副作用observerのnoninterferenceを維持する。

この候補はまだ静的発見。実装段階で元ROM通常入力からcaptureし、同一入力のS-CPU/SA-1比較とdynamic-range negativeを完了するまでdynamic contract成功としない。

## 実装向け exact ABI追補

scratchのread-before-writeは0bytes。exact explicit scratch write-setは$00–03,$08–0Dの10bytes。readsはこの領域の各write後のみ。implicit stack writeは別枠で、$9AE5/$9B32の8-bit PHAがentry stack topの1byteをそれぞれ$08/$05で上書きし、直後のPLBでSを戻す。guardでstack transientをdata escapeと誤判定しない。

valid attenuation0..31、E0/M16/X16/decimal0、source count奇数非負、source/destination rangeがwrapしない前提のpre-RTL結果:

- D=entry D=0、DBR=$05、S=entry S。RTL後は標準JSL frame3bytesを消費する。
- X=destination+output_length。Y=source_base+output_lengthで、source payload start+lengthではない。
- A=(最後の生成color & $FF00)|$0005。
- PのM/X/decimal/N/Z/V=0、Iはentryを維持。Cは最後のsource blue component >= attenuation<<10の結果。厳密な比較では既存実CPU結果を優先する。
- scratch$00–01=最後のR|G、$02–03=$FFFF、$08–09=attenuation、$0A–0B=attenuation<<5、$0C–0D=attenuation<<10。
- entry A以外のA/X/Y破壊はdeclared。初期Xと初期scratch値はこのtail出力に影響しない。Y/DBRは上記ROM descriptor選択のinputである。

別途の1800-frame実測でも$9A53呼出は0だった。これは追加の未到達窓であり未使用証明にはしない。
