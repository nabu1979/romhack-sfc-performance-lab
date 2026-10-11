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
 std::vector<uint16_t> pixels; uint64_t samples=0; double energy=0;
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
  w=width;h=height;pixels.resize(w*h);
  for(unsigned y=0;y<h;y++)memcpy(pixels.data()+y*w,(const char*)data+y*pitch,w*2);
 }
 auto audioFrame(const double* s,uint n)->void override{for(unsigned i=0;i<n;i++){energy+=s[i]*s[i];samples++;}}
 auto inputPoll(uint port,uint device,uint input)->int16 override{
  static const unsigned bits[]={0x800,0x400,0x200,0x100,0x8000,0x80,0x4000,0x40,0x20,0x10,0x2000,0x1000};
  return port==0 && input<12 && (mask&bits[input]);
 }
 void screenshot(const std::string& p){
  std::ofstream out(p,std::ios::binary);out<<"P6\n"<<w<<" "<<h<<"\n255\n";
  for(auto c:pixels){unsigned char rgb[]={(unsigned char)(((c>>10)&31)*255/31),(unsigned char)(((c>>5)&31)*255/31),(unsigned char)((c&31)*255/31)};out.write((char*)rgb,3);}
 }
};
// All title entry/return/context values are command-line data. No game addresses.
static std::string mode,out,seed;
static unsigned entryPC,maxCases,prevPC=0,rootS=0,saPrev=0,saRootS=0;
static std::vector<unsigned> returns;
static bool active=false,seeded=false,saActive=false,saDone=false;
static uint32_t beginClock=0;static uint64_t saBegin=0;
static unsigned caseIndex=0;static std::vector<unsigned> trace,saTrace;
static std::vector<uint8_t> ramBefore,saIramBefore,saBwBefore;
static std::vector<unsigned> entryRegs,saEntry;
static std::vector<unsigned> seedRegs;
static std::vector<uint8_t> seedRam;
template<class T> static std::vector<unsigned> regs(T& c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(uint8_t)c.r.p,c.r.b,(unsigned)c.r.e};}
static void binary(const std::string& path,const uint8_t* p,size_t n){std::ofstream f(path,std::ios::binary);f.write((const char*)p,n);}
static void arr(std::ostream& o,const std::vector<unsigned>& a){o<<"[";for(size_t i=0;i<a.size();i++){if(i)o<<",";o<<a[i];}o<<"]";}
static void result(const std::string& path,const std::vector<unsigned>& in,const std::vector<unsigned>& ex,const std::vector<unsigned>& pcs,uint64_t clocks){std::ofstream f(path);f<<"{\"entry\":";arr(f,in);f<<",\"exit\":";arr(f,ex);f<<",\"cycles\":"<<clocks<<",\"trace\":";arr(f,pcs);f<<"}\n";}
static void observeCPU(SuperFamicom::CPU& c,bool before){
 if(before){
  if(mode=="oracle" && !seeded){
   memcpy(c.wram,seedRam.data(),seedRam.size());c.r.e=seedRegs[7];c.r.p=seedRegs[5];c.r.a.w=seedRegs[0];c.r.x.w=seedRegs[1];c.r.y.w=seedRegs[2];c.r.s.w=seedRegs[3];c.r.d.w=seedRegs[4];c.r.b=seedRegs[6];c.r.pc.d=entryPC;seeded=true;
  }
  prevPC=c.r.pc.d;
  if(!active && caseIndex<maxCases && prevPC==entryPC){active=true;entryRegs=regs(c);rootS=c.r.s.w;beginClock=c.researchMasterCycles();ramBefore.assign(c.wram,c.wram+0x20000);trace.clear();}
  if(active){if(trace.size()>=250000){std::cerr<<"trace overflow\n";exit(12);}trace.push_back(prevPC);}
 }else if(active && std::find(returns.begin(),returns.end(),prevPC)!=returns.end() && c.r.s.w==((rootS+3)&65535)){
  std::string stem=out+".case"+std::to_string(caseIndex++);binary(stem+".input",ramBefore.data(),ramBefore.size());binary(stem+".output",c.wram,0x20000);result(stem+".json",entryRegs,regs(c),trace,(uint32_t)(c.researchMasterCycles()-beginClock));active=false;
  if(mode!="capture" && caseIndex>=maxCases)c.r.stp=true;
 }
}
static void observeSA1(SuperFamicom::SA1& s,bool before){
 if(before){saPrev=s.r.pc.d;if(!saDone&&!saActive&&saPrev==0x400){saActive=true;saEntry=regs(s);saRootS=s.r.s.w;saBegin=s.researchCycles;saIramBefore.assign(s.iram.data(),s.iram.data()+s.iram.size());saBwBefore.assign(s.bwram.data(),s.bwram.data()+s.bwram.size());}
  if(saActive){if(saTrace.size()>=250000)exit(13);saTrace.push_back(saPrev);}
 }else if(saActive && s.r.s.w==((saRootS+3)&65535) && s.r.pc.d>=0x700 && s.r.pc.d<0x800){saActive=false;saDone=true;result(out+".sa1.json",saEntry,regs(s),saTrace,s.researchCycles-saBegin);binary(out+".sa1.iram.input",saIramBefore.data(),saIramBefore.size());binary(out+".sa1.iram.output",s.iram.data(),s.iram.size());binary(out+".sa1.bwram.input",saBwBefore.data(),saBwBefore.size());binary(out+".sa1.bwram.output",s.bwram.data(),s.bwram.size());}
}
int main(int argc,char** argv){
 if(argc<12){std::cerr<<"rom manifest ipl frames output input-file capture|oracle|fixture entry-pc return-pcs max-cases seed-stem-or-dash\n";return 2;}
 Host host(argv[1],argv[2],argv[3]);if(host.ipl.size()!=64)return 3;unsigned frames=std::stoul(argv[4]);out=argv[5];mode=argv[7];entryPC=std::stoul(argv[8],nullptr,16);maxCases=std::stoul(argv[10]);seed=argv[11];
 {std::istringstream ss(argv[9]);std::string s;while(std::getline(ss,s,','))returns.push_back(std::stoul(s,nullptr,16));}
 std::vector<unsigned> masks(frames,0);std::ifstream inputs(argv[6]);unsigned f,v;while(inputs>>f>>v)if(f<frames)masks[f]=v;
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 if(seed!="-"){std::ifstream file(seed+".input",std::ios::binary);std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(file)),{});if(bytes.size()!=0x20000)return 7;seedRam=bytes;memcpy(SuperFamicom::cpu.wram,bytes.data(),bytes.size());std::ifstream r(seed+".regs");while(r>>v)seedRegs.push_back(v);if(seedRegs.size()!=8)return 8;}
 if(mode=="fixture"){memset(SuperFamicom::sa1.iram.data(),0xa5,SuperFamicom::sa1.iram.size());memset(SuperFamicom::sa1.bwram.data(),0xa5,SuperFamicom::sa1.bwram.size());}
 bool on=getenv("SFC_OBSERVER_OFF")==nullptr;if(!on&&mode!="capture")return 9;
 SuperFamicom::sa1.researchEnabled=on;SuperFamicom::cpu.researchInstruction=on?observeCPU:nullptr;SuperFamicom::sa1.researchInstruction=on?observeSA1:nullptr;
 for(unsigned f=0;f<frames;f++){host.frame=f;host.mask=masks[f];core.run();}
 binary(out+".wram",SuperFamicom::cpu.wram,0x20000);host.screenshot(out+".ppm");std::cout<<"{\"mode\":\""<<mode<<"\",\"frames\":"<<frames<<",\"cases\":"<<caseIndex<<",\"sa1_completed\":"<<(saDone?"true":"false")<<",\"final_pc\":"<<SuperFamicom::cpu.r.pc.d<<"}\n";
 SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;auto s=core.serialize();binary(out+".state",s.data(),s.size());core.unload();return on&&caseIndex<maxCases?10:0;
}
