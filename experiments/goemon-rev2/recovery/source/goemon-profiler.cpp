// SPDX-License-Identifier: GPL-3.0-only
// Goemon recovery frontend for the pinned accurate bsnes core.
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
static unsigned frame=0,pc=0,nmis=0,normalNmis=0,busyNmis=0,simDispatch=0,stateDispatch=0,playDispatch=0,completed=0;static uint32_t start=0,oamStart=0;static unsigned oamFrame=0;
struct Interrupt{uint32_t cycle;unsigned stack,frame,kind,mode,state,pause;};static std::vector<Interrupt> interrupts;static std::ofstream nmiCosts,branches;
static std::string outputStem;static bool capture=false,profile=false;struct Hot{uint64_t clocks=0,count=0;};static std::unordered_map<unsigned,Hot> hot;static std::unordered_map<unsigned,bool> seen;static std::ofstream unique,events,jobs,ppuTrace;
static void snapshot(SuperFamicom::CPU& c,std::string tag){std::ofstream f(outputStem+tag+".wram",std::ios::binary);f.write((char*)c.wram,0x20000);std::ofstream g(outputStem+tag+".regs");g<<c.r.a.w<<" "<<c.r.x.w<<" "<<c.r.y.w<<" "<<c.r.s.w<<" "<<c.r.d.w<<" "<<unsigned(c.r.p)<<" "<<unsigned(c.r.b)<<" "<<c.r.pc.d<<"\n";}
static void observer(SuperFamicom::CPU& c,bool before){
 if(before){pc=c.r.pc.d;start=c.researchMasterCycles();unsigned key=(pc<<2)|(c.r.p.m<<1)|c.r.p.x;if(unique.is_open()&&seen.emplace(key,true).second)unique<<frame<<" "<<c.disassemble().data()<<"\n";
  unsigned p=pc&0x7fffff;if(p==0x80d4)++nmis;if(p==0x8115)++normalNmis;if(p==0x80f3)++busyNmis;if(p==0x85b4)++simDispatch;if(p==0xadd8)++stateDispatch;if(p==0xb0d1)++playDispatch;
  if(p==0x80d4||p==0x8185)interrupts.push_back({start,c.r.s.w,frame,p,unsigned(c.wram[0x32]|c.wram[0x33]<<8),unsigned(c.wram[0x70]|c.wram[0x71]<<8),unsigned(c.wram[0x6a]|c.wram[0x6b]<<8)});
  if(p==0x8184&&!interrupts.empty()&&interrupts.back().stack==c.r.s.w){auto q=interrupts.back();interrupts.pop_back();if(q.kind==0x80d4)nmiCosts<<q.frame<<" "<<frame<<" "<<(uint32_t)(start-q.cycle)<<" "<<q.mode<<" "<<q.state<<" "<<q.pause<<"\n";}
  if(p==0x80ef||p==0x80f3||p==0xadd8||p==0xb0d1){branches<<frame<<" "<<p;for(unsigned a:{0x3cu,0x32u,0x34u,0x70u,0x6au,0x6cu,0x8cu,0x1e2au})branches<<" "<<(c.wram[a]|c.wram[a+1]<<8);branches<<"\n";}
  if(p==0x8163){if(capture&&!completed)snapshot(c,".oam-output");++completed;uint64_t h=1469598103934665603ULL;for(unsigned i=0x100;i<0x320;++i)h=digest(h,c.wram[i]);jobs<<oamFrame<<" "<<frame<<" "<<(uint32_t)(start-oamStart)<<" "<<h<<"\n";}
  if(p==0x9444){if(capture&&!completed)snapshot(c,".oam-input");oamStart=start;oamFrame=frame;}
  if(events.is_open()&&p==0x80d4)events<<frame<<" "<<pc<<" "<<c.r.s.w<<" "<<unsigned(c.r.p)<<" "<<unsigned(c.r.b)<<" "<<c.researchMasterCycles()<<"\n";
 }else if(profile && (!getenv("SFC_PROFILE_NMI_FRAME") || (!interrupts.empty() && interrupts.front().kind==0x80d4 && interrupts.front().frame==std::stoul(getenv("SFC_PROFILE_NMI_FRAME"))))){auto& h=hot[pc];++h.count;h.clocks+=(uint32_t)(c.researchMasterCycles()-start);}
}
static bool apuOnly=getenv("SFC_APU_ONLY");
static void ppuMemory(SuperFamicom::CPU& c,unsigned a,uint8_t v,bool write){if(ppuTrace.is_open()&&write&&(!apuOnly||((a&0xffff)>=0x2140&&(a&0xffff)<0x2144))&&((a&0xffff)>=0x2100&&(a&0xffff)<0x2144||(a&0xffff)==0x420c))ppuTrace<<frame<<" "<<c.researchMasterCycles()<<" "<<c.vcounter()<<" "<<c.hcounter()<<" "<<a<<" "<<unsigned(v)<<"\n";}
static void transfer(SuperFamicom::CPU& c,unsigned a,uint8_t v,bool write){ppuMemory(c,a,v,write);++dmaBytes;dmaHash=digest(dmaHash,a);dmaHash=digest(dmaHash,v|(write?256:0));}
static void bin(std::string p,const uint8_t* d,size_t n){std::ofstream f(p,std::ios::binary);f.write((const char*)d,n);}
int main(int argc,char** argv){
 if(argc!=8)return 2;Host host(argv[1],argv[2],argv[3]);unsigned frames=std::stoul(argv[4]);std::string out=argv[5];if(host.ipl.size()!=64||host.rom.size()!=0x100000)return 3;
 std::vector<unsigned> masks(frames);std::ifstream in(argv[6]);unsigned f,v;while(in>>f>>v)if(f<frames)masks[f]=v;
 std::vector<unsigned> masks2(frames);const char* p2=getenv("SFC_P2_INPUT");if(p2){std::ifstream i2(p2);if(!i2)return 13;while(i2>>f>>v)if(f<frames)masks2[f]=v;}
 Emulator::platform=&host;SuperFamicom::Interface core;for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("System/Serialization/Method","Strict");core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);if(p2)core.connect(SuperFamicom::ID::Port::Controller2,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 if(std::string(argv[7])!="-"){std::ifstream s(argv[7],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(s)),{});serializer ser(b.data(),b.size());if(!core.unserialize(ser))return 6;}
 outputStem=out;capture=getenv("SFC_CAPTURE_OAM");if(const char* v=getenv("SFC_TEST_MEMSEL")){unsigned m=std::stoul(v);if(m>1||std::string(argv[7])=="-")return 12;SuperFamicom::cpu.writeCPU(0x420d,m);}
 if(getenv("SFC_PPU_TRACE")){ppuTrace.open(out+".ppu.tsv");SuperFamicom::cpu.researchMemory=ppuMemory;}profile=getenv("SFC_PROFILE");if(getenv("SFC_UNIQUE"))unique.open(out+".unique.txt");events.open(out+".events.tsv");nmiCosts.open(out+".nmi.tsv");branches.open(out+".branches.tsv");jobs.open(out+".oam.tsv");
 bool on=!getenv("SFC_OBSERVER_OFF");SuperFamicom::cpu.researchInstruction=on?observer:nullptr;SuperFamicom::cpu.researchTransfer=on?transfer:nullptr;
 std::ofstream av(out+".av.csv"),ram(out+".lowram",std::ios::binary),blocks;if(getenv("SFC_BLOCK_HASHES"))blocks.open(out+".blocks",std::ios::binary);
 av<<"frame,video,audio_samples,audio_hash,dma_events,dma_hash,nmi,pc,fastrom,frame_counter,mode,state,normal_nmi,busy_nmi,aux_dispatch,pause,pause_phase,state_dispatch,play_dispatch,scene_kind\n";
 for(frame=0;frame<frames;frame++){host.mask=masks[frame];host.mask2=masks2[frame];core.run();auto& c=SuperFamicom::cpu;av<<frame<<","<<host.videoHash<<","<<host.samples<<","<<host.audioHash<<","<<dmaBytes<<","<<dmaHash<<","<<nmis<<","<<c.r.pc.d<<","<<unsigned(c.researchFastROM())<<","<<(c.wram[0x3a]|c.wram[0x3b]<<8)<<","<<(c.wram[0x32]|c.wram[0x33]<<8)<<","<<(c.wram[0x70]|c.wram[0x71]<<8)<<","<<normalNmis<<","<<busyNmis<<","<<simDispatch<<","<<(c.wram[0x6a]|c.wram[0x6b]<<8)<<","<<(c.wram[0x6c]|c.wram[0x6d]<<8)<<","<<stateDispatch<<","<<playDispatch<<","<<(c.wram[0x8c]|c.wram[0x8d]<<8)<<"\n";ram.write((char*)c.wram,0x2000);if(blocks.is_open())host.blockHashes(blocks);if(frame%300==299)host.screenshot(out+"."+std::to_string(frame)+".ppm");if(capture&&completed)break;}
 if(profile){std::ofstream p(out+".profile.tsv");for(auto v:hot)p<<v.first<<" "<<v.second.count<<" "<<v.second.clocks<<"\n";}
 bin(out+".wram",SuperFamicom::cpu.wram,0x20000);host.screenshot(out+".ppm");SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::cpu.researchTransfer=nullptr;SuperFamicom::cpu.researchMemory=nullptr;auto state=core.serialize();bin(out+".state",state.data(),state.size());std::ofstream sound(out+".sound.txt");sound<<host.samples<<" "<<host.energy<<"\n";core.unload();return 0;
}

