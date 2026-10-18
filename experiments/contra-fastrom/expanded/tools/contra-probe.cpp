// SPDX-License-Identifier: GPL-3.0-only
// Contra Spirits analysis frontend for the pinned accurate bsnes core.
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
#include <unordered_map>
static uint64_t digest(uint64_t h,uint64_t v){for(unsigned i=0;i<8;i++){h^=(v>>(i*8))&255;h*=1099511628211ULL;}return h;}
static uint64_t dmaBytes=0,dmaHash=1469598103934665603ULL;
struct Host : Emulator::Platform {
 std::vector<uint8_t> rom,manifest,ipl; unsigned mask=0,mask2=0,w=0,h=0;
 std::ofstream rawAudio; std::vector<uint16_t> pixels; uint64_t samples=0; double energy=0;
 uint64_t audioHash=1469598103934665603ULL,videoHash=1469598103934665603ULL;
 Host(const char* r,const char* m,const char* i){if(const char* path=getenv("SFC_AUDIO_RAW"))rawAudio.open(path,std::ios::binary);for(auto pair:{std::make_pair(r,&rom),std::make_pair(m,&manifest),std::make_pair(i,&ipl)}){std::ifstream f(pair.first,std::ios::binary);pair.second->assign(std::istreambuf_iterator<char>(f),{});}}
 auto load(uint id,string,string,vector<string>) -> Load override{return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required) -> shared_pointer<vfs::file> override {
  if(name=="ipl.rom")return vfs::memory::file::open(ipl.data(),ipl.size());
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";return {};
 }
 auto videoFrame(const uint16* data,uint pitch,uint width,uint height,uint scale)->void override{
  w=width;h=height;pixels.resize(w*h);for(unsigned y=0;y<h;y++)memcpy(pixels.data()+y*w,(const char*)data+y*pitch,w*2);
  videoHash=1469598103934665603ULL;for(auto c:pixels)videoHash=digest(videoHash,c);
 }
 auto audioFrame(const double* s,uint n)->void override{if(rawAudio.is_open())rawAudio.write((const char*)s,n*sizeof(double));for(unsigned i=0;i<n;i++){energy+=s[i]*s[i];samples++;uint64_t bits;memcpy(&bits,s+i,8);audioHash=digest(audioHash,bits);}}
 auto inputPoll(uint port,uint device,uint input)->int16 override{static const unsigned bits[]={0x800,0x400,0x200,0x100,0x8000,0x80,0x4000,0x40,0x20,0x10,0x2000,0x1000};return port<2&&input<12&&((port==0?mask:mask2)&bits[input]);}
 void screenshot(const std::string& p){std::ofstream out(p,std::ios::binary);out<<"P6\n"<<w<<" "<<h<<"\n255\n";for(auto c:pixels){unsigned char rgb[]={(unsigned char)(((c>>10)&31)*255/31),(unsigned char)(((c>>5)&31)*255/31),(unsigned char)((c&31)*255/31)};out.write((char*)rgb,3);}}
 // Block hashes localize all-frame differences without storing whole image streams.
 void blockHashes(std::ofstream& out){for(unsigned y=0;y<h;y+=2)for(unsigned x=0;x<w;x+=8){uint64_t hash=1469598103934665603ULL;for(unsigned dy=0;dy<2&&y+dy<h;dy++)for(unsigned dx=0;dx<8&&x+dx<w;dx++)hash=digest(hash,pixels[(y+dy)*w+x+dx]);out.write((char*)&hash,8);}}
};
static uint64_t auxInput=0,registerInput=0,mode7Writes=0,jobPath=0,jobInstructions=0,fullWramInput=0; static std::unordered_map<unsigned,uint64_t> handlerCounts;
static uint64_t fullWramDigest(SuperFamicom::CPU& c){uint64_t h=1469598103934665603ULL;for(unsigned i=0;i<0x20000;i++){if(i>=0x1d00&&i<0x1e00)continue;h^=c.wram[i];h*=1099511628211ULL;}return h;}
static uint64_t regDigest(SuperFamicom::CPU& c){uint64_t h=1469598103934665603ULL;for(unsigned v:{unsigned(c.r.a.w),unsigned(c.r.x.w),unsigned(c.r.y.w),unsigned(c.r.s.w),unsigned(c.r.d.w),unsigned(c.r.b),unsigned(c.r.p)})h=digest(h,v);return h;}
static uint64_t auxDigest(SuperFamicom::CPU& c){uint64_t h=1469598103934665603ULL;for(unsigned i=0x1e00;i<0x2000;i++)h=digest(h,c.wram[i]);return h;}
static std::ofstream otherHigh,detailedDma;
static unsigned traceFirst=0,traceEnd=0;static std::vector<unsigned> snapshotFrames;
static uint64_t highROMOAM=0,highROMOther=0,jobFastReads=0,dmaHighROM=0;
static unsigned jobEntry=0,jobFrame=0,jobUpdate=0,jobNmi=0,jobReturnPc=0,jobReturnSp=0;static bool awaitReturn=false;static uint64_t jobDma=0;static std::ofstream returns;static uint32_t jobStart=0;static uint64_t jobInput=0;static std::ofstream memsel;
static unsigned frame=0,pc=0,nmis=0,normalNmis=0,busyNmis=0,simDispatch=0,stateDispatch=0,playDispatch=0,completed=0;static uint32_t start=0,oamStart=0;static unsigned oamFrame=0;
struct Interrupt{uint32_t cycle;unsigned stack,frame,kind,mode,state,pause;};static std::vector<Interrupt> interrupts;static std::ofstream nmiCosts,branches;
static std::string outputStem;static bool capture=false,profile=false;struct Hot{uint64_t clocks=0,count=0;};static std::unordered_map<unsigned,Hot> hot;static std::unordered_map<unsigned,bool> seen;static std::ofstream unique,events,jobs,ppuTrace;
static void snapshot(SuperFamicom::CPU& c,std::string tag){std::ofstream f(outputStem+tag+".wram",std::ios::binary);f.write((char*)c.wram,0x20000);std::ofstream g(outputStem+tag+".regs");g<<c.r.a.w<<" "<<c.r.x.w<<" "<<c.r.y.w<<" "<<c.r.s.w<<" "<<c.r.d.w<<" "<<unsigned(c.r.p)<<" "<<unsigned(c.r.b)<<" "<<c.r.pc.d<<"\n";}
static void observer(SuperFamicom::CPU& c,bool before){
 if(before){pc=c.r.pc.d;start=c.researchMasterCycles();unsigned key=(pc<<2)|(c.r.p.m<<1)|c.r.p.x;
 if(unique.is_open()&&seen.emplace(key,true).second)unique<<frame<<" "<<c.disassemble().data()<<"\n";
 unsigned p=pc&0x7fffff;
 if(awaitReturn&&c.r.s.w==jobReturnSp){returns<<frame<<" "<<pc<<" "<<jobReturnPc<<" "<<c.r.s.w<<"\n";awaitReturn=false;}
 if(p==0x819b)++nmis;if(p==0x81d1)++normalNmis;if(p==0x81ca)++busyNmis;
 if(p==0xa379)++simDispatch;
 if(p==0xead2){unsigned target=c.wram[0]|c.wram[1]<<8|c.wram[2]<<16;++handlerCounts[target];}
 if(p==0xe91b||p==0xe939||p==0xe944){jobEntry=p;jobPath=1469598103934665603ULL;jobInstructions=0;fullWramInput=fullWramDigest(c);auxInput=auxDigest(c);registerInput=regDigest(c);jobStart=start;jobDma=dmaBytes;jobNmi=nmis;jobFastReads=highROMOAM;jobReturnSp=(c.r.s.w+3)&65535;jobReturnPc=((c.wram[(c.r.s.w+1)&65535]|(c.wram[(c.r.s.w+2)&65535]<<8))+1)&65535;jobReturnPc|=c.wram[(c.r.s.w+3)&65535]<<16;jobFrame=frame;jobUpdate=c.wram[0x3a]|c.wram[0x3b]<<8;jobInput=1469598103934665603ULL;for(unsigned i=0x200;i<0x11e0;i++)jobInput=digest(jobInput,c.wram[i]);}
 if(jobEntry){jobPath=digest(jobPath,(uint64_t(pc>=0x80e91b&&pc<=0x80eb7e?pc-0x800000:pc)<<2)|(c.r.p.m<<1)|c.r.p.x);++jobInstructions;}
 if((p==0xe938||p==0xeabe)&&jobEntry){uint64_t hash=1469598103934665603ULL;for(unsigned i=0x200;i<0x11e0;i++)hash=digest(hash,c.wram[i]);jobs<<jobEntry<<" "<<jobFrame<<" "<<frame<<" "<<jobUpdate<<" "<<(uint32_t)(start-jobStart)<<" "<<jobInput<<" "<<hash<<" "<<(dmaBytes-jobDma)<<" "<<(nmis-jobNmi)<<" "<<(highROMOAM-jobFastReads)<<" "<<auxInput<<" "<<auxDigest(c)<<" "<<registerInput<<" "<<regDigest(c)<<" "<<jobInstructions<<" "<<jobPath<<" "<<fullWramInput<<" "<<fullWramDigest(c)<<"\n";jobEntry=0;awaitReturn=true;}

 
 
 }else if(profile){auto& h=hot[pc];++h.count;h.clocks+=(uint32_t)(c.researchMasterCycles()-start);}
}

static bool apuOnly=getenv("SFC_APU_ONLY");
static void ppuMemory(SuperFamicom::CPU& c,unsigned a,uint8_t v,bool write){if(write&&(a&0x40ffff)==0x2105&&(v&7)==7)++mode7Writes;if(write&&(a&0x40ffff)==0x420d)memsel<<frame<<" "<<pc<<" "<<unsigned(v)<<"\n";if(!write&&(a&0x808000)==0x808000){if(a>=0x80e91b&&a<=0x80eb7e)++highROMOAM;else {++highROMOther;otherHigh<<frame<<" "<<pc<<" "<<c.r.pc.d<<" "<<a<<" "<<unsigned(v)<<"\n";}}if(ppuTrace.is_open()&&(!traceEnd||(frame>=traceFirst&&frame<traceEnd))&&write&&(a&0x400000)==0&&(!apuOnly||((a&0xffc0)==0x2140))&&((a&0xffff)>=0x2100&&(a&0xffff)<0x2180||(a&0xffff)==0x420c))ppuTrace<<frame<<" "<<c.researchMasterCycles()<<" "<<c.vcounter()<<" "<<c.hcounter()<<" "<<a<<" "<<unsigned(v)<<"\n";}
static void transfer(SuperFamicom::CPU& c,unsigned a,uint8_t v,bool write){if(detailedDma.is_open()&&frame>=traceFirst&&frame<traceEnd)detailedDma<<frame<<" "<<c.researchMasterCycles()<<" "<<a<<" "<<unsigned(v)<<" "<<write<<"\n";if(write)ppuMemory(c,a,v,write);if(!write&&(a&0x808000)==0x808000)++dmaHighROM;++dmaBytes;dmaHash=digest(dmaHash,a);dmaHash=digest(dmaHash,v|(write?256:0));}
static void bin(std::string p,const uint8_t* d,size_t n){std::ofstream f(p,std::ios::binary);f.write((const char*)d,n);}
int main(int argc,char** argv){
 if(argc!=8)return 2;Host host(argv[1],argv[2],argv[3]);unsigned frames=std::stoul(argv[4]);std::string out=argv[5];if(host.ipl.size()!=64||host.rom.size()!=0x100000)return 3;
 std::vector<unsigned> masks(frames);std::ifstream in(argv[6]);unsigned f,v;while(in>>f>>v)if(f<frames)masks[f]=v;
 std::vector<unsigned> masks2(frames);const char* p2=getenv("SFC_P2_INPUT");if(p2){std::ifstream i2(p2);if(!i2)return 13;while(i2>>f>>v)if(f<frames)masks2[f]=v;}
 Emulator::platform=&host;SuperFamicom::Interface core;for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("System/Serialization/Method","Strict");core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);if(p2)core.connect(SuperFamicom::ID::Port::Controller2,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 if(std::string(argv[7])!="-"){std::ifstream s(argv[7],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(s)),{});serializer ser(b.data(),b.size());if(!core.unserialize(ser))return 6;}
 if(const char* q=getenv("SFC_TRACE_START")){traceFirst=std::stoul(q);traceEnd=std::stoul(getenv("SFC_TRACE_END"));detailedDma.open(out+".dma-detail.tsv");}if(const char* q=getenv("SFC_SNAP_FRAMES")){std::istringstream ss(q);unsigned z;while(ss>>z)snapshotFrames.push_back(z);}
 otherHigh.open(out+".other-high.tsv");returns.open(out+".returns.tsv");memsel.open(out+".memsel.tsv");outputStem=out;capture=getenv("SFC_CAPTURE_OAM");if(const char* v=getenv("SFC_TEST_MEMSEL")){unsigned m=std::stoul(v);if(m>1||std::string(argv[7])=="-")return 12;SuperFamicom::cpu.writeCPU(0x420d,m);}
 SuperFamicom::cpu.researchMemory=getenv("SFC_ALL_OBSERVERS_OFF")?nullptr:ppuMemory;if(getenv("SFC_PPU_TRACE")&&!getenv("SFC_ALL_OBSERVERS_OFF")){ppuTrace.open(out+".ppu.tsv");SuperFamicom::cpu.researchMemory=ppuMemory;}profile=getenv("SFC_PROFILE");if(getenv("SFC_UNIQUE"))unique.open(out+".unique.txt");events.open(out+".events.tsv");nmiCosts.open(out+".nmi.tsv");branches.open(out+".branches.tsv");jobs.open(out+".oam.tsv");
 bool on=!getenv("SFC_OBSERVER_OFF")&&!getenv("SFC_ALL_OBSERVERS_OFF");SuperFamicom::cpu.researchInstruction=on?observer:nullptr;SuperFamicom::cpu.researchTransfer=on?transfer:nullptr;
 struct TestPatch {unsigned frame,address,width,expected,value;};std::vector<TestPatch> testPatches;std::ofstream patchLog;
 if(const char* pp=getenv("SFC_TEST_WRAM_PATCHES")){if(std::string(argv[7])=="-")return 20;std::ifstream pf(pp);if(!pf)return 21;TestPatch q;while(pf>>q.frame>>q.address>>q.width>>q.expected>>q.value){if(q.frame>=frames||q.width<1||q.width>2||q.address+q.width>0x20000||q.expected>=(1u<<(q.width*8))||q.value>=(1u<<(q.width*8)))return 22;testPatches.push_back(q);}if(!pf.eof())return 23;patchLog.open(out+".test-patches.tsv");}
 std::ofstream av(out+".av.csv"),ram(out+".lowram",std::ios::binary),blocks;if(getenv("SFC_BLOCK_HASHES"))blocks.open(out+".blocks",std::ios::binary);
 av<<"frame,video,audio_samples,audio_hash,dma_events,dma_hash,nmi,pc,fastrom,frame_counter,mode,state,normal_nmi,busy_nmi,game_dispatch,pause,pause_phase,state_dispatch,play_dispatch,field_008c,high_rom_oam,high_rom_other,stage_index,title_selection,difficulty,game_type,lives_p1,lives_p2,checkpoint,mode7_writes\n";
 for(frame=0;frame<frames;frame++){for(auto q:testPatches)if(q.frame==frame){auto& cpu=SuperFamicom::cpu;unsigned old=cpu.wram[q.address]|(q.width==2?cpu.wram[q.address+1]<<8:0);if(old!=q.expected){std::cerr<<"WRAM fixture guard failed "<<frame<<" "<<q.address<<" "<<old<<" "<<q.expected<<"\n";return 24;}cpu.wram[q.address]=q.value&255;if(q.width==2)cpu.wram[q.address+1]=q.value>>8;patchLog<<frame<<" "<<q.address<<" "<<q.width<<" "<<old<<" "<<q.value<<"\n";}host.mask=masks[frame];host.mask2=masks2[frame];core.run();auto& c=SuperFamicom::cpu;av<<frame<<","<<host.videoHash<<","<<host.samples<<","<<host.audioHash<<","<<dmaBytes<<","<<dmaHash<<","<<nmis<<","<<c.r.pc.d<<","<<unsigned(c.researchFastROM())<<","<<(c.wram[0x3a]|c.wram[0x3b]<<8)<<","<<(c.wram[0x32]|c.wram[0x33]<<8)<<","<<(c.wram[0x70]|c.wram[0x71]<<8)<<","<<normalNmis<<","<<busyNmis<<","<<simDispatch<<","<<(c.wram[0x66]|c.wram[0x67]<<8)<<","<<(c.wram[0x6c]|c.wram[0x6d]<<8)<<","<<stateDispatch<<","<<playDispatch<<","<<(c.wram[0x8c]|c.wram[0x8d]<<8)<<","<<highROMOAM<<","<<highROMOther<<","<<(c.wram[0x70]|c.wram[0x71]<<8)<<","<<(c.wram[0x1e02]|c.wram[0x1e03]<<8)<<","<<(c.wram[0x84]|c.wram[0x85]<<8)<<","<<(c.wram[0x42]|c.wram[0x43]<<8)<<","<<(c.wram[0x1f8a]|c.wram[0x1f8b]<<8)<<","<<(c.wram[0x1fca]|c.wram[0x1fcb]<<8)<<","<<(c.wram[0x1e40]|c.wram[0x1e41]<<8)<<","<<mode7Writes<<"\n";ram.write((char*)c.wram,0x2000);if(blocks.is_open())host.blockHashes(blocks);if(std::find(snapshotFrames.begin(),snapshotFrames.end(),frame)!=snapshotFrames.end()||frame%300==299||(getenv("SFC_SNAP_STEP")&&frame%std::stoul(getenv("SFC_SNAP_STEP"))==std::stoul(getenv("SFC_SNAP_STEP"))-1))host.screenshot(out+"."+std::to_string(frame)+".ppm");if(capture&&completed)break;}
 if(profile){std::ofstream p(out+".profile.tsv");for(auto v:hot)p<<v.first<<" "<<v.second.count<<" "<<v.second.clocks<<"\n";}
 std::ofstream busSummary(out+".bus-summary.json");busSummary<<"{\"cpu_target_high_rom_reads\":"<<highROMOAM<<",\"cpu_other_high_rom_reads\":"<<highROMOther<<",\"dma_high_rom_reads\":"<<dmaHighROM<<"}\n";
 std::ofstream handlers(out+".handlers.tsv");for(auto kv:handlerCounts)handlers<<kv.first<<" "<<kv.second<<"\n";
 bin(out+".wram",SuperFamicom::cpu.wram,0x20000);host.screenshot(out+".ppm");SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::cpu.researchTransfer=nullptr;SuperFamicom::cpu.researchMemory=nullptr;auto state=core.serialize();bin(out+".state",state.data(),state.size());std::ofstream sound(out+".sound.txt");sound<<host.samples<<" "<<host.energy<<"\n";core.unload();return 0;
}


