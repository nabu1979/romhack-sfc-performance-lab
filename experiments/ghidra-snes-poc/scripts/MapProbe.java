// SPDX-License-Identifier: MIT
import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.Symbol;
import java.nio.file.*;
import java.util.*;
import com.google.gson.GsonBuilder;
public class MapProbe extends GhidraScript {
 public void run() throws Exception {
  Map<String,Object> r=new LinkedHashMap<>();
  r.put("format",currentProgram.getExecutableFormat());r.put("language",currentProgram.getLanguageID().toString());
  List<Map<String,Object>> blocks=new ArrayList<>();
  for(MemoryBlock b:currentProgram.getMemory().getBlocks()){
   Map<String,Object> row=new LinkedHashMap<>();row.put("name",b.getName());row.put("start",b.getStart().toString());row.put("end",b.getEnd().toString());row.put("size",b.getSize());row.put("initialized",b.isInitialized());row.put("mapped",b.isMapped());blocks.add(row);
  }
  r.put("blocks",blocks);List<Map<String,Object>> sites=new ArrayList<>();
  for(long a:new long[]{0x8000,0x808000,0xc00000,0x3000,0x400000,0x7e0000,0x2200,0x2203,0x2300}){
   Map<String,Object> row=new LinkedHashMap<>();row.put("address",toAddr(a).toString());MemoryBlock b=currentProgram.getMemory().getBlock(toAddr(a));row.put("block",b==null?null:b.getName());
   List<String> labels=new ArrayList<>();for(Symbol s:currentProgram.getSymbolTable().getSymbols(toAddr(a)))labels.add(s.getName());row.put("labels",labels);
   if(b!=null)try{row.put("byte",currentProgram.getMemory().getByte(toAddr(a))&255);}catch(Exception e){row.put("read_error",e.getClass().getSimpleName());}sites.add(row);
  }
  r.put("sites",sites);Files.writeString(Path.of(getScriptArgs()[0]),new GsonBuilder().setPrettyPrinting().create().toJson(r)+"\n");println("MAPPROBE blocks="+blocks.size()+" format="+r.get("format"));
 }
}
