// SPDX-License-Identifier: Apache-2.0
extern "C" unsigned demo(unsigned) {
    for(unsigned i=0;i<16;i++)
        io(0xc0+4*i)=(i<3?8+i:0) | (i==0 || i==7?0x1c0:i==11?0x130:0);
    io(0x1c)=1;
    if(io(0x1c)!=1) return 1;
    if(Engine(0).load(eeprom)!=Error::ok || Engine(3).load(mark)!=Error::ok) return 2;
    io(0x28)=9;
    io(0x2c)=1;
    for(;;) if(Engine(0).status()&4) return 3;
}
