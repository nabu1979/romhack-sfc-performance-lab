// SPDX-License-Identifier: GPL-3.0-only
// Run-local synthetic VFS object only. No path or user-save input is accepted.
struct SyntheticSave : vfs::file {
 std::vector<uint8_t> bytes; uintmax pos=0;uint64_t reads=0,writes=0,overflow=0;
 SyntheticSave(unsigned complement):bytes(8192){for(unsigned i=0;i<bytes.size();++i)bytes[i]=((i*73)^(i>>3)^(i>>8)^0x5a)^(complement?255:0);}
 auto size() const -> uintmax override{return bytes.size();}
 auto offset() const -> uintmax override{return pos;}
 auto seek(intmax p,index origin=index::absolute)->void override{pos=origin==index::absolute?p:pos+p;}
 auto read()->uint8_t override{++reads;if(pos>=bytes.size()){++overflow;return 0;}return bytes[pos++];}
 auto write(uint8_t v)->void override{++writes;if(pos>=bytes.size()){++overflow;return;}bytes[pos++]=v;}
};
