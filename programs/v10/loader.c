// SPDX-License-Identifier: Apache-2.0
// Program a four-channel SPI target. Every MMIO access is
// aligned, volatile and ordered. Start only after all four seals are visible.
typedef unsigned U;
#include "tables.h"
#define IO(off) (*(volatile U *)(0x4000u + (off)))

#ifdef UNROLL
__attribute__((always_inline))
#endif
static inline void all(U command) {
    IO(128) = command;
    IO(132) = command;
    IO(136) = command;
    IO(140) = command;
}

int demo(unsigned hart) {
    if (hart) return 1;
    for (U i = 0; i < 16; ++i) IO(192 + 4*i) = routes[i];
    IO(28) = 1;
    if (IO(28) != 1) return 2;
#ifdef SERIAL
    for (U i = 0; i < 4; ++i) {
        volatile U *cmd = &IO(128 + 4*i);
        *cmd = 1 << 16;
        for (U j = 0; j < 256; ++j) *cmd = (2 << 16) | image[j];
        *cmd = (13 << 16) | CRC16;
        *cmd = (10 << 16) | WINDOW;
        *cmd = 3 << 16;
        *cmd = 0xeb601;
    }
#elif defined(CONTROL_PAIR)
    // Benchmark the released engine mix under the same CPU scratch loop.
    // Select B601 only on lanes 0 and 1. The other two use 118 V9 words.
    all(1 << 16);
    for (U j = 0; j < 256; j += 8) {
#define PUT(i) do { U w = image[j+(i)]; IO(128) = w; IO(132) = w; } while (0)
        PUT(0); PUT(1); PUT(2); PUT(3); PUT(4); PUT(5); PUT(6); PUT(7);
#undef PUT
    }
    for (U j = 0; j < 112; j += 8) {
#define PUT(i) do { U w = plain[j+(i)]; IO(136) = w; IO(140) = w; } while (0)
        PUT(0); PUT(1); PUT(2); PUT(3); PUT(4); PUT(5); PUT(6); PUT(7);
#undef PUT
    }
    IO(136) = plain[112]; IO(140) = plain[112];
    IO(136) = plain[113]; IO(140) = plain[113];
    IO(136) = plain[114]; IO(140) = plain[114];
    IO(136) = plain[115]; IO(140) = plain[115];
    IO(136) = plain[116]; IO(140) = plain[116];
    IO(136) = plain[117]; IO(140) = plain[117];
    IO(128) = IO(132) = (13 << 16) | CRC16;
    IO(136) = IO(140) = (13 << 16) | CRC_SOFT;
    IO(128) = IO(132) = (10 << 16) | WINDOW;
    IO(136) = IO(140) = (10 << 16) | 0x7500;
    all(3 << 16);
    IO(128) = IO(132) = 0xeb601;
#else
    all(1 << 16);
    // One CPU read supplies four command ports. Grouping the stores by
    // payload preserves the order of the complete image within each PPE.
#define EIGHT(k) do {                              \
    all(image[j+(k)+0]); all(image[j+(k)+1]);       \
    all(image[j+(k)+2]); all(image[j+(k)+3]);       \
    all(image[j+(k)+4]); all(image[j+(k)+5]);       \
    all(image[j+(k)+6]); all(image[j+(k)+7]);       \
} while (0)
#ifdef UNROLL
    // Spend more program SRAM on the loop body to remove calls and branches.
    for (U j = 0; j < 256; j += 64) {
        EIGHT(0);  EIGHT(8);  EIGHT(16); EIGHT(24);
        EIGHT(32); EIGHT(40); EIGHT(48); EIGHT(56);
    }
#else
    for (U j = 0; j < 256; j += 8) EIGHT(0);
#endif
#undef EIGHT
    all((13 << 16) | CRC16);
    all((10 << 16) | WINDOW);
    all(3 << 16);
    all(0xeb601);
#endif
    for (U i = 0; i < 4; ++i)
        if ((IO(64 + 4*i) & 0x800005) != 0x800000) return 3;
    IO(40) = 15;
    if (IO(40) != 255) return 4;
    IO(44) = 1;
    volatile U *scratch = (volatile U *)0x1000;
    for (U j = 1;; ++j) {
        scratch[j & 511] = j;
        if (scratch[j & 511] != j) return 5;
    }
}
