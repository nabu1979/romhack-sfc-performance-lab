// SPDX-License-Identifier: GPL-3.0-only
// Self-authored headless measurement frontend for pinned official bsnes.
#include <sfc/sfc.hpp>
#undef platform
#undef internal
#include <fstream>
#include <iostream>
#include <vector>
#include <iterator>
struct Host : Emulator::Platform {
 std::vector<uint8_t> rom,manifest;
 uint8_t ipl[64] = {0x2f,0xfe};
 Host(const char* r,const char* m) {
  std::ifstream a(r,std::ios::binary),b(m,std::ios::binary);
  rom.assign(std::istreambuf_iterator<char>(a),{});manifest.assign(std::istreambuf_iterator<char>(b),{});
  ipl[62]=0xc0;ipl[63]=0xff;
 }
 auto inputPoll(uint port,uint device,uint input) -> int16 override {return port==0 && input==4 ? 1 : 0;}
 auto load(uint id,string,string,vector<string>) -> Load override {return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required) -> shared_pointer<vfs::file> override {
  if(name=="ipl.rom")return vfs::memory::file::open(ipl,64);
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";
  return {};
 }
};

static uint32_t entryPC, returnPC, codeBase;
static bool active=false, complete=false;
static uint64_t beginCycle=0,endCycle=0,beginRefresh=0,endRefresh=0;
static unsigned beginA,beginX,beginY,beginP,beginD,beginDB,beginS,beginE;
static unsigned endA,endX,endY,endP,endD,endDB,endS,endE;
static std::vector<unsigned> path;
static void observe(SuperFamicom::SA1& sa,bool before){
 if(before && !active && !complete && sa.r.pc.d==entryPC){active=true;beginCycle=sa.researchCycles;beginA=sa.r.a.w;beginX=sa.r.x.w;beginY=sa.r.y.w;beginP=(uint8_t)sa.r.p;beginD=sa.r.d.w;beginDB=sa.r.b;beginS=sa.r.s.w;beginE=sa.r.e;}
 if(before && active)path.push_back(sa.r.pc.d);
 if(!before && active && sa.r.pc.d==returnPC){active=false;complete=true;endCycle=sa.researchCycles;endA=sa.r.a.w;endX=sa.r.x.w;endY=sa.r.y.w;endP=(uint8_t)sa.r.p;endD=sa.r.d.w;endDB=sa.r.b;endS=sa.r.s.w;endE=sa.r.e;}
}
static void observeCPU(SuperFamicom::CPU& sa,bool before){
 if(before && !active && !complete && sa.r.pc.d==entryPC){active=true;beginRefresh=sa.researchRefreshCycles;beginCycle=sa.researchMasterCycles();beginA=sa.r.a.w;beginX=sa.r.x.w;beginY=sa.r.y.w;beginP=(uint8_t)sa.r.p;beginD=sa.r.d.w;beginDB=sa.r.b;beginS=sa.r.s.w;beginE=sa.r.e;}
 if(before && active)path.push_back(sa.r.pc.d);
 if(!before && active && sa.r.pc.d==returnPC){active=false;complete=true;endRefresh=sa.researchRefreshCycles;endCycle=sa.researchMasterCycles();endA=sa.r.a.w;endX=sa.r.x.w;endY=sa.r.y.w;endP=(uint8_t)sa.r.p;endD=sa.r.d.w;endDB=sa.r.b;endS=sa.r.s.w;endE=sa.r.e;}
}
static uint32_t interfaceStartPC=0,interfaceEndPC=0;
static bool interfaceActive=false,interfaceComplete=false;
static uint64_t interfaceBegin=0,interfaceEnd=0;
static std::vector<unsigned> interfaceEntry,interfaceExit,dmaEntry,dmaExit;
static std::vector<unsigned> dmaRegs(SuperFamicom::CPU& c){std::vector<unsigned> out;for(unsigned i=0;i<7;i++)out.push_back(c.researchDMA(i));return out;}
static std::vector<unsigned> cpuRegs(SuperFamicom::CPU& c){return {c.r.a.w,c.r.x.w,c.r.y.w,(uint8_t)c.r.p,c.r.d.w,c.r.b,c.r.s.w,(unsigned)c.r.e};}
static void observeHandoff(SuperFamicom::CPU& c,bool before){
 if(!before)return;
 if(!interfaceActive && !interfaceComplete && c.r.pc.d==interfaceStartPC){interfaceActive=true;interfaceBegin=c.researchMasterCycles();interfaceEntry=cpuRegs(c);dmaEntry=dmaRegs(c);}
 if(interfaceActive && c.r.pc.d==interfaceEndPC){interfaceActive=false;interfaceComplete=true;interfaceEnd=c.researchMasterCycles();interfaceExit=cpuRegs(c);dmaExit=dmaRegs(c);}
}
static std::vector<std::vector<unsigned long long>> timeline, transfers;
static std::vector<unsigned> continuation;
static std::vector<std::vector<unsigned>> continuationRegs;
static bool tail=false;
static uint32_t phasePC=0;
static void boundaryCPU(SuperFamicom::CPU& c,bool before){
 observeHandoff(c,before);
 if(before && c.r.pc.d==0x82a6)tail=true;
 if(before && tail){continuation.push_back(c.r.pc.d);continuationRegs.push_back(cpuRegs(c));}
 if((before && (c.r.pc.d==phasePC || c.r.pc.d==interfaceStartPC || c.r.pc.d==interfaceEndPC || c.r.pc.d==0x82a6 || c.r.pc.d==0x8223 || c.r.pc.d==0x829e || c.r.pc.d==0x81c7)) || (!before && c.r.pc.d==0x82bc)){
  timeline.push_back({c.r.pc.d,c.researchMasterCycles(),c.wram[0x3c]|c.wram[0x3d]<<8,c.r.a.w,c.r.x.w,c.r.y.w,(uint8_t)c.r.p,c.r.d.w,c.r.b,c.r.s.w,(unsigned)c.r.e,c.vcounter(),c.hcounter()});
 }
}
static void dmaWrite(uint a,uint8 b,uint8 d){if(b==4 || b==0x22 || b==0x18 || b==0x19)transfers.push_back({a,b,d,SuperFamicom::cpu.researchMasterCycles()});}
static uint32_t word32(const std::vector<uint8_t>& x,unsigned n){return x[n]|x[n+1]<<8|x[n+2]<<16|x[n+3]<<24;}
int main(int argc,char** argv){
 if(argc!=6 && argc!=7)return 2;
 bool scpu=std::string(argv[5])=="scpu";bool combined=std::string(argv[5])=="combined";bool bwdp=true;
 Host host(argv[1],argv[2]);if(host.rom.size()!=1048576)return 3;
 std::ifstream input(argv[3],std::ios::binary);std::vector<uint8_t> values((std::istreambuf_iterator<char>(input)),{});
 if(values.size()!=131072)return 7; unsigned count=0;
 entryPC=word32(host.rom,0xfff00);returnPC=word32(host.rom,0xfff04);codeBase=word32(host.rom,0xfff08);
 phasePC=word32(host.rom,0xfff18);interfaceStartPC=word32(host.rom,0xfff0c);interfaceEndPC=word32(host.rom,0xfff10);
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.power();SuperFamicom::random.seed(0,0);
 memcpy(SuperFamicom::cpu.wram,values.data(),131072);
 memset(SuperFamicom::sa1.iram.data(),0x5a,SuperFamicom::sa1.iram.size());
 memset(SuperFamicom::sa1.bwram.data(),0x96,SuperFamicom::sa1.bwram.size());
 if(combined)memcpy(SuperFamicom::cpu.wram+0x18000,host.rom.data()+0x90000,word32(host.rom,0xfff14));
 else if(!scpu)memcpy(SuperFamicom::cpu.wram+0x8000,host.rom.data()+0x80100,256);
 if(codeBase==0x400)memcpy(SuperFamicom::sa1.iram.data()+0x400,host.rom.data()+0x81000,256);
 for(unsigned i=0;i<count;i++){unsigned p=6+i*3,addr=values[p]|values[p+1]<<8;if(addr>=0x10000)return 9;if(scpu || combined)SuperFamicom::cpu.wram[addr]=values[p+2];else if(addr<256 && !bwdp)SuperFamicom::sa1.iram.data()[addr]=values[p+2];else SuperFamicom::sa1.bwram.data()[addr]=values[p+2];}
 SuperFamicom::sa1.researchEnabled=argc==6;SuperFamicom::sa1.researchInstruction=scpu?nullptr:observe;SuperFamicom::cpu.researchInstruction=scpu?observeCPU:combined?boundaryCPU:nullptr;
 SuperFamicom::cpu.researchDMAWrite=dmaWrite;
 std::vector<std::pair<unsigned,unsigned>> events;
 SuperFamicom::bus.map([](uint,uint8 d)->uint8{return d;},[&](uint,uint8 data){events.emplace_back(data,SuperFamicom::cpu.researchMasterCycles());},"00:2fff");
 for(int frame=0;frame<4 && (events.empty()||events.back().first!=255);frame++)core.run();
 std::ofstream out(argv[4],std::ios::binary);out.write((char*)SuperFamicom::cpu.wram,sizeof(SuperFamicom::cpu.wram));out.write((char*)SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());out.write((char*)SuperFamicom::sa1.bwram.data(),SuperFamicom::sa1.bwram.size());
 std::cout<<"{\"complete\":"<<(complete?"true":"false")<<",\"partition_mc\":"<<(endCycle-beginCycle)<<",\"scpu_refresh_mc\":"<<(endRefresh-beginRefresh)<<",\"entry\":["<<beginA<<","<<beginX<<","<<beginY<<","<<beginP<<","<<beginD<<","<<beginDB<<","<<beginS<<","<<beginE<<"],\"exit\":["<<endA<<","<<endX<<","<<endY<<","<<endP<<","<<endD<<","<<endDB<<","<<endS<<","<<endE<<"],\"events\":[";
 for(size_t i=0;i<events.size();i++){if(i)std::cout<<",";std::cout<<"["<<events[i].first<<","<<events[i].second<<"]";}
 std::cout<<"],\"handoff_mc\":"<<(interfaceEnd-interfaceBegin)<<",\"interface_complete\":"<<(interfaceComplete?"true":"false")<<",\"interface_entry\":[";for(size_t i=0;i<interfaceEntry.size();i++){if(i)std::cout<<",";std::cout<<interfaceEntry[i];}std::cout<<"],\"interface_exit\":[";for(size_t i=0;i<interfaceExit.size();i++){if(i)std::cout<<",";std::cout<<interfaceExit[i];}std::cout<<"],\"dma_entry\":[";for(size_t i=0;i<dmaEntry.size();i++){if(i)std::cout<<",";std::cout<<dmaEntry[i];}std::cout<<"],\"dma_exit\":[";for(size_t i=0;i<dmaExit.size();i++){if(i)std::cout<<",";std::cout<<dmaExit[i];}std::cout<<"],\"path\":[";for(size_t i=0;i<path.size();i++){if(i)std::cout<<",";std::cout<<path[i];}std::cout<<"],\"interface_begin\":"<<interfaceBegin<<",\"interface_end\":"<<interfaceEnd<<",\"continuation\":[";for(size_t i=0;i<continuation.size();i++){if(i)std::cout<<",";std::cout<<continuation[i];}std::cout<<"],\"timeline\":[";
 for(size_t i=0;i<timeline.size();i++){if(i)std::cout<<",";std::cout<<"[";for(size_t j=0;j<timeline[i].size();j++){if(j)std::cout<<",";std::cout<<timeline[i][j];}std::cout<<"]";}
 std::cout<<"],\"continuation_regs\":[";for(size_t i=0;i<continuationRegs.size();i++){if(i)std::cout<<",";std::cout<<"[";for(size_t j=0;j<continuationRegs[i].size();j++){if(j)std::cout<<",";std::cout<<continuationRegs[i][j];}std::cout<<"]";}
 std::cout<<"],\"transfers\":[";for(size_t i=0;i<transfers.size();i++){if(i)std::cout<<",";std::cout<<"[";for(size_t j=0;j<transfers[i].size();j++){if(j)std::cout<<",";std::cout<<transfers[i][j];}std::cout<<"]";}std::cout<<"]}\n";
 auto state=core.serialize();std::ofstream stateout(std::string(argv[4])+".state",std::ios::binary);stateout.write((char*)state.data(),state.size());
 bool done=!events.empty()&&events.back().first==255;SuperFamicom::sa1.researchInstruction=nullptr;SuperFamicom::cpu.researchInstruction=nullptr;core.unload();return done?0:6;
}
