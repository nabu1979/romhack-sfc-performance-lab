// SPDX-License-Identifier: GPL-3.0-only
// Whole-ROM, cold-boot frontend for the pinned official bsnes core.
#include <sfc/sfc.hpp>
#undef platform
#undef internal
#include <fstream>
#include <iostream>
#include <vector>
#include <iterator>
#include <cmath>
#include <cstring>
#include <sstream>
struct Host : Emulator::Platform {
 std::vector<uint8_t> rom,manifest,ipl; unsigned frame=0,mask=0,w=0,h=0;
 std::vector<uint16_t> pixels; uint64_t samples=0,audio_hash=14695981039346656037ull; double energy=0;
 Host(const char* r,const char* m,const char* i) {
  for(auto pair:{std::make_pair(r,&rom),std::make_pair(m,&manifest),std::make_pair(i,&ipl)}){
   std::ifstream f(pair.first,std::ios::binary);pair.second->assign(std::istreambuf_iterator<char>(f),{});
  }
 }
 auto load(uint id,string,string,vector<string>) -> Load override {return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required) -> shared_pointer<vfs::file> override {
  if(name=="ipl.rom")return vfs::memory::file::open(ipl.data(),ipl.size());
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";return {};
 }
 auto videoFrame(const uint16* data,uint pitch,uint width,uint height,uint scale)->void override{
  frame++;w=width;h=height;pixels.resize(w*h);
  for(unsigned y=0;y<h;y++)memcpy(pixels.data()+y*w,(const char*)data+y*pitch,w*2);
 }
 auto audioFrame(const double* s,uint n)->void override{for(unsigned i=0;i<n;i++){energy+=s[i]*s[i];samples++;uint64_t bits;memcpy(&bits,s+i,8);for(unsigned n=0;n<8;n++){audio_hash^=(bits>>(8*n))&255;audio_hash*=1099511628211ull;}}}
 auto inputPoll(uint port,uint device,uint input)->int16 override{
  static const unsigned bits[]={0x800,0x400,0x200,0x100,0x8000,0x80,0x4000,0x40,0x20,0x10,0x2000,0x1000};
  return port==0 && input<12 && (mask&bits[input]);
 }
 uint64_t frameHash() const {uint64_t h=14695981039346656037ull;for(auto c:pixels){h^=c;h*=1099511628211ull;}return h;}
 void screenshot(const std::string& p){
  std::ofstream out(p,std::ios::binary);out<<"P6\n"<<w<<" "<<h<<"\n255\n";
  for(auto c:pixels){unsigned char rgb[]={(unsigned char)(((c>>10)&31)*255/31),(unsigned char)(((c>>5)&31)*255/31),(unsigned char)((c&31)*255/31)};out.write((char*)rgb,3);}
 }
};
#include <array>
#include <map>
#include <set>
static const unsigned mode[256]={9,13,9,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,6,7,7,18,12,5,12,12,0,4,4,2,3,13,1,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,7,7,7,18,12,5,12,12,4,4,4,2,12,13,9,24,21,6,6,16,12,10,12,12,3,0,0,1,22,15,14,25,21,7,7,18,12,5,12,12,1,4,4,2,12,13,0,24,6,6,6,16,12,10,12,12,19,0,0,1,22,15,14,25,7,7,7,18,12,5,12,12,20,4,4,2,22,13,23,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,7,7,8,18,12,5,12,12,0,4,4,2,11,13,11,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,7,7,8,18,12,5,12,12,4,4,5,2,11,13,9,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,14,7,7,18,12,5,12,12,17,4,4,2,11,13,9,24,6,6,6,16,12,10,12,12,0,0,0,1,22,15,14,25,0,7,7,18,12,5,12,12,20,4,4,2};
static const char* modeName[]={"absolute","absoluteLong","absoluteLongX","absolutePC","absoluteX","absoluteY","direct","directX","directY","immediate","immediateA","immediateX","implied","indexedIndirectX","indirect","indirectIndexedY","indirectLong","indirectLongPC","indirectLongY","indirectPC","indirectX","move","relative","relativeWord","stack","stackIndirect"};
static const char* opName[256]={"brk","ora","cop","ora","tsb","ora","asl","ora","php","ora","asl","phd","tsb","ora","asl","ora","bpl","ora","ora","ora","trb","ora","asl","ora","clc","ora","inc","tas","trb","ora","asl","ora","jsr","and","jsl","and","bit","and","rol","and","plp","and","rol","pld","bit","and","rol","and","bmi","and","and","and","bit","and","rol","and","sec","and","dec","tsa","bit","and","rol","and","rti","eor","wdm","eor","mvp","eor","lsr","eor","pha","eor","lsr","phk","jmp","eor","lsr","eor","bvc","eor","eor","eor","mvn","eor","lsr","eor","cli","eor","phy","tad","jml","eor","lsr","eor","rts","adc","per","adc","stz","adc","ror","adc","pla","adc","ror","rtl","jmp","adc","ror","adc","bvs","adc","adc","adc","stz","adc","ror","adc","sei","adc","ply","tda","jmp","adc","ror","adc","bra","sta","brl","sta","sty","sta","stx","sta","dey","bit","txa","phb","sty","sta","stx","sta","bcc","sta","sta","sta","sty","sta","stx","sta","tya","sta","txs","txy","stz","sta","stz","sta","ldy","lda","ldx","lda","ldy","lda","ldx","lda","tay","lda","tax","plb","ldy","lda","ldx","lda","bcs","lda","lda","lda","ldy","lda","ldx","lda","clv","lda","tsx","tyx","ldy","lda","ldx","lda","cpy","cmp","rep","cmp","cpy","cmp","dec","cmp","iny","cmp","dex","wai","cpy","cmp","dec","cmp","bne","cmp","cmp","cmp","pei","cmp","dec","cmp","cld","cmp","phx","stp","jmp","cmp","dec","cmp","cpx","sbc","sep","sbc","cpx","sbc","inc","sbc","inx","sbc","nop","xba","cpx","sbc","inc","sbc","beq","sbc","sbc","sbc","pea","sbc","inc","sbc","sed","sbc","plx","xce","jsr","sbc","inc","sbc"};
static const char* lengths="222222221M1133342222222213113334324222221M1133342222222213113334122232221M1133342222322213114334123222221M1133342222222213113334223222221M1133342222222213113334X2X222221M1133342222222213113334X22222221M1133342222222213113334X22222221M1133342222322213113334";
struct Site {uint64_t count=0; unsigned op=0,arg=0; std::string dis; std::set<unsigned> effective,pointer,aval;unsigned xmin=0xffff,xmax=0,ymin=0xffff,ymax=0,smin=0xffff,smax=0;};
static const bool fast_guarded = getenv("SFC_FAST_GUARDED") != nullptr;
static std::map<std::array<unsigned,5>,Site> sites;
static std::map<std::array<unsigned,3>,uint64_t> edges;
static unsigned region=0,previousOp=0,previousPC=0,previousRegion=0;
static std::vector<unsigned> interrupts;
static const std::vector<uint8_t>* auditROM;
static unsigned peek(SuperFamicom::CPU&c,unsigned a){a&=0xffffff;auto&s=SuperFamicom::sa1;if((a&0xfe0000)==0x7e0000)return c.wram[a&0x1ffff];if(!(a&0x400000)&&(a&0xffff)<0x2000)return c.wram[a&0x1fff];if((a&0xfe0000)==0x400000)return s.bwram.data()[a&0x1ffff];if(!(a&0x400000)&&(a&0xe000)==0x6000)return s.bwram.data()[a&0x1fff];if(!(a&0x400000)&&(a&0xf800)==0x3000)return s.iram.data()[a&0x7ff];if(a&0x8000){unsigned p=((a>>16)&0x7f)*0x8000+(a&0x7fff);return SuperFamicom::cartridge.has.SA1?s.rom.readCPU(p,0):SuperFamicom::cartridge.rom.read(p,0);}return 0;}
static unsigned word(SuperFamicom::CPU&c,unsigned a){return peek(c,a)|(peek(c,a+1)<<8);}
static unsigned lng(SuperFamicom::CPU&c,unsigned a){return word(c,a)|(peek(c,a+2)<<16);}
static void auditCPU(SuperFamicom::CPU&c,bool before){
 if(fast_guarded)return;
 if(!before){
  if(previousOp==0x20||previousOp==0x22||previousOp==0x4c||previousOp==0x5c||previousOp==0x6c||previousOp==0x7c||previousOp==0xdc||previousOp==0xfc)edges[{previousRegion,previousPC,c.r.pc.d}]++;
  if(previousOp==0x40){if(!interrupts.empty()){region=interrupts.back();interrupts.pop_back();}else region=0;}
  return;
 }
 unsigned pc=c.r.pc.d,p=(uint8_t)c.r.p,op=peek(c,pc);previousPC=pc;previousOp=op;
 if(pc==0x8223){interrupts.push_back(region);region=1;}
 if(pc==0x829e)region=2;
 if(pc==0x82a2)region=3;
 previousRegion=region;
 unsigned n=lengths[op];n=n=='M'?(p&32?2:3):n=='X'?(p&16?2:3):n-'0';unsigned arg=0;for(unsigned i=1;i<n;i++)arg|=peek(c,(pc&0xff0000)|((pc+i)&0xffff))<<((i-1)*8);
 auto &v=sites[{region,pc,p,c.r.b,c.r.d.w}];v.count++;v.op=op;v.arg=arg;
 if(v.dis.empty())v.dis=c.disassemble().data();
 v.xmin=std::min(v.xmin,(unsigned)c.r.x.w);v.xmax=std::max(v.xmax,(unsigned)c.r.x.w);v.ymin=std::min(v.ymin,(unsigned)c.r.y.w);v.ymax=std::max(v.ymax,(unsigned)c.r.y.w);v.smin=std::min(v.smin,(unsigned)c.r.s.w);v.smax=std::max(v.smax,(unsigned)c.r.s.w);
 unsigned a=~0u,ptr=~0u,x=c.r.x.w,y=c.r.y.w,d=c.r.d.w,b=c.r.b<<16;
 switch(mode[op]){case 0:a=b+arg;break;
case 4:a=b+arg+x;break;
case 5:a=b+arg+y;break;
case 1:a=arg;break;
case 2:a=arg+x;break;
case 6:a=(d+arg)&0xffff;break;
case 7:a=(d+arg+x)&0xffff;break;
case 8:a=(d+arg+y)&0xffff;break;
case 13:ptr=(d+arg+x)&0xffff;a=b+word(c,ptr);break;
case 14:ptr=(d+arg)&0xffff;a=b+word(c,ptr);break;
case 15:ptr=(d+arg)&0xffff;a=b+word(c,ptr)+y;break;
case 16:ptr=(d+arg)&0xffff;a=lng(c,ptr);break;
case 18:ptr=(d+arg)&0xffff;a=lng(c,ptr)+y;break;
case 19:ptr=arg;a=(pc&0xff0000)+word(c,ptr);break;
case 20:ptr=(pc&0xff0000)+((arg+x)&0xffff);a=(pc&0xff0000)+word(c,ptr);break;
case 17:ptr=arg;a=lng(c,ptr);break;
case 24:a=(c.r.s.w+arg)&0xffff;break;
case 25:ptr=(c.r.s.w+arg)&0xffff;a=b+word(c,ptr)+y;break;}
 if(a!=~0u)v.effective.insert(a&0xffffff);if(ptr!=~0u)v.pointer.insert(ptr&0xffffff);
 if(op==0x5b||op==0x2b||op==0xab||op==0x8b||op==0x0b||op==0x54||op==0x44)v.aval.insert(c.r.a.w);
}
static void dumpAudit(const std::string&out){
 std::ofstream f(out+".audit.tsv");f<<"region\tpc\tp\tdbr\td\tcount\top\targ\tmode\txmin\txmax\tymin\tymax\tsmin\tsmax\teffective\tpointer\taval\tdisassembly\n";
 for(auto &row:sites){auto k=row.first;auto &v=row.second;for(auto i:k)f<<std::hex<<i<<"\t";f<<std::dec<<v.count<<"\t"<<std::hex<<v.op<<"\t"<<v.arg<<"\t"<<modeName[mode[v.op]]<<"\t"<<v.xmin<<"\t"<<v.xmax<<"\t"<<v.ymin<<"\t"<<v.ymax<<"\t"<<v.smin<<"\t"<<v.smax<<"\t";for(auto a:v.effective)f<<a<<",";f<<"\t";for(auto a:v.pointer)f<<a<<",";f<<"\t";for(auto a:v.aval)f<<a<<",";f<<"\t"<<v.dis<<"\n";}
 std::ofstream g(out+".edges.tsv");g<<"region\tsource\ttarget\tcount\n";for(auto kv:edges){for(auto i:kv.first)g<<std::hex<<i<<"\t";g<<std::dec<<kv.second<<"\n";}
}


static std::vector<uint8_t> migration_before;static std::vector<unsigned> migration_regs;static uint64_t migration_checks=0,migration_bad=0;
static std::vector<unsigned> migregs(SuperFamicom::CPU&c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(unsigned)c.r.b,(unsigned)(uint8_t)c.r.p,(unsigned)c.r.e};}
static void checkMigration(SuperFamicom::CPU&c){if(c.r.pc.d==0x81c2&&c.r.d.w<0x6000){migration_before.assign(c.wram,c.wram+0x20000);migration_regs=migregs(c);}if(c.r.pc.d==0x3600&&!migration_before.empty()){migration_checks++;for(unsigned a=0;a<0x20000;a++){if(a>=migration_regs[3]-9&&a<=migration_regs[3])continue;auto v=migration_before[a];if((a==0x1a05||a==0x1a45||a==0x1f05||a==0x1a62)&&(v==0x7e||v==0x7f))v-=0x3e;if(SuperFamicom::sa1.bwram.data()[a]!=v)migration_bad++;}auto r=migregs(c);migration_regs[4]+=0x6000;for(unsigned i=0;i<r.size();i++)if(r[i]!=migration_regs[i])migration_bad++;migration_before.clear();}}
static unsigned peek(SuperFamicom::SA1&c,unsigned a){a&=0xffffff;if((a&0xfe0000)==0x400000)return c.bwram.data()[a&0x1ffff];if(!(a&0x400000)&&(a&0xe000)==0x6000)return c.bwram.data()[a&0x1fff];if(!(a&0x400000)&&(a&0xf800)==0)return c.iram.data()[a&0x7ff];if(!(a&0x400000)&&(a&0xf800)==0x3000)return c.iram.data()[a&0x7ff];if(a&0x8000)return c.rom.readSA1(a,0);return 0;}
static unsigned word(SuperFamicom::SA1&c,unsigned a){return peek(c,a)|(peek(c,a+1)<<8);}
static unsigned lng(SuperFamicom::SA1&c,unsigned a){return word(c,a)|(peek(c,a+2)<<16);}
static uint64_t mixed_context_bad=0;
template<class C> static void checkMixed(C&c){unsigned pc=c.r.pc.d;if((pc==0x119400||pc==0x319400)&&(((uint8_t)c.r.p&0x30)||c.r.b!=1||c.r.d.w!=0x6000))mixed_context_bad++;for(unsigned bank:{0x11u,0x31u})for(unsigned operand:{0u,2u,3u})if(pc==(bank<<16|0x9200u+operand*0x20u)){unsigned address=c.r.y.w+operand;if(((uint8_t)c.r.p&0x30)||c.r.b!=1||address==0x1fff)mixed_context_bad++;}}
static bool resident_active=false;static std::map<unsigned,uint64_t> sa1_escape;static unsigned lastsa1pc=0;static std::map<std::pair<unsigned,unsigned>,uint64_t> escape_edges;
static void auditSA1(SuperFamicom::SA1&c){if(!resident_active)return;checkMixed(c);unsigned pc=c.r.pc.d,p=(uint8_t)c.r.p,op=peek(c,pc),region=4;if(pc>=0x400&&pc<0x46e)return;if(!((pc>=0x208000&&pc<0x300000&&(pc&0x8000))||(pc>=0x118400&&pc<0x11841e)||(pc>=0x118b00&&pc<0x118b14)||(pc>=0x319000&&pc<0x319300)||(pc>=0x319400&&pc<0x31941a))){sa1_escape[pc]++;escape_edges[{lastsa1pc,pc}]++;if(pc>=0x100000)return;}
 if(fast_guarded)return;
 unsigned n=lengths[op];n=n=='M'?(p&32?2:3):n=='X'?(p&16?2:3):n-'0';unsigned arg=0;for(unsigned i=1;i<n;i++)arg|=peek(c,(pc&0xff0000)|((pc+i)&0xffff))<<((i-1)*8);
 auto &v=sites[{region,pc,p,c.r.b,c.r.d.w}];v.count++;v.op=op;v.arg=arg;
 
 v.xmin=std::min(v.xmin,(unsigned)c.r.x.w);v.xmax=std::max(v.xmax,(unsigned)c.r.x.w);v.ymin=std::min(v.ymin,(unsigned)c.r.y.w);v.ymax=std::max(v.ymax,(unsigned)c.r.y.w);v.smin=std::min(v.smin,(unsigned)c.r.s.w);v.smax=std::max(v.smax,(unsigned)c.r.s.w);
 unsigned a=~0u,ptr=~0u,x=c.r.x.w,y=c.r.y.w,d=c.r.d.w,b=c.r.b<<16;
 switch(mode[op]){case 0:a=b+arg;break;
case 4:a=b+arg+x;break;
case 5:a=b+arg+y;break;
case 1:a=arg;break;
case 2:a=arg+x;break;
case 6:a=(d+arg)&0xffff;break;
case 7:a=(d+arg+x)&0xffff;break;
case 8:a=(d+arg+y)&0xffff;break;
case 13:ptr=(d+arg+x)&0xffff;a=b+word(c,ptr);break;
case 14:ptr=(d+arg)&0xffff;a=b+word(c,ptr);break;
case 15:ptr=(d+arg)&0xffff;a=b+word(c,ptr)+y;break;
case 16:ptr=(d+arg)&0xffff;a=lng(c,ptr);break;
case 18:ptr=(d+arg)&0xffff;a=lng(c,ptr)+y;break;
case 19:ptr=arg;a=(pc&0xff0000)+word(c,ptr);break;
case 20:ptr=(pc&0xff0000)+((arg+x)&0xffff);a=(pc&0xff0000)+word(c,ptr);break;
case 17:ptr=arg;a=lng(c,ptr);break;
case 24:a=(c.r.s.w+arg)&0xffff;break;
case 25:ptr=(c.r.s.w+arg)&0xffff;a=b+word(c,ptr)+y;break;}
 if(a!=~0u)v.effective.insert(a&0xffffff);if(ptr!=~0u)v.pointer.insert(ptr&0xffffff);
 if(op==0x5b||op==0x2b||op==0xab||op==0x8b||op==0x0b||op==0x54||op==0x44)v.aval.insert(c.r.a.w);
}
static bool publishing=false;static unsigned oambytes=0,palbytes=0;static uint64_t publications=0,publication_bad=0,publication_byte_bad=0;static std::ofstream publication_trace;
static uint64_t vram_bw_bytes=0,vram_bw_byte_bad=0,vram_original_wram_bytes=0;
static void observeDMA(unsigned a,uint8_t b,uint8_t data){
 if(resident_active&&SuperFamicom::cartridge.has.SA1&&(b==0x18||b==0x19)){
  if((a&0xfe0000)==0x7e0000){static unsigned previous=~0u;if(a!=previous+1&&a!=previous){auto& c=SuperFamicom::cpu;std::cerr<<"original-WRAM VRAM DMA source="<<std::hex<<a<<" pc="<<c.r.pc.d<<" x="<<c.r.x.w<<" y="<<c.r.y.w<<" a="<<c.r.a.w<<"\n";}previous=a;vram_original_wram_bytes++;}
  if((a&0xfe0000)==0x400000){vram_bw_bytes++;if(SuperFamicom::sa1.bwram.data()[a&0x1ffff]!=data)vram_bw_byte_bad++;}
 }
 if(!publishing)return;if(b==4)oambytes++;else if(b==0x22)palbytes++;else return;if((a&0xfe0000)!=0x400000||SuperFamicom::sa1.bwram.data()[a&0x1ffff]!=data)publication_byte_bad++;}
static std::ofstream updates;
static uint64_t objectHash(const uint8_t* b){uint64_t h=14695981039346656037ull;for(unsigned i=0x200;i<0x1800;i++){h^=b[i];h*=1099511628211ull;}return h;}
static uint64_t ops=0,saops=0,accepted=0,completed=0,dispatch=0,oam=0;static unsigned frame=0;static std::ofstream trace;
static std::ofstream demo_exits,demo_starts,demo_consumes;
static void observeDemoEvent(unsigned pc,unsigned a,bool sa){
 if(pc!=0xc203&&pc!=0x20c203&&pc!=0xc1a8&&pc!=0x20c1a8&&pc!=0xc1ff&&pc!=0x20c1ff)return;
 auto* b=SuperFamicom::cartridge.has.SA1?SuperFamicom::sa1.bwram.data():SuperFamicom::cpu.wram;
 auto w=[&](unsigned x){return (unsigned)(b[x]|b[x+1]<<8);};
 if(b[0x32]!=2)return;
 if((pc&0xffff)==0xc1ff){demo_consumes<<frame<<","<<completed<<","<<w(0x4c)<<","<<w(0x1c00)<<","<<w(0x1c06)<<"\n";return;}
 if((pc&0xffff)==0xc1a8){demo_starts<<frame<<","<<sa<<","<<w(0x4c)<<","<<a<<"\n";return;}
 demo_exits<<frame<<","<<sa<<","<<w(0x4c)<<","<<w(0x86)<<","<<w(0x70)<<","<<w(0x1c00)<<","<<w(0x1c06)<<","<<w(0x78)<<","<<(w(0x70)==6?"script_zero":w(0x70)>=8?"death_or_lifecycle":"unexpected")<<"\n";
}
static void observeCPU(SuperFamicom::CPU& c,bool before){auditCPU(c,before);if(!before)return;observeDemoEvent(c.r.pc.d,c.r.a.w,false);if(SuperFamicom::cartridge.has.SA1){checkMigration(c);checkMixed(c);}if(c.r.d.w>=0x6000)resident_active=true;ops++;if(SuperFamicom::cartridge.has.SA1&&c.r.pc.d==0x8554){publishing=true;oambytes=palbytes=0;}if(c.r.pc.d==0x859b&&publishing){publications++;publication_bad+=(oambytes!=544||palbytes!=512);publication_trace<<frame<<","<<oambytes<<","<<palbytes<<","<<publication_byte_bad<<"\n";publishing=false;}if(c.r.pc.d==0x829e)accepted++;if(c.r.pc.d==0x82ba){completed++;auto* b=SuperFamicom::cartridge.has.SA1?SuperFamicom::sa1.bwram.data():c.wram;updates<<frame<<","<<completed<<","<<(unsigned)b[0x32]<<","<<(unsigned)b[0x34]<<","<<(unsigned)b[0x70]<<","<<(unsigned)b[0x86]<<","<<(unsigned)(b[0x78]|b[0x79]<<8)<<","<<objectHash(b)<<"\n";}if(ops<600 || (ops%1000000)==0 || c.r.pc.d==0x3600 || c.r.pc.d==0x81c2 || c.r.pc.d==0x829e)trace<<frame<<","<<std::hex<<c.r.pc.d<<","<<c.r.a.w<<","<<c.r.s.w<<","<<c.r.d.w<<","<<(unsigned)c.r.b<<","<<(unsigned)(uint8_t)c.r.p<<"\n";}
static void observeSA1(SuperFamicom::SA1& s,bool before){if(before){observeDemoEvent(s.r.pc.d,s.r.a.w,true);auditSA1(s);lastsa1pc=s.r.pc.d;saops++;if(s.r.pc.d==0x20878e)dispatch++;if(s.r.pc.d==0x208ef1)oam++;}}
int main(int argc,char**argv){if(argc<7)return 2;Host host(argv[1],argv[2],argv[3]);unsigned frames=std::stoul(argv[4]);std::string out=argv[5];std::vector<unsigned> masks(frames);std::ifstream input(argv[6]);unsigned f,m;while(input>>f>>m)if(f<frames)masks[f]=m;
Emulator::platform=&host;SuperFamicom::Interface core;
for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})core.configure(key,"false");
if(!core.configure("System/Serialization/Method","Strict"))return 11;
core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
if(argc>7){std::ifstream statefile(argv[7],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(statefile)),{});serializer state(b.data(),b.size());if(!core.unserialize(state))return 6;}
std::ofstream scenes(out+".scenes.csv");scenes<<"frame,state,substate,stage,busy,hdma,pause,world_timer,main_substate,accepted,completed,sa1_dispatch,framebuffer_hash,audio_samples,cpu_pc,sa1_pc,demo_selector,demo_cursor,demo_remaining,demo_exit,global_frame\n";
demo_consumes.open(out+".demo-consumes.csv");demo_consumes<<"frame,completed_before,selector,cursor,remaining\n";demo_starts.open(out+".demo-starts.csv");demo_starts<<"frame,sa1,selector,script_root\n";demo_exits.open(out+".demo-exits.csv");demo_exits<<"frame,sa1,selector,stage,substate,cursor,remaining,world_timer,reason\n";updates.open(out+".updates.csv");updates<<"frame,completed,main,phase,substate,stage,world_timer,object_hash\n";publication_trace.open(out+".publication.csv");SuperFamicom::cpu.researchDMAWrite=getenv("SFC_OBSERVER_OFF")?nullptr:observeDMA;trace.open(out+".trace.csv");SuperFamicom::cpu.researchInstruction=getenv("SFC_OBSERVER_OFF")?nullptr:observeCPU;SuperFamicom::sa1.researchEnabled=true;SuperFamicom::sa1.researchInstruction=getenv("SFC_OBSERVER_OFF")?nullptr:observeSA1;
std::set<unsigned> captured_timers;
std::ofstream enemies(out+".enemies.csv");enemies<<"frame,timer128a,script_cc,stage,enemies\n";
std::ofstream bubble(out+".bubble.csv");bubble<<"frame,world_timer,stage,demo_exit_state38,timer128a,bg1_h,bg1_v,bg2_h,bg2_v,type37_count,type38_count,objects\n";
std::ofstream options(out+".options.csv");options<<"frame,fields,objects\n";
std::ofstream gameplay(out+".gameplay.csv");gameplay<<"frame,main,substate,stage,world_timer,player_state,player_x,player_y,shield_hp,shield_type,boss_type,boss_hp,boss_timeout,clear\n";
std::ofstream menu(out+".menu.csv");menu<<"frame,main,phase,menu_state,preset,edit_column,edit_phase,shield,loadout\n";
std::ofstream driven(out+".driven-inputs.txt");
serializer saved_state;unsigned save_video_frames=0;uint64_t save_updates=0,save_accepted=0,save_audio=0,save_sa1_cycles=0;
for(frame=0;frame<frames;frame++){host.mask=masks[frame];if(getenv("SFC_AUTO_OPTIONS")){auto* b=SuperFamicom::cartridge.has.SA1?SuperFamicom::sa1.bwram.data():SuperFamicom::cpu.wram;auto word=[&](unsigned a){return unsigned(b[a]|b[a+1]<<8);};if(word(0x32)==4&&word(0x70)==6&&!word(0x66)){int px=word(0x20a),py=word(0x20e),tx=128,ty=128;unsigned best=~0u;bool capsule=false;for(unsigned s=0x8c0;s<0x1200;s+=0x40){if(word(s+0x10)!=5)continue;int x=int16_t(word(s+0xa)),y=int16_t(word(s+0xe));if(x<0||x>256||y<32||y>224)continue;unsigned d=abs(x-px)+abs(y-py);if(d<best){best=d;tx=x;ty=y;capsule=true;}}if(!capsule){best=~0u;for(unsigned s=0x8c0;s<0x1200;s+=0x40){unsigned t=word(s+0x10);if(!t||t==5||t==6)continue;int x=int16_t(word(s+0xa)),y=int16_t(word(s+0xe));if(x<px+8||x>280||y<32||y>224)continue;unsigned d=x-px+abs(y-py);if(d<best){best=d;ty=y;}}}host.mask=0x8000;if(px<tx-2)host.mask|=0x100;if(px>tx+2)host.mask|=0x200;if(py<ty-2)host.mask|=0x400;if(py>ty+2)host.mask|=0x800;if(word(0xb0)==5&&(frame&1))host.mask|=word(0xae);}}driven<<frame<<" "<<host.mask<<"\n";if(getenv("SFC_ASSIST_INVULN")){auto* a=SuperFamicom::cartridge.has.SA1?SuperFamicom::sa1.bwram.data():SuperFamicom::cpu.wram;if(a[0x32]==4 && a[0x70]==6){a[0xd4]=1;a[0xd5]=0;if(frame==0)std::cerr<<"ASSISTED ONLY: player death-inhibition D4=1; boss HP and clear event untouched\n";}}core.run();
// A portable save must stop every core at an instruction boundary. Keep all
// observers active during strict synchronization, and include any resulting
// events in the final frame's observation rather than leaving an unlogged gap.
if(frame+1==frames){auto vf=host.frame;auto u=completed,ac=accepted,audio=host.samples,cycles=SuperFamicom::sa1.researchCycles;saved_state=core.serialize();save_video_frames=host.frame-vf;save_updates=completed-u;save_accepted=accepted-ac;save_audio=host.samples-audio;save_sa1_cycles=SuperFamicom::sa1.researchCycles-cycles;}
auto* b=SuperFamicom::cartridge.has.SA1?SuperFamicom::sa1.bwram.data():SuperFamicom::cpu.wram;scenes<<frame<<","<<(unsigned)b[0x32]<<","<<(unsigned)b[0x70]<<","<<(unsigned)b[0x86]<<","<<(unsigned)b[0x3c]<<","<<SuperFamicom::cpu.hdmaEnable()<<","<<(unsigned)b[0x66]<<","<<(unsigned)(b[0x78]|b[0x79]<<8)<<","<<(unsigned)b[0x34]<<","<<accepted<<","<<completed<<","<<dispatch<<","<<host.frameHash()<<","<<host.samples<<","<<SuperFamicom::cpu.r.pc.d<<","<<SuperFamicom::sa1.r.pc.d<<","<<(unsigned)(b[0x4c]|b[0x4d]<<8)<<","<<(unsigned)(b[0x1c00]|b[0x1c01]<<8)<<","<<(unsigned)(b[0x1c06]|b[0x1c07]<<8)<<","<<(unsigned)(b[0x38]|b[0x39]<<8)<<","<<(unsigned)(b[0x3a]|b[0x3b]<<8)<<"\n";bubble<<frame;for(unsigned a:{0x78u,0x86u,0x38u,0x128au})bubble<<","<<(unsigned)(b[a]|b[a+1]<<8);auto& ppu=SuperFamicom::ppu;bubble<<","<<(unsigned)ppu.bg1.io.hoffset<<","<<(unsigned)ppu.bg1.io.voffset<<","<<(unsigned)ppu.bg2.io.hoffset<<","<<(unsigned)ppu.bg2.io.voffset;unsigned count37=0,count38=0;for(unsigned slot=0x8c0;slot<0x1200;slot+=0x40){unsigned type=b[slot+0x10]|b[slot+0x11]<<8;count37+=type==0x37;count38+=type==0x38;}bubble<<","<<count37<<","<<count38<<",";for(unsigned slot=0x8c0;slot<0x1200;slot+=0x40){unsigned type=b[slot+0x10]|b[slot+0x11]<<8;if(type>=0x36&&type<=0x39)bubble<<std::hex<<slot<<":"<<type<<":"<<(unsigned)(b[slot+0x12]|b[slot+0x13]<<8)<<":"<<(unsigned)(b[slot+0xa]|b[slot+0xb]<<8)<<":"<<(unsigned)(b[slot+0xe]|b[slot+0xf]<<8)<<";";}bubble<<std::dec<<"\n";enemies<<frame<<","<<(unsigned)(b[0x128a]|b[0x128b]<<8)<<","<<(unsigned)(b[0xcc]|b[0xcd]<<8)<<","<<(unsigned)b[0x86]<<",";for(unsigned slot=0x8c0;slot<0x1200;slot+=0x40){unsigned type=b[slot+0x10]|b[slot+0x11]<<8;if(type)enemies<<std::hex<<slot<<":"<<type<<":"<<(unsigned)(b[slot+0x12]|b[slot+0x13]<<8)<<":"<<(unsigned)(b[slot+6]|b[slot+7]<<8)<<":"<<(unsigned)(b[slot+0xa]|b[slot+0xb]<<8)<<":"<<(unsigned)(b[slot+0xe]|b[slot+0xf]<<8)<<";";}enemies<<std::dec<<"\n";if(frame%120==0)host.screenshot(out+".frame-"+std::to_string(frame)+".ppm");unsigned timer=b[0x128a]|b[0x128b]<<8;bool capture=(b[0x86]==1)&&((timer%100==0)||timer==1198||timer==1216||timer==1250||timer==1563||timer==3624||timer==3632)&&captured_timers.insert(timer).second;if(capture){std::string key=out+".timer-"+std::to_string(timer);host.screenshot(key+".ppm");std::ofstream tv(key+".vram",std::ios::binary);tv.write((char*)SuperFamicom::ppu.vram.data,65536);std::ofstream tr(key+".ram",std::ios::binary);tr.write((char*)b,131072);}options<<frame<<",";for(unsigned a=0x80;a<0xe0;a+=2)options<<std::hex<<a<<":"<<(unsigned)(b[a]|b[a+1]<<8)<<";";options<<",";for(unsigned slot=0x200;slot<=0x340;slot+=0x40){options<<std::hex<<slot;for(unsigned off:{0xau,0xeu,0x10u,0x12u,0x26u,0x36u})options<<":"<<(unsigned)(b[slot+off]|b[slot+off+1]<<8);options<<";";}options<<std::dec<<"\n";gameplay<<frame;for(unsigned a:{0x32u,0x70u,0x86u,0x78u,0x212u,0x20au,0x20eu,0x346u,0x350u,0x8d0u,0x8c6u,0x8f6u,0xceu})gameplay<<","<<(unsigned)(b[a]|b[a+1]<<8);gameplay<<"\n";menu<<frame<<","<<(unsigned)b[0x32]<<","<<(unsigned)b[0x34]<<","<<(unsigned)(b[0x1500]|b[0x1501]<<8)<<","<<(unsigned)(b[0x1504]|b[0x1505]<<8)<<","<<(unsigned)(b[0x1508]|b[0x1509]<<8)<<","<<(unsigned)(b[0x1516]|b[0x1517]<<8)<<","<<(unsigned)(b[0x1506]|b[0x1507]<<8)<<",";for(unsigned n=0x150a;n<0x1516;n++)menu<<std::hex<<(unsigned)b[n]<<":";menu<<std::dec<<"\n";if(frame%60==0){trace.flush();std::cerr<<frame<<" pc="<<std::hex<<SuperFamicom::cpu.r.pc.d<<" sa="<<SuperFamicom::sa1.r.pc.d<<"\n";} }
std::ofstream escaped(out+".sa1-escape.csv");for(auto& e:sa1_escape)escaped<<std::hex<<e.first<<std::dec<<","<<e.second<<"\n";std::ofstream escapeedge(out+".escape-edges.csv");for(auto& e:escape_edges)escapeedge<<std::hex<<e.first.first<<","<<e.first.second<<std::dec<<","<<e.second<<"\n";dumpAudit(out);std::ofstream wr(out+".wram",std::ios::binary);wr.write((char*)SuperFamicom::cpu.wram,0x20000);std::ofstream vram(out+".vram",std::ios::binary);vram.write((char*)SuperFamicom::ppu.vram.data,65536);host.screenshot(out+".ppm");auto&s=SuperFamicom::sa1;std::ofstream ram(out+".bwram",std::ios::binary);ram.write((char*)s.bwram.data(),s.bwram.size());std::ofstream iram(out+".iram",std::ios::binary);iram.write((char*)s.iram.data(),s.iram.size());std::cout<<"fast_guarded="<<fast_guarded<<" effective_address_audit="<<(!fast_guarded && !getenv("SFC_OBSERVER_OFF"))<<" ops="<<ops<<" saops="<<saops<<" accepted="<<accepted<<" completed="<<completed<<" dispatch="<<dispatch<<" oam="<<oam<<" sa1_escape_sites="<<sa1_escape.size()<<" mixed_context_bad="<<mixed_context_bad<<" migration_checks="<<migration_checks<<" migration_bad="<<migration_bad<<" publications="<<publications<<" publication_bad="<<publication_bad<<" publication_byte_bad="<<publication_byte_bad<<" vram_bw_bytes="<<vram_bw_bytes<<" vram_bw_byte_bad="<<vram_bw_byte_bad<<" vram_original_wram_bytes="<<vram_original_wram_bytes<<" save_video_frames="<<save_video_frames<<" save_updates="<<save_updates<<" save_accepted="<<save_accepted<<" save_audio_samples="<<save_audio<<" save_sa1_cycles="<<save_sa1_cycles<<" audio_samples="<<host.samples<<" audio_hash_fnv64="<<host.audio_hash<<" audio_energy="<<host.energy<<"\n";SuperFamicom::cpu.researchDMAWrite=nullptr;SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;std::ofstream saved(out+".state",std::ios::binary);saved.write((char*)saved_state.data(),saved_state.size());core.unload();return (!saved_state.size()||save_video_frames||!sa1_escape.empty()||mixed_context_bad||migration_bad||publication_bad||publication_byte_bad||vram_bw_byte_bad||vram_original_wram_bytes||(!getenv("SFC_OBSERVER_OFF")&&argc==7&&frames>=600&&SuperFamicom::cartridge.has.SA1&&(migration_checks!=1||!completed||!publications)))?10:0;}


