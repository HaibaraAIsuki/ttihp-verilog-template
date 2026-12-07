// SPDX-License-Identifier: Apache-2.0
// No device data is compiled into this client.
#include "ppe.hpp"
using namespace ppe;
#include "images.hpp"

static bool transfer(const Image &image, u8 od, u8 input, u8 &value) {
    const Engine e(0);
    if (e.load(image,od)!=Error::ok || e.start(image,input)!=Error::ok) return false;
    const bool ok=e.wait(value,12000)==Error::ok;
    e.park();
    return ok;
}
extern "C" unsigned demo(unsigned) {
    if(!route(true))return 1;
    u8 index=0, reg=0, answer=0, ignored=0;
    if(!transfer(bus,3,0xa5,index) || index>30)return 2;
    if(!transfer(ram,0,0xc1|(index<<1),reg))return 3;
    if(!transfer(bus,3,reg,answer))return 4;
    if(!transfer(uart,0,index,ignored) || !transfer(uart,0,reg,ignored) ||
       !transfer(uart,0,answer,ignored))return 5;
    return rejected()?6:0;
}
