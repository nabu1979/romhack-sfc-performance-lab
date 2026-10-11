#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Small BPS1 writer/reader. Format cross-checked against Flips libbps.cpp.

SourceCopy keeps relocated original code out of the patch payload.
No third-party patch executable or game-port implementation is used.
"""
import argparse,binascii,hashlib,json,struct
from pathlib import Path
def number(n):
 assert n>=0;out=bytearray()
 while True:
  v=n&127;n>>=7
  if not n:out.append(v|128);return out
  out.append(v);n-=1
def signed(n):return number((abs(n)<<1)|(n<0))
def create(source,target,metadata=b'',copies=()):
 out=bytearray(b'BPS1')+number(len(source))+number(len(target))+number(len(metadata))+metadata
 i=0;source_cursor=0;target_cursor=0;stats=[0,0,0,0]
 def source_match(pos):return pos<len(source) and source[pos]==target[pos]
 def copy_match(pos):
  for s,t,n in copies:
   if t<=pos<t+n and source[s+pos-t]==target[pos]:return s+pos-t,t+n
  return None
 def repeat_len(pos):
  if pos+8>len(target) or target[pos:pos+8]!=bytes([target[pos]])*8:return 0
  end=pos+8
  while end<len(target) and target[end]==target[pos]:end+=1
  return end-pos
 def command(action,n):out.extend(number(((n-1)<<2)|action));stats[action]+=n
 while i<len(target):
  if source_match(i):
   end=i+1
   while end<len(target) and source_match(end):end+=1
   command(0,end-i);i=end;continue
  copied=copy_match(i)
  if copied:
   start,limit=copied;end=i+1
   while end<limit and source[start+end-i]==target[end]:end+=1
   command(2,end-i);out.extend(signed(start-source_cursor));source_cursor=start+end-i;i=end;continue
  n=repeat_len(i)
  if n:
   if not i or target[i-1]!=target[i]:command(1,1);out.append(target[i]);i+=1;n-=1
   if n:command(3,n);out.extend(signed(i-1-target_cursor));target_cursor=i-1+n;i+=n
   continue
  end=i+1
  while end<len(target) and not source_match(end) and not copy_match(end) and not repeat_len(end):end+=1
  command(1,end-i);out.extend(target[i:end]);i=end
 out.extend(struct.pack('<II',binascii.crc32(source),binascii.crc32(target)));out.extend(struct.pack('<I',binascii.crc32(out)))
 return bytes(out),{'source_read_bytes':stats[0],'target_literal_bytes':stats[1],'source_copy_bytes':stats[2],'target_copy_bytes':stats[3]}
def apply(source,patch):
 assert len(patch)>=19 and patch[:4]==b'BPS1';assert binascii.crc32(patch[:-4])==int.from_bytes(patch[-4:],'little')
 assert binascii.crc32(source)==int.from_bytes(patch[-12:-8],'little');p=4;end=len(patch)-12
 def take():
  nonlocal p
  n=0;shift=1
  for _ in range(10):
   assert p<end;v=patch[p];p+=1;n+=(v&127)*shift
   if v&128:return n
   shift<<=7;n+=shift
  raise AssertionError('oversized BPS integer')
 assert take()==len(source);size=take();assert size<=16*1024*1024;meta=take();assert p+meta<=end;p+=meta
 out=bytearray();sc=tc=0
 while p<end:
  op=take();n=(op>>2)+1;action=op&3;assert len(out)+n<=size
  if action==0:assert len(out)+n<=len(source);out.extend(source[len(out):len(out)+n])
  elif action==1:assert p+n<=end;out.extend(patch[p:p+n]);p+=n
  else:
   delta=take();delta=-(delta>>1) if delta&1 else delta>>1
   if action==2:sc+=delta;assert sc>=0 and sc+n<=len(source);out.extend(source[sc:sc+n]);sc+=n
   else:
    tc+=delta;assert 0<=tc<len(out)
    for _ in range(n):out.append(out[tc]);tc+=1
 assert len(out)==size and p==end;assert binascii.crc32(out)==int.from_bytes(patch[-8:-4],'little');return bytes(out)
if __name__=='__main__':
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='action',required=True)
 c=s.add_parser('create');c.add_argument('source');c.add_argument('target');c.add_argument('patch');c.add_argument('--report',required=True)
 a=s.add_parser('apply');a.add_argument('source');a.add_argument('patch');a.add_argument('output')
 args=p.parse_args();source=Path(args.source).read_bytes()
 if args.action=='create':
  target=Path(args.target).read_bytes();patch,info=create(source,target,b'Gradius III JP SA-1 OAM v0.1; GPL-3.0-only authored tools',[(0xef1,0x81000,678)]);assert apply(source,patch)==target
  Path(args.patch).write_bytes(patch);info.update(patch_bytes=len(patch),patch_sha256=hashlib.sha256(patch).hexdigest(),source_sha256=hashlib.sha256(source).hexdigest(),target_sha256=hashlib.sha256(target).hexdigest(),clean_source_roundtrip_equal=True);Path(args.report).write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info))
 else:Path(args.output).write_bytes(apply(source,Path(args.patch).read_bytes()))
