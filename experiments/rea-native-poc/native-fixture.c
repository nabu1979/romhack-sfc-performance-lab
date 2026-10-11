/* SPDX-License-Identifier: MIT
 * Self-authored x86-64 ELF baseline for REA/Ghidra tooling evaluation.
 * No libc, external I/O, assets, or proprietary inputs.
 */
typedef unsigned int u32;
volatile u32 input_seed = 0x1234;
volatile u32 salt = 0x11;
volatile u32 observed_result;

__attribute__((noinline)) u32 rotate_xor(u32 v) {
    return ((v << 5) | (v >> 27)) ^ 0xa55a5aa5u;
}
__attribute__((noinline)) u32 choose_path(u32 v) {
    return (v & 1) ? v + 7 : v - 3;
}
__attribute__((noinline)) u32 evaluate(u32 v) {
    return choose_path(rotate_xor(v)) + salt;
}
__attribute__((noreturn)) void _start(void) {
    observed_result = evaluate(input_seed);
    unsigned long exit_code = observed_result == 0xa5581c3du ? 0 : 1;
    __asm__ volatile("syscall" : : "a"(60ul), "D"(exit_code) : "rcx", "r11", "memory");
    __builtin_unreachable();
}
