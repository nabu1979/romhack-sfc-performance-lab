#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Source-contract tests for the four animation-helper observer variants."""
from pathlib import Path
import re
import unittest
ROOT=Path(__file__).resolve().parents[1]
HARNESSES=('coldboot-resident-harness.cpp','assisted-traversal-harness.cpp','transition-diagnostic-harness.cpp','bubble-observation-harness.cpp')
ALLOWED='(pc>=0x208000&&pc<0x300000&&(pc&0x8000))||(pc>=0x118400&&pc<0x11841e)||(pc>=0x118b00&&pc<0x118b14)||(pc>=0x319000&&pc<0x319300)||(pc>=0x319400&&pc<0x31941a)'
ENTRY='if((pc==0x119400||pc==0x319400)&&(((uint8_t)c.r.p&0x30)||c.r.b!=1||c.r.d.w!=0x6000))mixed_context_bad++;'
def compact(text):return re.sub(r'\s+','',text).lower()
def function_body(text,signature):
    start=text.index(signature);brace=text.index('{',start);depth=1;end=brace+1
    while depth:
        if text[end]=='{':depth+=1
        elif text[end]=='}':depth-=1
        end+=1
    return text[brace+1:end-1]
def verify_guards(text):
    text=compact(text)
    audit=function_body(text,'staticvoidauditsa1(')
    mixed=function_body(text,'staticvoidcheckmixed(')
    cpu=function_body(text,'staticvoidobservecpu(')
    expected='if(!('+ALLOWED+')){sa1_escape[pc]++;'
    assert expected in audit,'SA1 escape allowlist is not the exact reviewed set'
    assert ENTRY in mixed,'Helper entry must guard both CPUs, MX16, DBR01 and DP6000'
    assert audit.index('checkmixed(c);')<audit.index('if(fast_guarded)return;'),'Entry guard must run before fast-observer exit'
    assert 'checkmixed(c);' in cpu,'SCPU observer must run the same entry guard'
    # A helper-specific early return would suppress address auditing. The only
    # returns before access recording must be the original mode/worker/escape
    # and explicitly labelled fast-observation exits.
    prefix=audit[:audit.index('unsignedn=lengths[op];')]
    expected_prefix='if(!resident_active)return;checkmixed(c);unsignedpc=c.r.pc.d,p=(uint8_t)c.r.p,op=peek(c,pc),region=4;if(pc>=0x400&&pc<0x46e)return;if(!('+ALLOWED+')){sa1_escape[pc]++;escape_edges[{lastsa1pc,pc}]++;if(pc>=0x100000)return;}if(fast_guarded)return;'
    assert prefix==expected_prefix,'Unexpected bypass before normal helper memory audit'
    return ALLOWED
class AnimationHelperGuardTests(unittest.TestCase):
    def test_all_four_harnesses_have_exact_allowlist_and_context_guards(self):
        for name in HARNESSES:
            with self.subTest(harness=name):verify_guards((ROOT/'source'/name).read_text())
    def test_helper_range_endpoints_and_old_range_gap(self):
        expression=ALLOWED.replace('&&',' and ').replace('||',' or ')
        # Evaluate only this fixed test constant, never external source text.
        permitted=lambda pc:bool(eval(expression,{'__builtins__':{}},{'pc':pc}))
        for pc in range(0x319400,0x31941a):self.assertTrue(permitted(pc))
        for pc in (0x319300,0x3193ff,0x31941a,0x31941b,0x3194ff):self.assertFalse(permitted(pc))
        self.assertTrue(permitted(0x3192ff))
    def test_broadened_range_or_disabled_context_is_rejected(self):
        for name in HARNESSES:
            text=(ROOT/'source'/name).read_text()
            for old,new in [('pc<0x31941a','pc<0x31941b'),('pc>=0x319400','pc>=0x319300'),('c.r.p&0x30','c.r.p&0x20'),('c.r.b!=1','c.r.b!=2'),('c.r.d.w!=0x6000','c.r.d.w!=0x0000'),('pc==0x119400||pc==0x319400','pc==0x319400')]:
                with self.subTest(harness=name,mutation=old):
                    self.assertIn(old,text)
                    with self.assertRaises(AssertionError):verify_guards(text.replace(old,new))
    def test_helper_early_return_and_removed_cpu_check_are_rejected(self):
        text=(ROOT/'source'/HARNESSES[0]).read_text()
        bad=text.replace('if(fast_guarded)return;','if(pc>=0x319400&&pc<0x31941a)return;if(fast_guarded)return;')
        with self.assertRaises(AssertionError):verify_guards(bad)
        begin=text.index('static void observeCPU(')
        bad=text[:begin]+text[begin:].replace('checkMixed(c);','',1)
        with self.assertRaises(AssertionError):verify_guards(bad)
if __name__=='__main__':unittest.main()
