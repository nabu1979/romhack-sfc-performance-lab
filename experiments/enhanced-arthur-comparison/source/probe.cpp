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
#include <unordered_map>
#include "synthetic-save.hpp"
static uint64_t digest(uint64_t h,uint64_t v){for(unsigned i=0;i<8;i++){h^=(v>>(i*8))&255;h*=1099511628211ULL;}return h;}
static uint64_t dmaBytes=0,dmaHash=1469598103934665603ULL;
struct Host : Emulator::Platform {
 shared_pointer<SyntheticSave> save; unsigned saveReads=0,saveWrites=0,unexpected=0;
 bool synthetic=false;std::vector<std::pair<std::string,unsigned>> opens;
 std::vector<uint8_t> rom,manifest,ipl; unsigned frame=0,mask=0,w=0,h=0;
 std::vector<uint16_t> pixels; uint64_t samples=0; double energy=0; uint64_t audioHash=1469598103934665603ULL,videoHash=1469598103934665603ULL;
 Host(const char* r,const char* m,const char* i) {
  if(const char* v=getenv("SFC_SYNTHETIC_SAVE")){if(std::string(v)!="0"&&std::string(v)!="1")exit(30);synthetic=true;save=new SyntheticSave(std::stoul(v));}
  for(auto pair:{std::make_pair(r,&rom),std::make_pair(m,&manifest),std::make_pair(i,&ipl)}){
   std::ifstream f(pair.first,std::ios::binary);pair.second->assign(std::istreambuf_iterator<char>(f),{});
  }
 }
 auto load(uint id,string,string,vector<string>) -> Load override {return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required) -> shared_pointer<vfs::file> override {
  if(synthetic)opens.emplace_back(name.data(),(unsigned)mode);
  if(name=="ipl.rom")return vfs::memory::file::open(ipl.data(),ipl.size());
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(synthetic&&name=="save.ram") {if(mode==vfs::file::mode::read)++saveReads;else if(mode==vfs::file::mode::write)++saveWrites;else exit(31);save->seek(0);return save;}
  if(name=="msu1/data.rom"&&mode==vfs::file::mode::read)return {}; // pinned optional probe; explicitly unavailable
  if(synthetic)++unexpected;
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";return {};
 }
 auto videoFrame(const uint16* data,uint pitch,uint width,uint height,uint scale)->void override{
  w=width;h=height;pixels.resize(w*h);
  for(unsigned y=0;y<h;y++)memcpy(pixels.data()+y*w,(const char*)data+y*pitch,w*2);
  videoHash=1469598103934665603ULL;for(auto c:pixels)videoHash=digest(videoHash,c);
 }
 auto audioFrame(const double* s,uint n)->void override{for(unsigned i=0;i<n;i++){energy+=s[i]*s[i];samples++;uint64_t bits;memcpy(&bits,s+i,8);audioHash=digest(audioHash,bits);}}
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
static unsigned entryPC,maxCases,prevPC=0,rootS=0,saPrev=0,saRootS=0,rootReturn=3,saReturn=3,captureSeen=0,captureStride=1;
static std::vector<unsigned> returns;
static bool active=false,seeded=false,saActive=false,saDone=false;
static uint32_t beginClock=0;static uint64_t saBegin=0;
static unsigned caseIndex=0;static std::vector<unsigned> trace,saTrace;
static std::vector<uint8_t> ramBefore,saIramBefore,saBwBefore;
static std::vector<unsigned> entryRegs,saEntry;
struct Access {unsigned pc,address,value;bool write;};
static std::vector<Access> accesses,saAccesses;
static unsigned currentFrame=0,entryFrame=0;
struct Hot {uint64_t cycles=0;unsigned count=0,maximum=0,first=0,last=0;};
static std::unordered_map<unsigned,Hot> hotspots;static bool profiling=false;static uint32_t instructionStart=0;static unsigned profPC=0;
static std::vector<unsigned> seenDescriptors;
static bool saveWatch=false;static std::string saveMapper;static unsigned saveReadsBus=0,saveWritesBus=0,unsafeTransferPaths=0;static std::ofstream saveEvents;
static void watchSave(unsigned pc,unsigned address,unsigned value,bool write,unsigned origin){
 if(!saveWatch)return;unsigned bank=address>>16,lo=address&65535;
 bool hit=saveMapper=="sa1"?((bank>=0x40&&bank<=(origin==1?0x5f:0x4f))||((bank&0x7f)<0x40&&lo>=0x6000&&lo<0x8000)||(origin==1&&bank>=0x60&&bank<=0x6f)):
 saveMapper=="hirom"?((bank&0x7f)>=0x20&&(bank&0x7f)<=0x3f&&lo>=0x6000&&lo<0x8000):((bank&0x7f)>=0x70&&(bank&0x7f)<=0x7d||(bank>=0xf0));
 if(hit){if(write)++saveWritesBus;else ++saveReadsBus;saveEvents<<pc<<" "<<address<<" "<<value<<" "<<write<<" "<<origin<<"\n";}
 if(write&&((bank&0x7f)<0x40)&&((lo==0x420b&&value)||((lo==0x2230||lo==0x2236||lo==0x2237||lo==0x2247||lo==0x224f)&&saveMapper=="sa1")))++unsafeTransferPaths;
 if(!write&&saveMapper=="sa1"&&(bank&0x7f)<0x40&&(lo==0x230c||lo==0x230d))++unsafeTransferPaths;
}
static void saveSnapshot(const std::string& suffix){
 auto& c=SuperFamicom::cartridge;auto& a=SuperFamicom::sa1;
 auto* data=c.has.SA1?a.bwram.data():c.ram.data();auto size=c.has.SA1?a.bwram.size():c.ram.size();
 std::ofstream f(out+".save-"+suffix,std::ios::binary);f.write((const char*)data,size);
}
struct PubConfig {unsigned nmi=0,irq=0,gate=0,gateBytes=2;std::vector<std::pair<unsigned,unsigned>> ranges;};
static PubConfig pub;static std::ofstream publog,pubboundaries,jobTransfers;static unsigned jobTransferEvents=0;static unsigned nmiCount=0,irqCount=0,nmiActive=0,irqActive=0;static std::vector<unsigned> pubEntry;static unsigned pubExpectedReturn=0xffffff;static unsigned pubJob=0,pubRoot=0,pubEvents=0;static bool pubActive=false;static std::vector<unsigned> interruptStack;
static void pubEvent(SuperFamicom::CPU& c,unsigned address,unsigned value,bool write,unsigned dma){
 if(!publog.is_open())return;unsigned bank=address>>16,lo=address&65535,off=0xffffffff;
 if(bank==0x7e||bank==0x7f)off=address-0x7e0000;else if((bank&0x7f)<0x40&&lo<0x2000)off=lo;
 bool wanted=off>=pub.gate&&off<pub.gate+pub.gateBytes;
 for(auto range:pub.ranges)if(off>=range.first&&off<range.second)wanted=true;
 if(!wanted)return;if(++pubEvents>2000000)exit(16);
 publog<<currentFrame<<" "<<prevPC<<" "<<address<<" "<<value<<" "<<write<<" "<<dma<<" "<<interruptStack.size()<<" "<<pubJob<<" "<<pubActive<<" "<<c.researchMasterCycles()<<"\n";
}
static void cpuWRAMPort(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){pubEvent(c,address,value,write,2);}
static void cpuTransfer(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){++dmaBytes;dmaHash=digest(dmaHash,address);dmaHash=digest(dmaHash,value|(write?256:0));if(pubActive&&jobTransfers.is_open()){if(++jobTransferEvents>500000)exit(44);jobTransfers<<pubJob<<" "<<currentFrame<<" "<<prevPC<<" "<<address<<" "<<(unsigned)value<<" "<<write<<" "<<c.researchMasterCycles()<<"\n";}pubEvent(c,address,value,write,true);watchSave(prevPC,address,value,write,2);}
static std::vector<unsigned> seedRegs;
static std::ofstream mathLog;static uint32_t mathStart=0;static unsigned mathKind=0;
static std::vector<uint8_t> seedRam;
template<class T> static std::vector<unsigned> regs(T& c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(uint8_t)c.r.p,c.r.b,(unsigned)c.r.e};}
static void binary(const std::string& path,const uint8_t* p,size_t n){std::ofstream f(path,std::ios::binary);f.write((const char*)p,n);}
static void arr(std::ostream& o,const std::vector<unsigned>& a){o<<"[";for(size_t i=0;i<a.size();i++){if(i)o<<",";o<<a[i];}o<<"]";}
static void result(const std::string& path,const std::vector<unsigned>& in,const std::vector<unsigned>& ex,const std::vector<unsigned>& pcs,uint64_t clocks,unsigned returnPC){std::ofstream f(path);f<<"{\"entry\":";arr(f,in);f<<",\"exit\":";arr(f,ex);f<<",\"cycles\":"<<clocks<<",\"return_pc\":"<<returnPC<<",\"trace\":";arr(f,pcs);f<<"}\n";}
static void savebus(const std::string& path,const std::vector<Access>& events){std::ofstream f(path);for(auto e:events)f<<e.pc<<" "<<e.address<<" "<<e.value<<" "<<e.write<<"\n";}
static void cpuMemory(SuperFamicom::CPU& c,unsigned address,uint8_t value,bool write){unsigned lo=address&65535; if((address&0x7f0000)<0x400000){if(write&&(lo==0x4203||lo==0x4206)){mathStart=c.researchMasterCycles();mathKind=lo;}if(!write&&lo>=0x4214&&lo<=0x4217)mathLog<<currentFrame<<","<<prevPC<<","<<mathKind<<","<<(uint32_t)(c.researchMasterCycles()-mathStart)<<","<<lo<<","<<(unsigned)value<<"\n";}pubEvent(c,address,value,write,false);watchSave(prevPC,address,value,write,0);if(active){if(accesses.size()>=500000)exit(14);accesses.push_back({prevPC,address,value,write});}}
static void saMemory(SuperFamicom::SA1& s,unsigned address,uint8_t value,bool write){watchSave(saPrev,address,value,write,1);if(saActive){if(saAccesses.size()>=500000)exit(15);saAccesses.push_back({saPrev,address,value,write});}}
// Explicit active test mode, never enabled by passive publication capture.
// Execute real native NOPs, restoring the one temporary WRAM byte and PC before
// the core may service pending interrupts. This is not a SA-1/live-ROM adapter.
struct PhaseChallenge {
 bool enabled=false,started=false,patched=false,finished=false;
 unsigned job=0,pc=0,visit=0,hits=0,requested=0,done=0,opcode=0;
 unsigned gate=0,forced=256,entryGate=0,startFrame=0,endFrame=0,startNmi=0,endNmi=0;
 uint32_t startClock=0,endClock=0;std::vector<unsigned> beforeRegs,initialRegs;
};
static PhaseChallenge phase;
static void phaseBefore(SuperFamicom::CPU& c){
 if(!phase.enabled||phase.finished||!pubActive||pubJob!=phase.job||prevPC!=phase.pc)return;
 if(!phase.started){if(++phase.hits!=phase.visit)return;phase.started=true;phase.entryGate=c.wram[phase.gate];if(phase.entryGate!=0)exit(49);phase.startFrame=currentFrame;phase.startClock=c.researchMasterCycles();phase.startNmi=nmiCount;phase.initialRegs=regs(c);binary(out+".phase-start.wram",c.wram,0x20000);if(phase.forced<256)c.wram[phase.gate]=phase.forced;}
 unsigned off=phase.pc-0x7e0000;if(c.wram[off]!=phase.opcode||phase.patched)exit(45);
 phase.beforeRegs=regs(c);if(phase.beforeRegs!=phase.initialRegs)exit(50);c.wram[off]=0xea;phase.patched=true;
}
static void phaseAfter(SuperFamicom::CPU& c){
 if(!phase.patched)return;
 unsigned off=phase.pc-0x7e0000;if(prevPC!=phase.pc||c.r.pc.d!=phase.pc+1||regs(c)!=phase.beforeRegs||c.wram[off]!=0xea)exit(46);
 c.wram[off]=phase.opcode;c.r.pc.d=phase.pc;phase.patched=false;
 if(++phase.done==phase.requested){phase.finished=true;phase.endFrame=currentFrame;phase.endClock=c.researchMasterCycles();phase.endNmi=nmiCount;result(out+".phase-registers.json",phase.initialRegs,regs(c),{},(uint32_t)(phase.endClock-phase.startClock),phase.pc);binary(out+".phase-end.wram",c.wram,0x20000);}
}
static std::ofstream scene,unique,updateLog,kernelLog,avLog;

static uint64_t hashBytes(const uint8_t* p,unsigned n){uint64_t h=1469598103934665603ULL;for(unsigned i=0;i<n;++i){h^=p[i];h*=1099511628211ULL;}return h;}
static uint64_t objectHash(const uint8_t* p){uint64_t h=1469598103934665603ULL;for(unsigned i=0;i<0xd75;i++){unsigned v=p[i];if(i%0x41==5)v&=0x7f;h^=v;h*=1099511628211ULL;}return h;}
static uint32_t kernelStart[3]={};static unsigned kernelHits[3]={};
static unsigned chouBridgeReturn=0xffffff; static bool chouBridge=false; static uint32_t chouBridgeClock=0; static unsigned chouBridgeJobs=0,chouBridgeNmi=0,chouBridgeIrq=0;
static bool uniqueEnabled=false;
static std::unordered_map<unsigned,unsigned> sites;
static unsigned updates=0,shortUpdates=0,yields=0,nmis=0;
static unsigned updatePC=0x01b223,yieldPC=0x01a728,nmiPC=0x81f7;
static void observeCPU(SuperFamicom::CPU& c,bool before){
 if(before){
  if(mode=="oracle" && !seeded){
   memcpy(c.wram,seedRam.data(),seedRam.size());c.r.e=seedRegs[7];c.r.p=seedRegs[5];c.r.a.w=seedRegs[0];c.r.x.w=seedRegs[1];c.r.y.w=seedRegs[2];c.r.s.w=seedRegs[3];c.r.d.w=seedRegs[4];c.r.b=seedRegs[6];c.r.pc.d=entryPC;seeded=true;
  }
  prevPC=c.r.pc.d;
  unsigned logicalPC=prevPC&0x7fffff;
  if(prevPC==0xa09000){chouBridge=true;chouBridgeClock=c.researchMasterCycles();++chouBridgeJobs;}
  if(chouBridge&&logicalPC==0x81f7)++chouBridgeNmi;
  if(chouBridge&&logicalPC==0x83a4)++chouBridgeIrq;
  if(chouBridge&&(prevPC==chouBridgeReturn||logicalPC==0x185bb)){kernelLog<<currentFrame<<","<<(logicalPC==0x185bb?4:3)<<","<<chouBridgeJobs<<","<<(uint32_t)(c.researchMasterCycles()-chouBridgeClock)<<"\n";chouBridge=false;}

  if(logicalPC==updatePC){++updates;updateLog<<currentFrame<<","<<updates<<","<<hashBytes(c.wram+0x43c,0xd75)<<","<<objectHash(c.wram+0x43c)<<","<<hashBytes(c.wram+0xf100,544)<<","<<(unsigned)c.wram[0x2c3]<<","<<(unsigned)c.wram[0x1fb9]<<","<<(unsigned)(c.wram[0x15dd]|c.wram[0x15de]<<8)<<","<<(unsigned)(c.wram[0x15e1]|c.wram[0x15e2]<<8)<<"\n";}
  if(logicalPC==0x01803d)++shortUpdates;if(logicalPC==yieldPC)++yields;if(logicalPC==nmiPC)++nmis;
  const unsigned begins[]={0x184c3,0x18593,0x185bb};const unsigned ends[]={0x18592,0x185ba,0x18672};
  for(unsigned k=0;k<3;++k){if(logicalPC==begins[k]){kernelStart[k]=c.researchMasterCycles();++kernelHits[k];}if(logicalPC==ends[k])kernelLog<<currentFrame<<","<<k<<","<<kernelHits[k]<<","<<(uint32_t)(c.researchMasterCycles()-kernelStart[k])<<"\n";}
  unsigned key=(prevPC<<2)|(c.r.p.m<<1)|c.r.p.x;
  if(uniqueEnabled&&sites.emplace(key,1).second)unique<<currentFrame<<" "<<c.disassemble().data()<<"\n";
  if(profiling){instructionStart=c.researchMasterCycles();profPC=prevPC;}
  if(publog.is_open()){if(prevPC==pub.nmi){++nmiCount;if(pubActive)++nmiActive;}if(prevPC==pub.irq){++irqCount;if(pubActive)++irqActive;}if(prevPC==pub.nmi||prevPC==pub.irq)interruptStack.push_back(c.r.s.w);if(!pubActive&&prevPC==entryPC){pubActive=true;pubRoot=c.r.s.w;pubEntry=regs(c);pubExpectedReturn=pubRoot+rootReturn<0x2000?(((rootReturn==3?c.wram[pubRoot+3]:(prevPC>>16))<<16)|(((c.wram[pubRoot+1]|(c.wram[pubRoot+2]<<8))+1)&65535)):0xffffff;++pubJob;}}
  if(!active && caseIndex<maxCases && prevPC==entryPC && ((captureSeen++ % captureStride)==0) && (!getenv("SFC_UNIQUE_DESCRIPTOR") || std::find(seenDescriptors.begin(),seenDescriptors.end(),(c.r.b<<16)|c.r.y.w)==seenDescriptors.end())){seenDescriptors.push_back((c.r.b<<16)|c.r.y.w);entryFrame=currentFrame;if(saveWatch)saveSnapshot("entry");active=true;entryRegs=regs(c);rootS=c.r.s.w;beginClock=c.researchMasterCycles();ramBefore.assign(c.wram,c.wram+0x20000);trace.clear();accesses.clear();}
  if(active){if(trace.size()>=250000){std::cerr<<"trace overflow\n";exit(12);}trace.push_back(prevPC);}
  phaseBefore(c);
 }else {
 phaseAfter(c);
 if(profiling){auto& h=hotspots[profPC];unsigned d=(uint32_t)(c.researchMasterCycles()-instructionStart);h.cycles+=d;h.maximum=std::max(h.maximum,d);if(!h.count)h.first=currentFrame;++h.count;h.last=currentFrame;}
 if(publog.is_open()){if(!interruptStack.empty()&&c.r.s.w==((interruptStack.back()+4)&65535))interruptStack.pop_back();if(pubActive&&std::find(returns.begin(),returns.end(),prevPC)!=returns.end()&&c.r.s.w==((pubRoot+rootReturn)&65535)){pubActive=false;pubboundaries<<pubJob<<" "<<currentFrame;for(auto v:pubEntry)pubboundaries<<" "<<v;for(auto v:regs(c))pubboundaries<<" "<<v;pubboundaries<<" "<<pubExpectedReturn<<" "<<c.r.pc.d<<"\n";}}
 if(active && std::find(returns.begin(),returns.end(),prevPC)!=returns.end() && c.r.s.w==((rootS+rootReturn)&65535)){
  std::string stem=out+".case"+std::to_string(caseIndex++);binary(stem+".input",ramBefore.data(),ramBefore.size());binary(stem+".output",c.wram,0x20000);result(stem+".json",entryRegs,regs(c),trace,(uint32_t)(c.researchMasterCycles()-beginClock),c.r.pc.d);savebus(stem+".bus.tsv",accesses);{std::ofstream f(stem+".frames.json");f<<"{\"entry_frame\":"<<entryFrame<<",\"exit_frame\":"<<currentFrame<<"}\n";}active=false;if(saveWatch)saveSnapshot("exit");
  if(mode!="capture" && caseIndex>=maxCases)c.r.stp=true;
 }
 }
}
static void observeSA1(SuperFamicom::SA1& s,bool before){
 if(before){saPrev=s.r.pc.d;if(!saDone&&!saActive&&saPrev==(getenv("CHOU_SA1_ENTRY")?std::stoul(getenv("CHOU_SA1_ENTRY"),nullptr,16):0x400)){saActive=true;saEntry=regs(s);saRootS=s.r.s.w;saBegin=s.researchCycles;saIramBefore.assign(s.iram.data(),s.iram.data()+s.iram.size());saBwBefore.assign(s.bwram.data(),s.bwram.data()+s.bwram.size());}
  if(saActive){if(saTrace.size()>=250000)exit(13);saTrace.push_back(saPrev);}
 }else if(saActive && s.r.s.w==((saRootS+saReturn)&65535) && s.r.pc.d>=0x700 && s.r.pc.d<0x800){saActive=false;saDone=true;result(out+".sa1.json",saEntry,regs(s),saTrace,s.researchCycles-saBegin,s.r.pc.d);savebus(out+".sa1.bus.tsv",saAccesses);binary(out+".sa1.iram.input",saIramBefore.data(),saIramBefore.size());binary(out+".sa1.iram.output",s.iram.data(),s.iram.size());binary(out+".sa1.bwram.input",saBwBefore.data(),saBwBefore.size());binary(out+".sa1.bwram.output",s.bwram.data(),s.bwram.size());}
}
int main(int argc,char** argv){
 if(argc<12){std::cerr<<"rom manifest ipl frames output input-file capture|oracle|fixture entry-pc return-pcs max-cases seed-stem-or-dash\n";return 2;}
 if(const char* v=getenv("CHOU_BRIDGE_RETURN"))chouBridgeReturn=std::stoul(v,nullptr,16);
 Host host(argv[1],argv[2],argv[3]);if(host.rom.size()!=0x100000)return 60;nmiPC=host.rom[0x7fea]|host.rom[0x7feb]<<8;if(host.rom[0x7fd6]==2){updatePC=0x01b2a8;yieldPC=0x01a77e;}if(host.ipl.size()!=64)return 3;unsigned frames=std::stoul(argv[4]);out=argv[5];mode=argv[7];entryPC=std::stoul(argv[8],nullptr,16);maxCases=std::stoul(argv[10]);seed=argv[11];
 {std::istringstream ss(argv[9]);std::string s;while(std::getline(ss,s,','))returns.push_back(std::stoul(s,nullptr,16));}
 std::vector<unsigned> masks(frames,0);std::ifstream inputs(argv[6]);unsigned f,v;while(inputs>>f>>v)if(f<frames)masks[f]=v;
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("System/Serialization/Method","Strict");core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 if(host.synthetic){if(getenv("SFC_RESUME_STATE"))return 32;const char* m=getenv("SFC_SAVE_MAPPER");if(!m)return 33;saveMapper=m;if(saveMapper!="hirom"&&saveMapper!="lorom"&&saveMapper!="sa1")return 34;saveWatch=true;saveEvents.open(out+".save-bus.tsv");saveSnapshot("loaded");{std::ofstream f(out+".allocation.json");auto& c=SuperFamicom::cartridge;f<<"{\"program_bytes\":"<<(c.has.SA1?SuperFamicom::sa1.rom.size():c.rom.size())<<",\"save_bytes\":"<<(c.has.SA1?SuperFamicom::sa1.bwram.size():c.ram.size())<<",\"sa1\":"<<(c.has.SA1?"true":"false")<<"}\n";}}
 if(const char* state=getenv("SFC_RESUME_STATE")){std::ifstream f(state,std::ios::binary);std::vector<uint8_t> b((std::istreambuf_iterator<char>(f)),{});serializer s(b.data(),b.size());if(!core.unserialize(s))return 17;}
 if(seed!="-"){std::ifstream file(seed+".input",std::ios::binary);std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(file)),{});if(bytes.size()!=0x20000)return 7;seedRam=bytes;memcpy(SuperFamicom::cpu.wram,bytes.data(),bytes.size());std::ifstream r(seed+".regs");while(r>>v)seedRegs.push_back(v);if(seedRegs.size()!=8)return 8;}
 if(mode=="fixture"){memset(SuperFamicom::sa1.iram.data(),0xa5,SuperFamicom::sa1.iram.size());if(!host.synthetic)memset(SuperFamicom::sa1.bwram.data(),0xa5,SuperFamicom::sa1.bwram.size());}
 if(const char* input=getenv("CHOU_SA1_INPUT")){std::ifstream f(input,std::ios::binary);std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(f)),{});if(bytes.size()!=0x20000||SuperFamicom::sa1.bwram.size()!=0x20000)return 51;memcpy(SuperFamicom::sa1.bwram.data(),bytes.data(),bytes.size());}
 if(const char* config=getenv("SFC_PUBLICATION_CONFIG")){std::ifstream f(config);f>>std::hex>>pub.nmi>>pub.irq>>pub.gate;unsigned a,b;while(f>>a>>b)pub.ranges.emplace_back(a,b);if(const char* v=getenv("SFC_PUBLICATION_GATE_BYTES"))pub.gateBytes=std::stoul(v);if(pub.gateBytes!=1&&pub.gateBytes!=2)return 43;publog.open(out+".publication.tsv");pubboundaries.open(out+".publication-boundaries.tsv");}
 if(getenv("SFC_TRANSFER_JOB_TRACE"))jobTransfers.open(out+".job-transfer.tsv");
 if(const char* config=getenv("SFC_PHASE_CHALLENGE")){
  std::ifstream f(config);unsigned expectedGate;f>>std::hex>>phase.job>>phase.pc>>phase.visit>>phase.requested>>phase.opcode>>phase.gate>>phase.forced>>expectedGate;
  if(!f||!publog.is_open()||mode!="capture"||!host.synthetic||phase.job<1||phase.pc<0x7e0000||phase.pc>=0x7fffff||phase.visit<1||phase.requested<1||phase.requested>50000||phase.opcode>255||phase.gate>=0x20000||phase.forced>256||expectedGate!=0)return 47;
  phase.enabled=true;
 }

 if(const char* v=getenv("SFC_ROOT_RETURN_BYTES"))rootReturn=std::stoul(v);if(rootReturn!=2&&rootReturn!=3)return 40;
 if(const char* v=getenv("SFC_SA1_RETURN_BYTES"))saReturn=std::stoul(v);if(saReturn!=2&&saReturn!=3)return 41;
 if(const char* v=getenv("SFC_CAPTURE_STRIDE"))captureStride=std::stoul(v);if(captureStride<1||captureStride>10000)return 42;
 profiling=getenv("SFC_PROFILE")!=nullptr;
 bool on=getenv("SFC_OBSERVER_OFF")==nullptr;if(!on&&mode!="capture")return 9;
 SuperFamicom::cpu.researchWRAMPort=on?cpuWRAMPort:nullptr;SuperFamicom::cpu.researchTransfer=on?cpuTransfer:nullptr;SuperFamicom::cpu.researchMemory=on?cpuMemory:nullptr;SuperFamicom::sa1.researchMemory=on?saMemory:nullptr;SuperFamicom::sa1.researchEnabled=on;SuperFamicom::cpu.researchInstruction=on?observeCPU:nullptr;SuperFamicom::sa1.researchInstruction=on?observeSA1:nullptr;
 if(const char* script=getenv("SFC_BUS_PROBE")){std::ifstream input(script);std::ofstream log(out+".mapping.tsv");char op;unsigned address,value;while(input>>op>>std::hex>>address>>value){if(op=='w')SuperFamicom::bus.write(address,value);else if(op=='r')log<<std::dec<<address<<" "<<(unsigned)SuperFamicom::bus.read(address,value)<<"\n";else return 35;}}
 mathLog.open(out+".math.csv");mathLog<<"frame,pc,kind,master_clocks_since_write,address,value\n";avLog.open(out+".frames-av.csv");avLog<<"frame,video_hash,audio_samples,audio_hash,dma_events,dma_hash\n";scene.open(out+".scenes.csv");uniqueEnabled=getenv("SFC_UNIQUE")!=nullptr;if(uniqueEnabled)unique.open(out+".unique.txt");updateLog.open(out+".updates.csv");kernelLog.open(out+".kernels.csv");
 updateLog<<"frame,ordinal,objects,objects_bank_normalized,oam,slot,mode,camx,camy\n";kernelLog<<"frame,kernel,ordinal,clocks_before_return\n";
 scene<<"frame,updates,short_updates,yields,nmi,pc,slot,nmi_counter,gate,queue,camx,camy\n";
 for(unsigned f=0;f<frames;f++){currentFrame=f;host.frame=f;host.mask=masks[f];core.run();auto& c=SuperFamicom::cpu;
 avLog<<f<<","<<host.videoHash<<","<<host.samples<<","<<host.audioHash<<","<<dmaBytes<<","<<dmaHash<<"\n";
 scene<<f<<","<<updates<<","<<shortUpdates<<","<<yields<<","<<nmis<<","<<c.r.pc.d<<","<<(unsigned)c.wram[0x2c3]<<","<<(unsigned)c.wram[0x2c4]<<","<<(unsigned)c.wram[0x379]<<","<<(unsigned)c.wram[0x37a]<<","<<(unsigned)(c.wram[0x15dd]|c.wram[0x15de]<<8)<<","<<(unsigned)(c.wram[0x15e1]|c.wram[0x15e2]<<8)<<"\n";
 }
 scene.close();unique.close();avLog.close();
 if(profiling){std::ofstream f(out+".profile.tsv");for(auto& pair:hotspots){auto h=pair.second;f<<pair.first<<" "<<h.count<<" "<<h.cycles<<" "<<h.maximum<<" "<<h.first<<" "<<h.last<<"\n";}}
 if(SuperFamicom::cartridge.has.SA1){binary(out+".final.iram",SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());binary(out+".final.bwram",SuperFamicom::sa1.bwram.data(),SuperFamicom::sa1.bwram.size());}
 {std::ofstream f(out+".chou-bridge.json");f<<"{\"jobs\":"<<chouBridgeJobs<<",\"nmi_inside\":"<<chouBridgeNmi<<",\"irq_inside\":"<<chouBridgeIrq<<",\"active_final\":"<<chouBridge<<"}\n";}
 if(host.synthetic){saveSnapshot("final");core.save();binary(out+".save-file",host.save->bytes.data(),host.save->bytes.size());}
 {std::ofstream f(out+".av.json");f<<"{\"samples\":"<<host.samples<<",\"energy\":"<<host.energy<<",\"width\":"<<host.w<<",\"height\":"<<host.h<<"}\n";}
 binary(out+".wram",SuperFamicom::cpu.wram,0x20000);host.screenshot(out+".ppm");std::cout<<"{\"mode\":\""<<mode<<"\",\"frames\":"<<frames<<",\"cases\":"<<caseIndex<<",\"sa1_completed\":"<<(saDone?"true":"false")<<",\"final_pc\":"<<SuperFamicom::cpu.r.pc.d<<"}\n";
 {std::ofstream f(out+".observer-summary.json");f<<"{\"nmi_entries\":"<<nmiCount<<",\"irq_entries\":"<<irqCount<<",\"nmi_during_bridge\":"<<nmiActive<<",\"irq_during_bridge\":"<<irqActive<<",\"publication_jobs\":"<<pubJob<<",\"final_job_active\":"<<(pubActive?"true":"false")<<"}\n";}
 if(phase.enabled){std::ofstream f(out+".phase-summary.json");f<<"{\"enabled\":true,\"started\":"<<phase.started<<",\"finished\":"<<phase.finished<<",\"byte_left_patched\":"<<phase.patched<<",\"final_interrupt_depth\":"<<interruptStack.size()<<",\"job\":"<<phase.job<<",\"instruction_pc\":"<<phase.pc<<",\"visit\":"<<phase.visit<<",\"requested_nops\":"<<phase.requested<<",\"executed_nops\":"<<phase.done<<",\"expected_opcode\":"<<phase.opcode<<",\"gate_offset\":"<<phase.gate<<",\"entry_gate\":"<<phase.entryGate<<",\"forced_gate_value\":"<<phase.forced<<",\"start_frame\":"<<phase.startFrame<<",\"end_frame\":"<<phase.endFrame<<",\"start_clock\":"<<phase.startClock<<",\"end_clock\":"<<phase.endClock<<",\"nmi_during_delay\":"<<((phase.finished?phase.endNmi:nmiCount)-phase.startNmi)<<"}\n";if(!phase.finished||phase.patched||phase.entryGate!=0||!interruptStack.empty())return 48;}
 SuperFamicom::cpu.researchWRAMPort=nullptr;SuperFamicom::cpu.researchTransfer=nullptr;SuperFamicom::cpu.researchMemory=nullptr;SuperFamicom::sa1.researchMemory=nullptr;SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;if(!host.synthetic){auto samplesBefore=host.samples;auto s=core.serialize();binary(out+".state",s.data(),s.size());std::ofstream sf(out+".serialization.json");sf<<"{\"samples_before\":"<<samplesBefore<<",\"samples_after\":"<<host.samples<<",\"strict\":true}\n";}core.unload();if(host.synthetic){if(!core.load())return 36;core.power();saveSnapshot("reloaded");core.unload();{std::ofstream log(out+".vfs-opens.tsv");for(auto v:host.opens)log<<v.first<<" "<<v.second<<"\n";}std::ofstream f(out+".save-summary.json");f<<"{\"read_opens\":"<<host.saveReads<<",\"write_opens\":"<<host.saveWrites<<",\"read_bytes\":"<<host.save->reads<<",\"write_bytes\":"<<host.save->writes<<",\"overflow\":"<<host.save->overflow<<",\"unexpected_open_requests\":"<<host.unexpected<<",\"bus_reads\":"<<saveReadsBus<<",\"bus_writes\":"<<saveWritesBus<<",\"unsafe_transfer_or_vbr_accesses\":"<<unsafeTransferPaths<<"}\n";}return on&&caseIndex<maxCases?10:0;
}

