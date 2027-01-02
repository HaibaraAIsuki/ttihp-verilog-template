/* SPDX-License-Identifier: Apache-2.0 */
/* After a successful FIRE. Keep the controller out of scratch and MMIO. */
    .section .text
    .option norvc
    .global spin
spin:
    .rept 8
    slli zero, zero, 31
    .endr
    jal zero, spin
