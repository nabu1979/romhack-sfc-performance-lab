// SPDX-License-Identifier: GPL-3.0-only
// Finite migrated-fixture frontend; not a cold-boot port.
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
#include <map>
#include <set>
#include "stage6-resident-observed-sites.hpp"
#include "stage6-resident-observed-contexts.hpp"
#include "stage6-resident-runtime-sites.hpp"
#include <array>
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
// The fixture adapter pauses at a real foreground instruction boundary before
// making the one-time state migration. No RAM repair or speed edits run later.
static std::set<unsigned> allowed(observed_sites,observed_sites+sizeof(observed_sites)/sizeof(unsigned));
static std::map<unsigned,unsigned> unknown_cpu,unknown_sa1;
static std::set<unsigned> cpu_runtime(cpu_runtime_sites,cpu_runtime_sites+sizeof(cpu_runtime_sites)/sizeof(unsigned)),sa1_runtime(sa1_runtime_sites,sa1_runtime_sites+sizeof(sa1_runtime_sites)/sizeof(unsigned));
static std::set<std::array<unsigned,4>> expected_contexts;static std::map<std::array<unsigned,4>,unsigned> bad_contexts;
static uint64_t abi_checks=0,abi_bad=0,dma_checks=0,dma_bad=0,sa1_entry_bad=0,scope_bad=0,hdma_bad=0;
static std::vector<unsigned> bridge_context,dma_context;
static std::ofstream audio_trace,audio_ram,bridge_trace;
static bool observing=true;
static std::vector<unsigned> regs(SuperFamicom::CPU& c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(uint8_t)c.r.p,c.r.b,(unsigned)c.r.e};}
static std::vector<unsigned> dma(SuperFamicom::CPU& c){std::vector<unsigned> v;for(unsigned ch=0;ch<8;ch++)for(unsigned i=0;i<7;i++)v.push_back(c.readDMA(0x4300+ch*16+i,0));return v;}
static bool aligned=false,measuring=false,resident=false,install_sa1=false;
static uint64_t accepted=0,completed=0,sa1_dispatch=0,sa1_oam=0,sa1_ops=0,nmis=0,busy_rejects=0;
static unsigned frame_index=0,start_frame=0,last_frame=0;static uint32_t start_clock=0,nmi_clock=0;
static std::ofstream entries,exits,events,costs;static std::map<unsigned,unsigned> gaps;
static uint8_t* logical(){return resident?SuperFamicom::sa1.bwram.data():SuperFamicom::cpu.wram;}
static void snapshot(std::ofstream& f){f.write((char*)logical(),0x20000);}
static void observeCPU(SuperFamicom::CPU& c,bool before){
 if(!before)return;
 unsigned pc=c.r.pc.d;
 if(!aligned && pc==0x81c3 && c.wram[0x3c]==0){aligned=true;SuperFamicom::scheduler.leave(SuperFamicom::Scheduler::Event::Synchronized);}
 if(!measuring)return;
 if(pc==0x829e && getenv("SFC_UPDATE_POKE")){logical()[0x346]=2;logical()[0x350]=2;}
 if(!observing)return;
 if(resident && !(pc>=0x82a3&&pc<=0x82a5) && !(pc>=0x118800&&pc<0x118900)&&!(pc>=0x118b00&&pc<0x118b30)&&!(pc>=0x119000&&pc<0x119300)&&!(pc>=0x3600&&pc<0x3680)&&!cpu_runtime.count(pc)){if(!allowed.count(pc))unknown_cpu[pc]++;else {std::array<unsigned,4> context={pc,c.r.d.w,c.r.b,(unsigned)(uint8_t)c.r.p&0x30};if(!expected_contexts.count(context))bad_contexts[context]++;}}
 if(pc==0x99c2||pc==0x9a7a||pc==0x9a9f||pc==0x9a41||pc==0x9a62){auto word=[](unsigned p){return logical()[p]|logical()[p+1]<<8;};if(pc!=0x9a7a||word(0x1f26))audio_trace<<std::hex<<pc<<std::dec<<","<<accepted<<","<<nmis<<","<<word(0x1f24)<<","<<word(0x1f28)<<","<<word(0x1f16)<<","<<c.r.x.w<<"\n";if(pc==0x9a41||pc==0x9a62)audio_ram.write((char*)SuperFamicom::dsp.apuram,65536);}
 if(pc==0x829e){bridge_context=regs(c);dma_context=dma(c);scope_bad+=(logical()[0x32]!=4||logical()[0x33]||logical()[0x70]!=6||logical()[0x71]||logical()[0x86]!=6||logical()[0x87]);}
 if(pc==0x82a6 && !bridge_context.empty()){auto r=regs(c);abi_checks++;for(unsigned i:{3,4,6,7})abi_bad+=(r[i]!=bridge_context[i]);auto d=dma(c);dma_checks++;for(unsigned i=0;i<d.size();i++)dma_bad+=(d[i]!=dma_context[i]);bridge_trace<<accepted;for(auto v:r)bridge_trace<<","<<v;bridge_trace<<"\n";}
 if(resident&&c.hdmaEnable())hdma_bad++;
 if(pc==0x8223){nmis++;nmi_clock=c.researchMasterCycles();}
 if(pc==0x8241 && (logical()[0x3c]|logical()[0x3d]<<8))busy_rejects++;
 if(pc==0x829e){if(getenv("SFC_UPDATE_POKE")){logical()[0x346]=2;logical()[0x350]=2;}accepted++;snapshot(entries);start_clock=nmi_clock;start_frame=frame_index;if(accepted>1)gaps[frame_index-last_frame]++;last_frame=frame_index;events<<accepted<<",entry,"<<std::hex<<pc<<std::dec<<","<<c.r.s.w<<","<<c.r.d.w<<","<<unsigned(c.r.b)<<","<<unsigned((uint8_t)c.r.p)<<"\n";}
 if(pc==0x82ba){completed++;snapshot(exits);costs<<completed<<","<<start_frame<<","<<frame_index<<","<<(uint32_t)(c.researchMasterCycles()-start_clock)<<"\n";events<<completed<<",complete,"<<std::hex<<pc<<std::dec<<","<<c.r.s.w<<","<<c.r.d.w<<","<<unsigned(c.r.b)<<","<<unsigned((uint8_t)c.r.p)<<"\n";}
 if(pc==0xbc83||pc==0xbc89||pc==0xf421)events<<accepted<<",scpu-pass,"<<std::hex<<pc<<std::dec<<","<<c.r.a.w<<","<<c.r.x.w<<"\n";
}
static void observeSA1(SuperFamicom::SA1& s,bool before){
 if(!before)return;
 if(install_sa1){
  // Applied at an SA1 instruction boundary after the old OAM job is complete.
  if(s.r.pc.d<0x700 || s.r.pc.d>=0x800){std::cerr<<"unsafe SA1 migration PC\n";std::exit(9);}
  s.r.pc.d=0x000400;install_sa1=false;
 }
 if(!measuring||!resident||!observing)return;
 unsigned canon=s.r.pc.d-0x200000;
 if(!(s.r.pc.d>=0x400&&s.r.pc.d<0x46e)&&!(s.r.pc.d>=0x319000&&s.r.pc.d<0x319300)&&!sa1_runtime.count(s.r.pc.d)){if(!allowed.count(canon))unknown_sa1[canon]++;std::array<unsigned,4> context={canon,s.r.d.w,s.r.b,(unsigned)(uint8_t)s.r.p&0x30};if(!expected_contexts.count(context))bad_contexts[context]++;}
 if(s.r.pc.d==0x20878e)sa1_entry_bad+=(s.r.s.w!=0x1ec||s.r.d.w!=0x6000||s.r.b!=1||s.r.e);
 sa1_ops++;unsigned pc=s.r.pc.d;
 if(pc==0x20878e)sa1_dispatch++;
 if(pc==0x208ef1)sa1_oam++;
 if(pc==0x20bc83||pc==0x20bc89||pc==0x20f421)events<<accepted<<",sa1-pass,"<<std::hex<<pc<<std::dec<<","<<s.r.a.w<<","<<s.r.x.w<<"\n";
}
int main(int argc,char** argv){
 if(argc<8){std::cerr<<"baseline-rom manifest ipl frames output-prefix inputs fixture-state [resident-rom]\n";return 2;}
 for(auto& r:observed_contexts)expected_contexts.insert({r[0],r[1],r[2],r[3]});
 Host host(argv[1],argv[2],argv[3]);if(host.ipl.size()!=64)return 3;
 host.rom.resize(0x400000,255);memcpy(host.rom.data()+0x200000,host.rom.data(),0x200000);unsigned frames=std::stoul(argv[4]);std::string out=argv[5];
 std::vector<unsigned> masks(frames,0);std::ifstream in(argv[6]);unsigned f,v;while(in>>f>>v)if(f<frames)masks[f]=v;
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 {std::ifstream f(argv[7],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(f)),{});serializer s(b.data(),b.size());if(!core.unserialize(s))return 6;}
 SuperFamicom::cpu.researchInstruction=observeCPU;SuperFamicom::sa1.researchEnabled=true;SuperFamicom::sa1.researchInstruction=observeSA1;
 host.mask=0x8000;for(unsigned n=0;!aligned && n<30;n++)core.run();if(!aligned)return 7;
 auto& c=SuperFamicom::cpu;auto& s=SuperFamicom::sa1;
 std::ofstream init(out+".migration.json");init<<"{\"cpu_pc\":"<<c.r.pc.d<<",\"cpu_s\":"<<c.r.s.w<<",\"cpu_d\":"<<c.r.d.w<<",\"cpu_b\":"<<unsigned(c.r.b)<<",\"sa1_pc\":"<<s.r.pc.d<<",\"resident\":"<<(argc>8?"true":"false")<<"}\n";
 if(c.r.pc.d!=0x81c3||c.r.s.w!=0x1dff)return 8;
 if(argc>8){
  std::ifstream f(argv[8],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(f)),{});if(b.size()!=0x400000||s.rom.size()!=b.size())return 10;
  memcpy(s.rom.data(),b.data(),b.size());memcpy(s.bwram.data(),c.wram,0x20000);
  memcpy(s.iram.data()+0x300,b.data()+0x88200,0x100);memcpy(s.iram.data()+0x400,b.data()+0x88000,0x100);
  for(unsigned a:{0x1a05,0x1a45,0x1f05,0x1a62})if(s.bwram.data()[a]==0x7e||s.bwram.data()[a]==0x7f)s.bwram.data()[a]-=0x3e;
  unsigned end=c.wram[0x4e]|c.wram[0x4f]<<8;if(end<0x2800||end>0x2c00)return 12;for(unsigned a=0x2800;a<end;){unsigned len=s.bwram.data()[a+1]?6:11;if(a+len>end)return 12;if(len==11&&(s.bwram.data()[a+8]==0x7e||s.bwram.data()[a+8]==0x7f))s.bwram.data()[a+8]-=0x3e;a+=len;}
  c.r.d.w+=0x6000;for(unsigned a=0x200;a<0x240;a++)s.iram.data()[a]=0;
  // Switch banks through real CPU instructions; host-side writeIOCPU would
  // synchronize and resume the paused CPU in the middle of the migration.
  const uint8_t mapping[]={0x08,0x78,0xe2,0x20,0x48,0xa9,0,0x8f,0,0x42,0,0xa9,0x81,0x8f,0x20,0x22,0,0xa9,0x82,0x8f,0x21,0x22,0,0xaf,0x82,0x1e,0x40,0x8f,0,0x42,0,0x68,0x28,0x5c,0xc3,0x81,0};
  memcpy(s.iram.data()+0x600,mapping,sizeof(mapping));c.r.pc.d=0x3600;
  install_sa1=true;resident=true;
 }
 observing=getenv("SFC_OBSERVER_OFF")==nullptr;audio_trace.open(out+".audio-transfer.csv");audio_ram.open(out+".audio-completions.bin",std::ios::binary);bridge_trace.open(out+".bridge.csv");
 entries.open(out+".entries",std::ios::binary);exits.open(out+".exits",std::ios::binary);events.open(out+".events.csv");costs.open(out+".costs.csv");costs<<"update,start_frame,end_frame,nmi_to_release_mc\n";
 measuring=true;host.samples=0;host.energy=0;
 for(frame_index=0;frame_index<frames;frame_index++){host.mask=masks[frame_index];core.run();if(!getenv("SFC_UPDATE_POKE")){logical()[0x346]=2;logical()[0x350]=2;}}
 measuring=false;
 std::ofstream guards(out+".guards.json");guards<<"{\"evaluated\":"<<(observing?"true":"false")<<",\"context_bad_sites\":"<<bad_contexts.size()<<",\"abi_checks\":"<<abi_checks<<",\"abi_bad\":"<<abi_bad<<",\"dma_checks\":"<<dma_checks<<",\"dma_bad\":"<<dma_bad<<",\"sa1_entry_bad\":"<<sa1_entry_bad<<",\"scope_bad\":"<<scope_bad<<",\"hdma_bad\":"<<hdma_bad<<",\"unknown_cpu\":{";bool co=false;for(auto p:unknown_cpu){if(co)guards<<",";co=true;guards<<"\""<<std::hex<<p.first<<std::dec<<"\":"<<p.second;}guards<<"},\"unknown_sa1\":{";co=false;for(auto p:unknown_sa1){if(co)guards<<",";co=true;guards<<"\""<<std::hex<<p.first<<std::dec<<"\":"<<p.second;}guards<<"}}\n";
 std::ofstream context_out(out+".bad-contexts.csv");for(auto p:bad_contexts){for(auto v:p.first)context_out<<std::hex<<v<<",";context_out<<std::dec<<p.second<<"\n";}
 SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;
 host.screenshot(out+".ppm");
 std::ofstream ram(out+".ram",std::ios::binary);ram.write((char*)logical(),0x20000);
 std::cout<<"{\"frames\":"<<frames<<",\"accepted\":"<<accepted<<",\"completed\":"<<completed<<",\"sa1_dispatch\":"<<sa1_dispatch<<",\"sa1_oam\":"<<sa1_oam<<",\"sa1_instructions\":"<<sa1_ops<<",\"nmis\":"<<nmis<<",\"busy_rejects\":"<<busy_rejects<<",\"cpu_pc\":"<<c.r.pc.d<<",\"sa1_pc\":"<<s.r.pc.d<<",\"gap_histogram\":{";
 bool comma=false;for(auto p:gaps){if(comma)std::cout<<",";comma=true;std::cout<<"\""<<p.first<<"\":"<<p.second;}std::cout<<"}}\n";
 std::ofstream iram(out+".iram",std::ios::binary);iram.write((char*)s.iram.data(),s.iram.size());
 auto state_data=core.serialize();std::ofstream state(out+".state",std::ios::binary);state.write((char*)state_data.data(),state_data.size());
 core.unload();return observing&&(abi_bad||dma_bad||sa1_entry_bad||scope_bad||hdma_bad||!unknown_cpu.empty()||!unknown_sa1.empty()||!bad_contexts.empty())?11:0;
}
