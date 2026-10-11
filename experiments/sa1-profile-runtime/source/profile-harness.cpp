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
struct Access {unsigned pc,address,value;bool write;};
static std::vector<Access> accesses,saAccesses;
static unsigned currentFrame=0,entryFrame=0;
static std::vector<unsigned> seenDescriptors;
struct PubConfig {unsigned nmi=0,irq=0,gate=0;std::vector<std::pair<unsigned,unsigned>> ranges;};
static PubConfig pub;static std::ofstream publog,pubboundaries;static unsigned nmiCount=0,irqCount=0,nmiActive=0,irqActive=0;static std::vector<unsigned> pubEntry;static unsigned pubExpectedReturn=0xffffff;static unsigned pubJob=0,pubRoot=0,pubEvents=0;static bool pubActive=false;static std::vector<unsigned> interruptStack;
static void pubEvent(SuperFamicom::CPU& c,unsigned address,unsigned value,bool write,unsigned dma){
 if(!publog.is_open())return;unsigned bank=address>>16,lo=address&65535,off=0xffffffff;
 if(bank==0x7e||bank==0x7f)off=address-0x7e0000;else if((bank&0x7f)<0x40&&lo<0x2000)off=lo;
 bool wanted=off==pub.gate||off==pub.gate+1;
 for(auto range:pub.ranges)if(off>=range.first&&off<range.second)wanted=true;
 if(!wanted)return;if(++pubEvents>2000000)exit(16);
 publog<<currentFrame<<" "<<prevPC<<" "<<address<<" "<<value<<" "<<write<<" "<<dma<<" "<<interruptStack.size()<<" "<<pubJob<<" "<<pubActive<<" "<<c.researchMasterCycles()<<"\n";
}
static void cpuWRAMPort(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){pubEvent(c,address,value,write,2);}
static void cpuTransfer(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){pubEvent(c,address,value,write,true);}
static std::vector<unsigned> seedRegs;
static std::vector<uint8_t> seedRam;
template<class T> static std::vector<unsigned> regs(T& c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(uint8_t)c.r.p,c.r.b,(unsigned)c.r.e};}
static void binary(const std::string& path,const uint8_t* p,size_t n){std::ofstream f(path,std::ios::binary);f.write((const char*)p,n);}
static void arr(std::ostream& o,const std::vector<unsigned>& a){o<<"[";for(size_t i=0;i<a.size();i++){if(i)o<<",";o<<a[i];}o<<"]";}
static void result(const std::string& path,const std::vector<unsigned>& in,const std::vector<unsigned>& ex,const std::vector<unsigned>& pcs,uint64_t clocks){std::ofstream f(path);f<<"{\"entry\":";arr(f,in);f<<",\"exit\":";arr(f,ex);f<<",\"cycles\":"<<clocks<<",\"trace\":";arr(f,pcs);f<<"}\n";}
static void savebus(const std::string& path,const std::vector<Access>& events){std::ofstream f(path);for(auto e:events)f<<e.pc<<" "<<e.address<<" "<<e.value<<" "<<e.write<<"\n";}
static void cpuMemory(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){pubEvent(c,address,value,write,false);if(active){if(accesses.size()>=500000)exit(14);accesses.push_back({prevPC,address,value,write});}}
static void saMemory(SuperFamicom::SA1& s,unsigned address,uint8_t value,bool write){if(saActive){if(saAccesses.size()>=500000)exit(15);saAccesses.push_back({saPrev,address,value,write});}}
static void observeCPU(SuperFamicom::CPU& c,bool before){
 if(before){
  if(mode=="oracle" && !seeded){
   memcpy(c.wram,seedRam.data(),seedRam.size());c.r.e=seedRegs[7];c.r.p=seedRegs[5];c.r.a.w=seedRegs[0];c.r.x.w=seedRegs[1];c.r.y.w=seedRegs[2];c.r.s.w=seedRegs[3];c.r.d.w=seedRegs[4];c.r.b=seedRegs[6];c.r.pc.d=entryPC;seeded=true;
  }
  prevPC=c.r.pc.d;
  if(publog.is_open()){if(prevPC==pub.nmi){++nmiCount;if(pubActive)++nmiActive;}if(prevPC==pub.irq){++irqCount;if(pubActive)++irqActive;}if(prevPC==pub.nmi||prevPC==pub.irq)interruptStack.push_back(c.r.s.w);if(!pubActive&&prevPC==entryPC){pubActive=true;pubRoot=c.r.s.w;pubEntry=regs(c);pubExpectedReturn=pubRoot+3<0x2000?((c.wram[pubRoot+3]<<16)|(((c.wram[pubRoot+1]|(c.wram[pubRoot+2]<<8))+1)&65535)):0xffffff;++pubJob;}}
  if(!active && caseIndex<maxCases && prevPC==entryPC && (!getenv("SFC_UNIQUE_DESCRIPTOR") || std::find(seenDescriptors.begin(),seenDescriptors.end(),(c.r.b<<16)|c.r.y.w)==seenDescriptors.end())){seenDescriptors.push_back((c.r.b<<16)|c.r.y.w);entryFrame=currentFrame;active=true;entryRegs=regs(c);rootS=c.r.s.w;beginClock=c.researchMasterCycles();ramBefore.assign(c.wram,c.wram+0x20000);trace.clear();accesses.clear();}
  if(active){if(trace.size()>=250000){std::cerr<<"trace overflow\n";exit(12);}trace.push_back(prevPC);}
 }else {
 if(publog.is_open()){if(!interruptStack.empty()&&c.r.s.w==((interruptStack.back()+4)&65535))interruptStack.pop_back();if(pubActive&&std::find(returns.begin(),returns.end(),prevPC)!=returns.end()&&c.r.s.w==((pubRoot+3)&65535)){pubActive=false;pubboundaries<<pubJob<<" "<<currentFrame;for(auto v:pubEntry)pubboundaries<<" "<<v;for(auto v:regs(c))pubboundaries<<" "<<v;pubboundaries<<" "<<pubExpectedReturn<<" "<<c.r.pc.d<<"\n";}}
 if(active && std::find(returns.begin(),returns.end(),prevPC)!=returns.end() && c.r.s.w==((rootS+3)&65535)){
  std::string stem=out+".case"+std::to_string(caseIndex++);binary(stem+".input",ramBefore.data(),ramBefore.size());binary(stem+".output",c.wram,0x20000);result(stem+".json",entryRegs,regs(c),trace,(uint32_t)(c.researchMasterCycles()-beginClock));savebus(stem+".bus.tsv",accesses);{std::ofstream f(stem+".frames.json");f<<"{\"entry_frame\":"<<entryFrame<<",\"exit_frame\":"<<currentFrame<<"}\n";}active=false;
  if(mode!="capture" && caseIndex>=maxCases)c.r.stp=true;
 }
 }
}
static void observeSA1(SuperFamicom::SA1& s,bool before){
 if(before){saPrev=s.r.pc.d;if(!saDone&&!saActive&&saPrev==0x400){saActive=true;saEntry=regs(s);saRootS=s.r.s.w;saBegin=s.researchCycles;saIramBefore.assign(s.iram.data(),s.iram.data()+s.iram.size());saBwBefore.assign(s.bwram.data(),s.bwram.data()+s.bwram.size());}
  if(saActive){if(saTrace.size()>=250000)exit(13);saTrace.push_back(saPrev);}
 }else if(saActive && s.r.s.w==((saRootS+3)&65535) && s.r.pc.d>=0x700 && s.r.pc.d<0x800){saActive=false;saDone=true;result(out+".sa1.json",saEntry,regs(s),saTrace,s.researchCycles-saBegin);savebus(out+".sa1.bus.tsv",saAccesses);binary(out+".sa1.iram.input",saIramBefore.data(),saIramBefore.size());binary(out+".sa1.iram.output",s.iram.data(),s.iram.size());binary(out+".sa1.bwram.input",saBwBefore.data(),saBwBefore.size());binary(out+".sa1.bwram.output",s.bwram.data(),s.bwram.size());}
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
 if(const char* state=getenv("SFC_RESUME_STATE")){std::ifstream f(state,std::ios::binary);std::vector<uint8_t> b((std::istreambuf_iterator<char>(f)),{});serializer s(b.data(),b.size());if(!core.unserialize(s))return 17;}
 if(seed!="-"){std::ifstream file(seed+".input",std::ios::binary);std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(file)),{});if(bytes.size()!=0x20000)return 7;seedRam=bytes;memcpy(SuperFamicom::cpu.wram,bytes.data(),bytes.size());std::ifstream r(seed+".regs");while(r>>v)seedRegs.push_back(v);if(seedRegs.size()!=8)return 8;}
 if(mode=="fixture"){memset(SuperFamicom::sa1.iram.data(),0xa5,SuperFamicom::sa1.iram.size());memset(SuperFamicom::sa1.bwram.data(),0xa5,SuperFamicom::sa1.bwram.size());}
 if(const char* config=getenv("SFC_PUBLICATION_CONFIG")){std::ifstream f(config);f>>std::hex>>pub.nmi>>pub.irq>>pub.gate;unsigned a,b;while(f>>a>>b)pub.ranges.emplace_back(a,b);publog.open(out+".publication.tsv");pubboundaries.open(out+".publication-boundaries.tsv");}
 bool on=getenv("SFC_OBSERVER_OFF")==nullptr;if(!on&&mode!="capture")return 9;
 SuperFamicom::cpu.researchWRAMPort=on?cpuWRAMPort:nullptr;SuperFamicom::cpu.researchTransfer=on?cpuTransfer:nullptr;SuperFamicom::cpu.researchMemory=on?cpuMemory:nullptr;SuperFamicom::sa1.researchMemory=on?saMemory:nullptr;SuperFamicom::sa1.researchEnabled=on;SuperFamicom::cpu.researchInstruction=on?observeCPU:nullptr;SuperFamicom::sa1.researchInstruction=on?observeSA1:nullptr;
 for(unsigned f=0;f<frames;f++){currentFrame=f;host.frame=f;host.mask=masks[f];core.run();}
 if(mode=="fixture"){binary(out+".final.iram",SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());binary(out+".final.bwram",SuperFamicom::sa1.bwram.data(),SuperFamicom::sa1.bwram.size());}
 binary(out+".wram",SuperFamicom::cpu.wram,0x20000);host.screenshot(out+".ppm");std::cout<<"{\"mode\":\""<<mode<<"\",\"frames\":"<<frames<<",\"cases\":"<<caseIndex<<",\"sa1_completed\":"<<(saDone?"true":"false")<<",\"final_pc\":"<<SuperFamicom::cpu.r.pc.d<<"}\n";
 {std::ofstream f(out+".observer-summary.json");f<<"{\"nmi_entries\":"<<nmiCount<<",\"irq_entries\":"<<irqCount<<",\"nmi_during_bridge\":"<<nmiActive<<",\"irq_during_bridge\":"<<irqActive<<",\"publication_jobs\":"<<pubJob<<",\"final_job_active\":"<<(pubActive?"true":"false")<<"}\n";}
 SuperFamicom::cpu.researchWRAMPort=nullptr;SuperFamicom::cpu.researchTransfer=nullptr;SuperFamicom::cpu.researchMemory=nullptr;SuperFamicom::sa1.researchMemory=nullptr;SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;auto s=core.serialize();binary(out+".state",s.data(),s.size());core.unload();return on&&caseIndex<maxCases?10:0;
}
