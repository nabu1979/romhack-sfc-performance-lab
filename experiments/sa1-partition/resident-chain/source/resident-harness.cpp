// SPDX-License-Identifier: GPL-3.0-only
// Self-authored resident-chain frontend for the pinned official bsnes core.
#include <sfc/sfc.hpp>
#undef platform
#undef internal
#include <fstream>
#include <iostream>
#include <vector>
#include <iterator>
struct Host : Emulator::Platform {
 std::vector<uint8_t> rom,manifest; uint8_t ipl[64]={0x2f,0xfe};
 Host(const char* r,const char* m){std::ifstream a(r,std::ios::binary),b(m,std::ios::binary);rom.assign(std::istreambuf_iterator<char>(a),{});manifest.assign(std::istreambuf_iterator<char>(b),{});ipl[62]=0xc0;ipl[63]=0xff;}
 auto load(uint id,string,string,vector<string>)->Load override{return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required)->shared_pointer<vfs::file> override{
  if(name=="ipl.rom")return vfs::memory::file::open(ipl,64);
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";return {};
 }
};
static unsigned entryPC,returnPC,interfaceStartPC,interfaceEndPC[2],coldStartPC,coldEndPC;
static uint64_t coldBegin=0,coldEnd=0;
static std::string dumpPrefix;
static void dumpMemory(const std::string& filename);
struct Interval { uint64_t begin=0,end=0; std::vector<unsigned> entry,exit,path,dmaEntry,dmaExit; };
static std::vector<Interval> parts,interfaces;
static bool active=false,interfaceActive=false;
template<class T>static std::vector<unsigned> regs(T& c){return {c.r.a.w,c.r.x.w,c.r.y.w,(uint8_t)c.r.p,c.r.d.w,c.r.b,c.r.s.w,(unsigned)c.r.e};}
static std::vector<unsigned> dmaRegs(SuperFamicom::CPU& c){std::vector<unsigned> r;for(unsigned i=0;i<7;i++)r.push_back(c.researchDMA(i));return r;}
static void observe(SuperFamicom::SA1& sa,bool before){
 if(before && !active && parts.size()<2 && sa.r.pc.d==entryPC){active=true;parts.emplace_back();parts.back().begin=sa.researchCycles;parts.back().entry=regs(sa);dumpMemory(dumpPrefix+".entry"+std::to_string(parts.size()));}
 if(before && active)parts.back().path.push_back(sa.r.pc.d);
 if(!before && active && sa.r.pc.d==returnPC){active=false;parts.back().end=sa.researchCycles;parts.back().exit=regs(sa);}
}
static void observeHandoff(SuperFamicom::CPU& c,bool before){
 if(!before)return;
 if(c.r.pc.d==coldStartPC && !coldBegin)coldBegin=c.researchMasterCycles();
 if(c.r.pc.d==coldEndPC && !coldEnd){coldEnd=c.researchMasterCycles();dumpMemory(dumpPrefix+".cold");}
 if(!interfaceActive && interfaces.size()<2 && c.r.pc.d==interfaceStartPC){interfaceActive=true;interfaces.emplace_back();auto& r=interfaces.back();r.begin=c.researchMasterCycles();r.entry=regs(c);r.dmaEntry=dmaRegs(c);}
 if(interfaceActive && c.r.pc.d==interfaceEndPC[interfaces.size()-1]){interfaceActive=false;auto& r=interfaces.back();r.end=c.researchMasterCycles();r.exit=regs(c);r.dmaExit=dmaRegs(c);}
}
static unsigned word32(const std::vector<uint8_t>& x,unsigned n){return x[n]|x[n+1]<<8|x[n+2]<<16|x[n+3]<<24;}
static void dumpMemory(const std::string& filename){std::ofstream out(filename,std::ios::binary);out.write((char*)SuperFamicom::cpu.wram,sizeof(SuperFamicom::cpu.wram));out.write((char*)SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());out.write((char*)SuperFamicom::sa1.bwram.data(),SuperFamicom::sa1.bwram.size());}
static void printArray(const std::vector<unsigned>& v){std::cout<<"[";for(size_t i=0;i<v.size();i++){if(i)std::cout<<",";std::cout<<v[i];}std::cout<<"]";}
static void intervals(const std::vector<Interval>& v){std::cout<<"[";for(size_t i=0;i<v.size();i++){if(i)std::cout<<",";auto& r=v[i];std::cout<<"{\"complete\":"<<(r.end?"true":"false")<<",\"begin_mc\":"<<r.begin<<",\"end_mc\":"<<r.end<<",\"mc\":"<<r.end-r.begin<<",\"entry\":";printArray(r.entry);std::cout<<",\"exit\":";printArray(r.exit);std::cout<<",\"dma_entry\":";printArray(r.dmaEntry);std::cout<<",\"dma_exit\":";printArray(r.dmaExit);std::cout<<",\"path\":";printArray(r.path);std::cout<<"}";}std::cout<<"]";}
int main(int argc,char** argv){
 if(argc!=6 && argc!=7)return 2;Host host(argv[1],argv[2]);if(host.rom.size()!=1048576)return 3;
 std::ifstream input(argv[3],std::ios::binary);std::vector<uint8_t> values((std::istreambuf_iterator<char>(input)),{});
 if(values.size()<6 || std::string(values.begin(),values.begin()+4)!="KRN1")return 7;
 unsigned count=values[4]|values[5]<<8;if(values.size()!=6+count*3)return 8;
 entryPC=word32(host.rom,0xfff00);returnPC=word32(host.rom,0xfff04);interfaceStartPC=word32(host.rom,0xfff0c);interfaceEndPC[0]=word32(host.rom,0xfff10);interfaceEndPC[1]=word32(host.rom,0xfff14);coldStartPC=word32(host.rom,0xfff18);coldEndPC=word32(host.rom,0xfff1c);dumpPrefix=argv[4];
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.power();SuperFamicom::random.seed(0,0);
 memset(SuperFamicom::cpu.wram,0xa5,sizeof(SuperFamicom::cpu.wram));memset(SuperFamicom::sa1.iram.data(),0x5a,SuperFamicom::sa1.iram.size());memset(SuperFamicom::sa1.bwram.data(),0x96,SuperFamicom::sa1.bwram.size());
 unsigned codeBytes=word32(host.rom,0xfff20),codeBase=word32(host.rom,0xfff24);
 if(codeBase<0x7f0000 || codeBase+codeBytes>0x800000 || codeBytes==0)return 9;
 // Install only the actual code; do not overwrite the rest of WRAM with ROM padding.
 memcpy(SuperFamicom::cpu.wram+(codeBase-0x7e0000),host.rom.data()+0x90000,codeBytes);memcpy(SuperFamicom::sa1.iram.data()+0x400,host.rom.data()+0x81000,256);
 for(unsigned i=0;i<count;i++){unsigned p=6+i*3,addr=values[p]|values[p+1]<<8;SuperFamicom::cpu.wram[addr]=values[p+2];}
 SuperFamicom::sa1.researchEnabled=argc==6;SuperFamicom::sa1.researchInstruction=observe;SuperFamicom::cpu.researchInstruction=observeHandoff;
 std::vector<std::pair<unsigned,unsigned>> events;std::vector<unsigned> snapshots;
 // Passive marker is installed for on/off alike. It observes, never seeds RAM or changes emulated clocks.
 SuperFamicom::bus.map([](uint,uint8 d)->uint8{return d;},[&](uint,uint8 data){events.emplace_back(data,SuperFamicom::cpu.researchMasterCycles());if(data==1 || data==2){dumpMemory(std::string(argv[4])+".job"+std::to_string(data));snapshots.push_back(data);}},"00:2fff");
 for(int frame=0;frame<4 && (events.empty()||events.back().first!=255);frame++)core.run();
 dumpMemory(argv[4]);auto state=core.serialize();std::ofstream stateout(std::string(argv[4])+".state",std::ios::binary);stateout.write((char*)state.data(),state.size());
 std::cout<<"{\"cold\":{\"begin_mc\":"<<coldBegin<<",\"end_mc\":"<<coldEnd<<",\"mc\":"<<coldEnd-coldBegin<<"},\"parts\":";intervals(parts);std::cout<<",\"interfaces\":";intervals(interfaces);std::cout<<",\"snapshots\":";printArray(snapshots);std::cout<<",\"events\":[";for(size_t i=0;i<events.size();i++){if(i)std::cout<<",";std::cout<<"["<<events[i].first<<","<<events[i].second<<"]";}std::cout<<"]}\n";
 bool done=events.size()==3 && events[0].first==1 && events[1].first==2 && events[2].first==255;SuperFamicom::sa1.researchInstruction=nullptr;SuperFamicom::cpu.researchInstruction=nullptr;core.unload();return done?0:6;
}
