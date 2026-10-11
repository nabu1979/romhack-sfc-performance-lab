// SPDX-License-Identifier: MIT
// Self-authored, isolated instruction fixture. No commercial ROM content.
import ghidra.app.script.GhidraScript;
import ghidra.app.emulator.EmulatorHelper;
import ghidra.program.model.address.*;
import ghidra.program.model.lang.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import java.math.BigInteger;
import java.nio.file.*;
import java.util.*;
import com.google.gson.GsonBuilder;

public class ContextProbe extends GhidraScript {
  List<Map<String,Object>> rows = new ArrayList<>();
  void test(String name,long site,byte[] bytes,int xf,int regValue,boolean useX,int expected) throws Exception {
    Address a=toAddr(site);
    clearListing(a,a.add(15));
    currentProgram.getMemory().setBytes(a,bytes);
    RegisterValue context = new RegisterValue(currentProgram.getRegister("contextreg"),BigInteger.ZERO);
    context=context.combineValues(new RegisterValue(currentProgram.getRegister("ctx_MF"),BigInteger.ONE));
    context=context.combineValues(new RegisterValue(currentProgram.getRegister("ctx_XF"),BigInteger.valueOf(xf)));
    context=context.combineValues(new RegisterValue(currentProgram.getRegister("ctx_EF"),BigInteger.ZERO));
    currentProgram.getProgramContext().setRegisterValue(a,a.add(15),context);
    disassemble(a);
    Instruction i=currentProgram.getListing().getInstructionAt(a);
    Map<String,Object> row=new LinkedHashMap<>();
    row.put("name",name);row.put("address",a.toString());row.put("xf",xf);
    row.put("context_register",context.getUnsignedValueIgnoreMask().toString(16));
    row.put("instruction",i==null?"none":i.toString());row.put("length",i==null?0:i.getLength());
    List<String> pcodes=new ArrayList<>();if(i!=null)for(PcodeOp op:i.getPcode())pcodes.add(op.toString());
    row.put("pcode",pcodes);
    EmulatorHelper emu=new EmulatorHelper(currentProgram);
    try {
      emu.setContextRegister(context);
      emu.writeRegister("PC_FULL",site);emu.writeRegister("DBR",0);emu.writeRegister("DP",0);
      emu.writeRegister("X",useX?regValue:0);emu.writeRegister("Y",useX?0:regValue);
      emu.writeRegister("CF",0);emu.writeRegister("ZF",0);emu.writeRegister("NF",0);
      emu.writeMemory(toAddr(0x3050),new byte[]{0,0x10});
      boolean ok=emu.step(monitor);
      int observed=emu.readRegister("CF").intValue() | (emu.readRegister("ZF").intValue()<<1) | (emu.readRegister("NF").intValue()<<7);
      row.put("step_ok",ok);row.put("error",emu.getLastError());row.put("observed_czn",observed);row.put("expected_czn",expected);row.put("matches",ok&&observed==expected);
      row.put("next_pc",emu.getExecutionAddress().toString());
    } finally {emu.dispose();}
    rows.add(row);println("PROBE "+name+" "+row.get("observed_czn")+" expected "+expected);
  }
  public void run() throws Exception {
    if(currentProgram.getMemory().getBlock(toAddr(0))==null)currentProgram.getMemory().createInitializedBlock("fixture_lowram",toAddr(0),0x8000,(byte)0,monitor,false);
    test("cpy16_immediate",0xa000,new byte[]{(byte)0xc0,0,0,(byte)0xdb},0,0x1000,false,1);
    test("cpy8_absolute",0xa010,new byte[]{(byte)0xcc,0x50,0x30,(byte)0xdb},1,0,false,3);
    test("cpx16_immediate_control",0xa020,new byte[]{(byte)0xe0,0,0,(byte)0xdb},0,0x1000,true,1);
    test("cpx8_absolute_control",0xa030,new byte[]{(byte)0xec,0x50,0x30,(byte)0xdb},1,0,true,3);
    Map<String,Object> result=new LinkedHashMap<>();result.put("language",currentProgram.getLanguageID().toString());result.put("scope","isolated instruction P-code, not whole SNES machine");result.put("cases",rows);
    Files.writeString(Path.of(getScriptArgs()[0]),new GsonBuilder().setPrettyPrinting().create().toJson(result)+"\n");
  }
}
