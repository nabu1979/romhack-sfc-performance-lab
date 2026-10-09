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
 auto load(uint id,string,string,vector<string>) -> Load override {return {id,"NTSC"};}
 auto open(uint id,string name,vfs::file::mode mode,bool required) -> shared_pointer<vfs::file> override {
  if(name=="ipl.rom")return vfs::memory::file::open(ipl,64);
  if(name=="manifest.bml")return vfs::memory::file::open(manifest.data(),manifest.size());
  if(name=="program.rom")return vfs::memory::file::open(rom.data(),rom.size());
  if(required)std::cerr<<"missing "<<id<<" "<<name.data()<<"\n";
  return {};
 }
};
int main(int argc,char** argv){
 if(argc!=5 && argc!=6)return 2;
 Host host(argv[1],argv[2]);if(host.rom.size()!=32768)return 3;
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.power();
 SuperFamicom::random.seed(0,0);
 // Deterministic synthetic initial state; code and data are all self-authored.
 memset(SuperFamicom::cpu.wram,0xa5,sizeof(SuperFamicom::cpu.wram));
 memset(SuperFamicom::sa1.iram.data(),0x5a,SuperFamicom::sa1.iram.size());
 memset(SuperFamicom::sa1.bwram.data(),0x96,SuperFamicom::sa1.bwram.size());
 for(unsigned i=0;i<1024;i++){
  SuperFamicom::cpu.wram[0x1000+i]=(i*17+3)&255;
  if(std::string(argv[4]).find("sa1-")==0)SuperFamicom::sa1.bwram.data()[i]=(i*17+3)&255;
 }
 memcpy(SuperFamicom::cpu.wram+0x8000,host.rom.data()+0x400,std::string(argv[4]).find("layout-")==0 ? 2048 : 256);
 if(std::string(argv[4]).find("-iram")!=std::string::npos)memcpy(SuperFamicom::sa1.iram.data(),host.rom.data()+0x1000,256);
 SuperFamicom::sa1.researchEnabled = argc==5;
 std::vector<std::pair<uint,uint>> events;
 std::vector<uint8_t> startWram;
 std::vector<std::pair<unsigned,std::vector<uint8_t>>> checkpoints;
 SuperFamicom::bus.map([](uint,uint8 d)->uint8{return d;},[&](uint,uint8 data){events.emplace_back(data,SuperFamicom::cpu.researchMasterCycles()); if(data==1) startWram.assign(SuperFamicom::cpu.wram,SuperFamicom::cpu.wram+sizeof(SuperFamicom::cpu.wram)); if(data==2 || data==4) checkpoints.emplace_back(data,std::vector<uint8_t>(SuperFamicom::cpu.wram,SuperFamicom::cpu.wram+sizeof(SuperFamicom::cpu.wram)));},"00:2fff");
 for(int frame=0;frame<4&& (events.empty()||events.back().first!=255);frame++)core.run();
 for(auto& checkpoint:checkpoints){std::ofstream f(std::string(argv[3])+".checkpoint"+std::to_string(checkpoint.first),std::ios::binary);f.write((char*)checkpoint.second.data(),checkpoint.second.size());}
 std::ofstream startout(std::string(argv[3])+".start-wram",std::ios::binary);
 startout.write((char*)startWram.data(),startWram.size());
 std::ofstream out(argv[3],std::ios::binary);
 out.write((char*)SuperFamicom::cpu.wram,sizeof(SuperFamicom::cpu.wram));
 out.write((char*)SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());
 out.write((char*)SuperFamicom::sa1.bwram.data(),SuperFamicom::sa1.bwram.size());
 std::cout<<"{\"events\":[";
 for(size_t i=0;i<events.size();i++){if(i)std::cout<<",";std::cout<<"["<<events[i].first<<","<<events[i].second<<"]";}
 std::cout<<"],\"iram_bytes\":"<<SuperFamicom::sa1.iram.size()<<",\"bwram_bytes\":"<<SuperFamicom::sa1.bwram.size()<<",\"sa1_start\":"<<SuperFamicom::sa1.researchStart<<",\"sa1_end\":"<<SuperFamicom::sa1.researchEnd<<"}\n";
 auto state=core.serialize();
 std::ofstream stateout(std::string(argv[3])+".state",std::ios::binary);
 stateout.write((char*)state.data(),state.size());
 bool done=!events.empty()&&events.back().first==255;core.unload();return done?0:6;
}
