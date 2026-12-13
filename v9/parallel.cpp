// SPDX-License-Identifier: Apache-2.0
extern "C" unsigned demo(unsigned) {
    // Pin inputs 0..7 are D0..D7. All lanes numbered 3 see UIO0.
    // Output echoes on UO[6:2] and UIO[3:1]. UIO0 is never driven.
    static const u16 map[16]={
        0x100,0x110,0x140,0x158,0x160,0x181,0x192,0x128,
        3,0x1a4,0x1c5,0x1d8,6,7,0,8
    };
    for(unsigned i=0;i<16;i++) io(0xc0+4*i)=map[i];
    io(0x1c)=1;
    if(io(0x1c)!=1 || Engine(0).load(parallel)!=Error::ok) return 1;
    for(unsigned i=1;i<4;i++) if(Engine(i).load(lanes)!=Error::ok) return 2;
    io(0x28)=15;
    io(0x2c)=1;
    // Drain each complete byte into a circular log in the private data window.
    unsigned pos=0;
    for(;;){
        unsigned data=0;
        for(unsigned i=1;i<4;i++){
            unsigned status;
            do status=Engine(i).status(); while(!(status&0x10000));
            io(128+4*i)=0x90000;
            data=(data>>3)|((status>>24&7)<<6);
        }
        reinterpret_cast<volatile u32*>(0x1000)[pos]=data&255;
        pos=(pos+1)&255;
    }
}
