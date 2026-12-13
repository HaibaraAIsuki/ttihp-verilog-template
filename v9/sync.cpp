// SPDX-License-Identifier: Apache-2.0
// build.py supplies the four identical, independently sealed pulse programs.
extern "C" unsigned demo(unsigned) {
    for(unsigned i=0;i<16;i++)
        io(0xc0+4*i) = i>=8 && i<12 ? 0x100+64*(i-8) : 0;
    io(0x1c)=1;
    if (io(0x1c)!=1) return 1;
    // An empty group and a group missing one program must both be rejected.
    for(unsigned i=0;i<3;i++)
        if (Engine(i).load(pulse)!=Error::ok) return 2;
    for(unsigned m=0;m<=15;m+=15) {
        io(0x28)=m;
        if (!rejected() || (io(0x28)&15)) return 3;
        acknowledge();
    }
    if(Engine(3).load(pulse)!=Error::ok) return 4;
    io(0x28)=15;
    Engine(3).park();
    io(0x2c)=1;
    if(!rejected() || (io(0x28)&15)) return 5;
    acknowledge();
    if(Engine(3).load(pulse)!=Error::ok) return 6;
    for(unsigned m=1;m<=15;m++) {
        io(0x28)=m;
        if(io(0x28)!=(240|m)) return 7;
        io(0x2c)=1;
        if(rejected()) return 8;
        for(unsigned i=0;i<4;i++){
            u8 rx;
            if((m>>i)&1)
                if(Engine(i).wait(rx)!=Error::ok) return 9;
        }
    }
    io(0x1c)=0;
    return 0;
}
