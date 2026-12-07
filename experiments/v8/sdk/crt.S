/* SPDX-License-Identifier: Apache-2.0 */
.section .init,"ax"
.globl _start
_start:
  lui t0,4
  lw a0,0(t0)
  lui sp,1
  slli t1,a0,8
  sub sp,sp,t1
  call demo
  lui t0,4
  bnez a0,fail
  sw zero,4(t0)
1: j 1b
fail:
  sw a0,8(t0)
  j 1b
