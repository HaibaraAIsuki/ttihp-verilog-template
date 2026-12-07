// SPDX-License-Identifier: Apache-2.0
// Drain the complete scan even on a data mismatch so TCK can return to idle.
#include "ppe.hpp"
using namespace ppe;
#include "case.hpp"
extern "C" unsigned demo(unsigned) {
    const Engine engine(0);
    if (!route(true)) return 1;
    const Step &q=steps[0];
    if (engine.load(q.image,0)!=Error::ok || engine.start(q.image,0)!=Error::ok) return 2;
    unsigned seen=0;
    bool mismatch=false;
    for(unsigned i=0;i<2000;++i) {
        unsigned s=engine.status();
        if(s&4) return 3;
        if(s&(1u<<16)) {
            if(seen>=q.pop || u8(s>>24)!=q.rx[seen]) mismatch=true;
            ++seen;
            io(128)=0x90000;
        } else if(s&2) {
            engine.park();
            return (mismatch || seen!=q.pop) ? 4:0;
        }
    }
    return 5;
}
