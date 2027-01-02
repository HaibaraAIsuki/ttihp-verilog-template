// SPDX-License-Identifier: Apache-2.0
#include "ppe.hpp"
using namespace ppe;

constexpr u16 words[] = {0x2111, 0x13ff, 0};
constexpr Image pulse = {words, 3, 0x9fab};
constexpr Image alias = {words, 65539, 0x9fab}; // Low 16 bits equal three.
constexpr Image silent = {words + 2, 1, 0x1d0f};
constexpr Image empty = {words, 0, 0};
constexpr Image missing = {nullptr, 3, 0x9fab};
constexpr Image excess = {words, 257, 0};

extern "C" unsigned demo(unsigned) {
    Engine e(0);
    u8 result = 0;
    if (e.load(pulse) != Error::ok) return 1;
    if (e.load(alias) != Error::invalid || e.start(alias, 0) != Error::invalid) return 2;
    if (e.start(empty, 0) != Error::invalid || e.start(missing, 0) != Error::invalid ||
        e.start(excess, 0) != Error::invalid) return 3;
    if (e.start(pulse, 0) != Error::ok || e.wait(result) != Error::ok) return 4;
    if ((e.status() & 0x800007) != 0x800002) return 5;

    // With stale SEALED and DONE, the lease must still exclude all three helpers.
    for (unsigned i = 0; i < 16; ++i) io(192 + 4*i) = i;
    io(28) = 2;
    if (io(28) != 3) return 6;
    result = 0x55;
    if (e.load(silent) != Error::denied || e.start(silent, 0) != Error::denied ||
        e.wait(result, 1) != Error::denied || result != 0x55 || rejected()) return 7;
    io(128) = 0; // Deliberately rejected raw NOP.
    if (!rejected()) return 8;
    io(28) = 0;
    if (io(28) != 0 || !rejected()) return 9;
    if (e.start(pulse, 0) != Error::denied || e.load(silent) != Error::denied ||
        e.wait(result, 1) != Error::denied || result != 0x55 || !rejected()) return 10;
    acknowledge();
    if (rejected() || e.start(pulse, 0) != Error::ok || e.wait(result) != Error::ok) return 11;
    // A valid but different length reaches hardware. Check the fault on return.
    if (e.start(silent, 0) != Error::fault || !(e.status() & 4)) return 12;
    if (e.load(silent) != Error::ok || e.start(silent, 0) != Error::ok ||
        e.wait(result) != Error::ok) return 13;
    return rejected() ? 14 : 0;
}
