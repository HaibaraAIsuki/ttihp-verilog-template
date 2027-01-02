// SPDX-License-Identifier: Apache-2.0
.section .text
.globl _start
_start:
    lui t0,1
    li t1,0x71
    lui t3,4
#if CASE == 4
    sh t1,1(t0)
#elif CASE == 5
    sw t1,1(t0)
#elif CASE == 8
    lh t2,1(t0)
#elif CASE == 9
    lw t2,1(t0)
#elif CASE == 10
    sw t1,4(t0)
    lw t2,4(t0)
    bne t1,t2,2f
#elif CASE == 11
    sb t1,1(t0)
    lbu t2,1(t0)
    bne t1,t2,2f
#else
#error "unknown case"
#endif
    sw t1,4(t3)
1:  j 1b
2:  sw t1,8(t3)
    j 1b
