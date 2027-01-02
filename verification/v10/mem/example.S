# SPDX-License-Identifier: Apache-2.0
# riscv64-unknown-elf-as -march=rv32i -mabi=ilp32 -o example.o example.S
# riscv64-unknown-elf-objdump -d example.o
    lui x1,0x1
    addi x2,x0,0x456
    sw x2,0(x1)
    addi x2,x0,0x12
    sb x2,1(x1)
    lw x3,0(x1)
    sw x3,4(x1)
    jal x0,0
