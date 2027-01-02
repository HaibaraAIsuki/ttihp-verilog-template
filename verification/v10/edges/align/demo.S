# SPDX-License-Identifier: Apache-2.0
.section .text
.globl _start
_start:
    lui t0, 0x4
    li t1,1
#if MODE == 0
    sw t1,20(t0)  # 0x4014, legal wide enable
    lw t2,20(t0)
    lui t3,1
    sw t2,0(t3)
    sw t1,4(t0)
#elif MODE == 1
    lui t3,1
    lw t2,64(t0)  # documented 0x4040
    sw t2,4(t3)
    li t4,0x1840  # outside the mapped scratch window
    lw t2,0(t4)
    sw t2,8(t3)
    sw t1,4(t0)
#elif MODE == 2
    sw t1,21(t0)  # unsupported misaligned SW to 0x4015
#elif MODE == 3
    sw t1,5(t0)   # unsupported misaligned SW to 0x4005
#endif
1:  j 1b
