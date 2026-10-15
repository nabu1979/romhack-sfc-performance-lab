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
#include <map>
#include <algorithm>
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
static uint64_t nmis=0,busychecks=0,busyrejects=0,busyflag1=0,syncflag128=0,otherrejects=0,oamcalls=0,updates=0,sa1instructions=0,oamstart=0,oamtotal=0,oammax=0;
static std::vector<uint64_t> oamtimes;
static bool oamactive=false;
static uint64_t hdma_during_oam=0,dma_restore_failures=0,context_restore_failures=0;
static std::vector<unsigned> dmaentry;
struct Case {std::vector<uint8_t> input,output;std::vector<unsigned> entry,exit;uint64_t cycles=0,index=0;};
static Case current,firstcase,maxcase;
static std::vector<unsigned> registers(SuperFamicom::CPU& c){return {c.r.a.w,c.r.x.w,c.r.y.w,c.r.s.w,c.r.d.w,(uint8_t)c.r.p,c.r.b,(unsigned)c.r.e};}
static void savecase(const Case& c,const std::string& stem){
 std::ofstream in(stem+".input",std::ios::binary);in.write((char*)c.input.data(),c.input.size());
 std::ofstream out(stem+".output",std::ios::binary);out.write((char*)c.output.data(),c.output.size());
 std::ofstream j(stem+".json");j<<"{\"index\":"<<c.index<<",\"cycles\":"<<c.cycles<<",\"entry\":[";for(size_t i=0;i<c.entry.size();i++){if(i)j<<",";j<<c.entry[i];}j<<"],\"exit\":[";for(size_t i=0;i<c.exit.size();i++){if(i)j<<",";j<<c.exit[i];}j<<"]}\n";
}
static std::ofstream update_states;
static bool collision_active=false;static std::ofstream collision_regs;
static uint64_t speed_entry_bad=0,speed_exit_bad=0,collision_abi_bad=0;static unsigned collision_s=0,collision_d=0,collision_b=0;
static std::map<unsigned,uint64_t> pc_counts;
struct Cost {uint64_t calls=0,total=0,max=0;};
static std::map<unsigned,Cost> type_cost,pass_cost;static std::map<unsigned,uint32_t> pass_start; static bool type_active=false; static unsigned active_type=0;static uint32_t type_clock=0;

static uint32_t last_nmi_clock=0,accepted_nmi_clock=0,enemy_clock=0,collision_clock=0;
static uint64_t update_enemy=0,update_collision=0,update_oam_wait=0,update_oam_dma=0;
static unsigned profile_frame=0, instruction_pc=0; static uint32_t instruction_clock=0;
static uint64_t measured_start=0, measured_end=0;
static std::map<unsigned,uint64_t> pc_mc;
static std::ofstream update_costs;
static uint64_t update_start=0,update_started_frame=0,update_nmi=0;
static bool update_active=false;
static unsigned phase=0;
static uint64_t phase_mc[9]={};
static uint64_t update_phase_mc[9]={};
static uint64_t phase_elapsed[9]={};
static uint32_t phase_start=0;
static std::map<unsigned,uint64_t> gap_hist;
static unsigned last_update_frame=0;
static bool seen_update=false;
static void profileCPU(SuperFamicom::CPU& c,bool before){
 if(!before){
  uint32_t elapsed=c.researchMasterCycles()-instruction_clock;
  pc_mc[instruction_pc]+=elapsed;phase_mc[phase]+=elapsed;
  if(update_active){
   update_phase_mc[phase]+=elapsed;
   if(instruction_pc==0x1082ab||instruction_pc==0x1082ae)update_oam_wait+=elapsed;
   if(instruction_pc==0x10826c||instruction_pc==0x1082a3||instruction_pc==0x108377)update_oam_dma+=elapsed;
  }
  return;
 }
 instruction_pc=c.r.pc.d;instruction_clock=c.researchMasterCycles();
 if(instruction_pc==0x8223)last_nmi_clock=instruction_clock;
 if(instruction_pc==0xbc83)enemy_clock=instruction_clock;
 if(instruction_pc==0xbc87)update_enemy+=(uint32_t)(instruction_clock-enemy_clock);
 if(instruction_pc==0xbc89)collision_clock=instruction_clock;
 if(instruction_pc==0xbc8d && collision_active)update_collision+=(uint32_t)(instruction_clock-collision_clock);
 if(instruction_pc==0x829e){
  accepted_nmi_clock=last_nmi_clock;
  update_enemy=update_collision=update_oam_wait=update_oam_dma=0;
  if(seen_update)gap_hist[profile_frame-last_update_frame]++;
  seen_update=true;last_update_frame=profile_frame;
  update_active=true;update_start=instruction_clock;update_started_frame=profile_frame;update_nmi=nmis;
  for(auto &v:update_phase_mc)v=0;
 }
 unsigned next=phase;
 switch(instruction_pc){
 case 0x829e:next=1;break; // main game dispatch
 case 0x82a2:next=2;break; // OAM interface incl DMA + wait
 case 0x82a6:next=3;break;
 case 0x82aa:next=4;break;
 case 0x82ae:next=5;break;
 case 0x82b2:next=6;break;
 case 0x82b6:next=7;break;
 case 0x82ba:next=0;break;
 }
 if(next!=phase){phase_elapsed[phase]+=(uint32_t)(instruction_clock-phase_start);phase_start=instruction_clock;phase=next;}
 if(instruction_pc==0x82ba && update_active){
  update_costs<<updates<<","<<update_started_frame<<","<<profile_frame<<","<<(uint32_t)(instruction_clock-update_start)<<","<<(nmis-update_nmi);
  for(auto v:update_phase_mc)update_costs<<","<<v;
  update_costs<<","<<(uint32_t)(update_start-accepted_nmi_clock)<<","<<update_enemy<<","<<update_collision<<","<<update_oam_wait<<","<<update_oam_dma<<"\n";update_active=false;
 }
}

static void observeCPU(SuperFamicom::CPU& c,bool before){
 profileCPU(c,before);if(!before)return;auto pc=c.r.pc.d;pc_counts[pc]++;
 if(pc==0xbc89){collision_active=true;for(auto v:registers(c))collision_regs<<v<<",";speed_entry_bad+=c.researchFastROM()!=0;collision_s=c.r.s.w;collision_d=c.r.d.w;collision_b=c.r.b;}
 if(pc==0xbc8d && collision_active){collision_active=false;for(auto v:registers(c))collision_regs<<v<<",";collision_regs<<"\n";speed_exit_bad+=c.researchFastROM()!=0;collision_abi_bad+=(collision_s!=c.r.s.w || collision_d!=c.r.d.w || collision_b!=c.r.b);}
 if(pc==0xbc83 || pc==0xbc87 || pc==0xbc89 || pc==0xbc8d || pc==0xbc91 || pc==0x2b3d5 || pc==0x2b3d9 || pc==0x2b417 || pc==0x2b41b || pc==0x2b42f || pc==0x2b433) for(auto pair: {std::pair<unsigned,unsigned>{0xbc83,0xbc87},{0xbc89,0xbc8d},{0xbc8d,0xbc91},{0x2b3d5,0x2b3d9},{0x2b417,0x2b41b},{0x2b42f,0x2b433}}){if(pc==pair.first)pass_start[pair.first]=c.researchMasterCycles();if(pc==pair.second && pass_start.count(pair.first)){auto elapsed=(uint32_t)(c.researchMasterCycles()-pass_start[pair.first]);auto& v=pass_cost[pair.first];v.calls++;v.total+=elapsed;v.max=std::max(v.max,(uint64_t)elapsed);pass_start.erase(pair.first);}}
 if(pc==0xf421){type_active=true;active_type=c.r.a.w;type_clock=c.researchMasterCycles();}
 if(pc==0xf425 && type_active){auto elapsed=(uint32_t)(c.researchMasterCycles()-type_clock);auto& v=type_cost[active_type];v.calls++;v.total+=elapsed;v.max=std::max(v.max,(uint64_t)elapsed);type_active=false;}
 if(oamactive && c.hdmaEnable())hdma_during_oam++;
 if(pc==0x008223)nmis++;
 if(pc==0x008241){busychecks++;unsigned flag=c.wram[0x3c]|c.wram[0x3d]<<8;if(flag){busyrejects++;if(flag==1)busyflag1++;else if(flag==128)syncflag128++;else otherrejects++;}}
 if(pc==0x00829e){updates++;if(update_states.is_open())update_states.write((char*)c.wram,sizeof(c.wram));}
 if(pc==0x0082a2){oamcalls++;oamstart=c.researchMasterCycles();oamactive=true;current={};current.index=oamcalls;current.entry=registers(c);dmaentry.clear();for(unsigned i=0;i<7;i++)dmaentry.push_back(c.researchDMA(i));current.input.assign(c.wram,c.wram+0x1400);current.input.insert(current.input.end(),c.wram+0x3c00,c.wram+0x3e20);}
 if(pc==0x0082a6 && oamactive){uint64_t elapsed=(uint32_t)(c.researchMasterCycles()-(uint32_t)oamstart);oamtotal+=elapsed;oamtimes.push_back(elapsed);oamactive=false;current.cycles=elapsed;current.exit=registers(c);for(unsigned i=0;i<7;i++)if(dmaentry[i]!=c.researchDMA(i))dma_restore_failures++;for(unsigned i:{3,4,6,7})if(current.entry[i]!=current.exit[i])context_restore_failures++;current.output.assign(c.wram,c.wram+32);current.output.insert(current.output.end(),c.wram+0xfc,c.wram+0xfe);current.output.insert(current.output.end(),c.wram+0x3c00,c.wram+0x3e20);if(firstcase.input.empty())firstcase=current;if(elapsed>=oammax){oammax=elapsed;maxcase=current;}}
}
static void observeSA1(SuperFamicom::SA1& s,bool before){if(before && s.r.pc.d>=0x400 && s.r.pc.d<0x6a6)sa1instructions++;}
int main(int argc,char** argv){
 if(argc<7){std::cerr<<"rom manifest ipl frames output-prefix input-file [load-state]\n";return 2;}
 Host host(argv[1],argv[2],argv[3]);if(host.ipl.size()!=64)return 3;
 unsigned frames=std::stoul(argv[4]);std::string out=argv[5];std::vector<unsigned> masks(frames,0);
 std::ifstream inputs(argv[6]);unsigned f,v;while(inputs>>f>>v)if(f<frames)masks[f]=v;
 Emulator::platform=&host;SuperFamicom::Interface core;
 for(auto key:{"Hacks/Coprocessor/DelayedSync","Hacks/CPU/FastMath","Hacks/PPU/Fast","Hacks/DSP/Fast","Hacks/Hotfixes","Video/BlurEmulation"})if(!core.configure(key,"false"))return 4;
 core.configure("Hacks/CPU/Overclock","100");core.configure("Hacks/SA1/Overclock","100");core.configure("Hacks/Entropy","None");
 if(!core.load())return 5;core.connect(SuperFamicom::ID::Port::Controller1,SuperFamicom::ID::Device::Gamepad);core.power();SuperFamicom::random.seed(0,0);
 if(argc>7){std::ifstream f(argv[7],std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(f)),{});serializer s(b.data(),b.size());if(!core.unserialize(s))return 6;}
 if(getenv("SFC_UPDATE_STATES"))update_states.open(out+".update-states",std::ios::binary);
 collision_regs.open(out+".collision-registers.csv");
 bool observing=getenv("SFC_OBSERVER_OFF")==nullptr;
 SuperFamicom::cpu.researchInstruction=observing?observeCPU:nullptr;SuperFamicom::sa1.researchEnabled=observing;SuperFamicom::sa1.researchInstruction=observing?observeSA1:nullptr;
 const char* pokeenv=getenv("SFC_POKES");std::vector<std::pair<unsigned,unsigned>> pokes;if(pokeenv){std::istringstream x(pokeenv);std::string pair;while(std::getline(x,pair,',')){auto n=pair.find('=');pokes.push_back({std::stoul(pair.substr(0,n),nullptr,16),std::stoul(pair.substr(n+1),nullptr,16)});}}
 update_costs.open(out+".update-costs.csv");update_costs<<"update,start_frame,end_frame,elapsed_mc,nested_nmis,outside_mc,dispatch_mc,oam_mc,9d7e_mc,9768_mc,9f19_mc,9265_mc,86e1_mc,unused_mc,prologue_mc,enemy_mc,collision_mc,oam_wait_mc,oam_dma_instruction_mc\n";measured_start=SuperFamicom::cpu.researchMasterCycles();phase_start=measured_start;
 for(unsigned f=0;f<frames;f++){profile_frame=f;host.frame=f;host.mask=masks[f];core.run();for(auto p:pokes)if(p.first<0x20000)SuperFamicom::cpu.wram[p.first]=p.second;if((f+1)%100==0)std::cerr<<"frame "<<f+1<<" cpu_pc "<<std::hex<<SuperFamicom::cpu.r.pc.d<<std::dec<<" calls "<<oamcalls<<"\n";}
 measured_end=SuperFamicom::cpu.researchMasterCycles();phase_elapsed[phase]+=(uint32_t)(measured_end-phase_start);
 std::ofstream pcm(out+".pc-mc.csv");pcm<<"pc_hex,instructions,master_cycles\n";for(auto v:pc_mc)pcm<<std::hex<<v.first<<std::dec<<","<<pc_counts[v.first]<<","<<v.second<<"\n";
 std::ofstream phases(out+".phases.json");phases<<"{\"elapsed_mc\":"<<(uint32_t)(measured_end-measured_start)<<",\"phase_instruction_mc\":[";for(unsigned i=0;i<9;i++){if(i)phases<<",";phases<<phase_mc[i];}phases<<"],\"phase_elapsed_mc\":[";for(unsigned i=0;i<9;i++){if(i)phases<<",";phases<<phase_elapsed[i];}phases<<"],\"update_gap_frames\":{";bool comma=false;for(auto v:gap_hist){if(comma)phases<<",";comma=true;phases<<"\""<<v.first<<"\":"<<v.second;}phases<<"}}\n";
 std::cerr<<"private diagnostic: SCPU A/P "<<std::hex<<SuperFamicom::cpu.r.a.w<<" "<<(unsigned)(uint8_t)SuperFamicom::cpu.r.p<<" SPC PC "<<(unsigned)SuperFamicom::smp.r.pc.w<<" ports ";for(unsigned i=0;i<4;i++)std::cerr<<(unsigned)SuperFamicom::smp.portRead(i)<<" ";std::cerr<<std::dec<<"\n";
 host.screenshot(out+".ppm");
 std::ofstream guard(out+".guards.json");guard<<"{\"speed_entry_bad\":"<<speed_entry_bad<<",\"speed_exit_bad\":"<<speed_exit_bad<<",\"collision_abi_bad\":"<<collision_abi_bad<<"}\n";
 std::ofstream gc(out+".pass-costs.csv");gc<<"call_pc,calls,total_mc,max_mc\n";for(auto v:pass_cost)gc<<std::hex<<v.first<<std::dec<<","<<v.second.calls<<","<<v.second.total<<","<<v.second.max<<"\n";
 std::ofstream tc(out+".type-costs.csv");tc<<"type,calls,total_mc,max_mc\n";for(auto v:type_cost)tc<<v.first<<","<<v.second.calls<<","<<v.second.total<<","<<v.second.max<<"\n";
 std::ofstream prof(out+".pc-counts.csv");prof<<"pc_hex,instructions\n"; for(auto v:pc_counts)prof<<std::hex<<v.first<<std::dec<<","<<v.second<<"\n";
 if(!firstcase.input.empty()){savecase(firstcase,out+".first-case");savecase(maxcase,out+".max-case");}
 std::ofstream ram(out+".wram",std::ios::binary);ram.write((char*)SuperFamicom::cpu.wram,sizeof(SuperFamicom::cpu.wram));
 if(SuperFamicom::sa1.iram.size()){std::ofstream iram(out+".iram",std::ios::binary);iram.write((char*)SuperFamicom::sa1.iram.data(),SuperFamicom::sa1.iram.size());}
 std::cout<<"{\"frames\":"<<frames<<",\"hdma_active_instructions_during_oam\":"<<hdma_during_oam<<",\"dma0_restore_byte_failures\":"<<dma_restore_failures<<",\"S_D_DBR_E_restore_field_failures\":"<<context_restore_failures<<",\"nmis\":"<<nmis<<",\"busy_checks\":"<<busychecks<<",\"busy_rejects\":"<<busyrejects<<",\"busy_flag1_rejections\":"<<busyflag1<<",\"intentional_sync_rejections\":"<<syncflag128<<",\"other_flag_rejections\":"<<otherrejects<<",\"updates\":"<<updates<<",\"oam_calls\":"<<oamcalls<<",\"oam_completed\":"<<oamtimes.size()<<",\"oam_total_mc\":"<<oamtotal<<",\"oam_max_mc\":"<<oammax<<",\"sa1_oam_instructions\":"<<sa1instructions<<",\"audio_samples\":"<<host.samples<<",\"audio_rms\":"<<std::sqrt(host.energy/std::max<uint64_t>(1,host.samples))<<",\"cpu_pc\":"<<SuperFamicom::cpu.r.pc.d<<",\"sa1_pc\":"<<SuperFamicom::sa1.r.pc.d<<",\"oam_times\":[";
 for(size_t i=0;i<oamtimes.size();i++){if(i)std::cout<<",";std::cout<<oamtimes[i];}std::cout<<"]}\n";
 SuperFamicom::cpu.researchInstruction=nullptr;SuperFamicom::sa1.researchInstruction=nullptr;
 // Save after frame metrics, images, RAM and cases. Synchronizing serialization
 // may advance the core slightly; never count that work as the measured window.
 auto s=core.serialize();std::ofstream state(out+".state",std::ios::binary);state.write((char*)s.data(),s.size());
 core.unload();return 0;
}

