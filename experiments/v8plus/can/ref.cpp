// SPDX-License-Identifier: Apache-2.0
// Compile against Pierre Molinaro's independent frame generator.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#if FD
#include "codes-de-calcul-canfd.h"
#else
#include "codes-de-calcul-can.h"
#endif
int main(int argc,char**argv) {
    uint8_t data[64]={};
    for(int i=3;i<argc;i++)data[i-3]=atoi(argv[i]);
#if FD
    CANFDFrameGenerator f(atoi(argv[1]),FrameFormat::standard,BitRateSwitch::yes,ESI::dominant,FrameProtocol::ISO,atoi(argv[2]),data,AckSlot::dominant);
#else
    CANFrameGenerator f(atoi(argv[1]),FrameFormat::standard,atoi(argv[2]),data,FrameType::data,AckSlot::dominant);
#endif
    for(unsigned i=0;i<f.frameLength();i++){
        unsigned t=400;
#if FD
        unsigned ticks[]={400,325,175,100};
        t=ticks[unsigned(f.bitDurationAtIndex(i))];
#endif
        printf("%u %u %s\n",f.bitAtIndex(i),t,f.nameAtIndex(i).c_str());
    }
}
