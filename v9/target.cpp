// SPDX-License-Identifier: Apache-2.0
static u8 take(){
    unsigned s;
    do s=io(0x40); while(!(s&0x10000));
    io(0x80)=0x90000;
    return s>>24;
}
static void push(u8 b){
    while(!(io(0x40)&0x20000)) {}
    io(0x80)=0x80000|b;
}
extern "C" unsigned demo(unsigned) {
    // Inputs: SDA, SCL, fault, format, pause, -, MISO. Outputs are independent.
    static const u16 map[16]={0x1c8,0x189,0x152,0x163,0x174,0,6,0x1c0,0x300,0x310};
    for(unsigned i=0;i<16;i++) io(0xc0+4*i)=map[i];
    io(0x1c)=1;
    if(io(0x1c)!=1) return 1;
    if(Engine(0).load(target,3)!=Error::ok || Engine(1).load(poller)!=Error::ok ||
       Engine(2).load(uart)!=Error::ok || Engine(3).load(mark)!=Error::ok) return 2;
    unsigned reg[4];
    reg[0]=0; reg[1]=0x60a0; reg[2]=0x4b00; reg[3]=0x5000;
    unsigned ptr=0;
    io(0x28)=15;
    io(0x2c)=1;
    for(;;){
        unsigned event=take();
        if(event==0x90){
            unsigned next=take();
            if(next<4) ptr=next;
        } else if(event==0x91){
            // The SPI producer supplies signed sixteenths in bits 15:3.
            // UI3 selects this conversion profile instead of raw snapshot reads.
            unsigned v=reg[ptr];
            if(!ptr) {
                unsigned sample=io(0x2c)&0xfff8;
                v=reg[1]&16 ? (sample|1) : ((sample<<1)&0xffff);
            }
            push(v>>8);
            push(v);
        } else if(event<8){
            unsigned hi=take();
            unsigned v=(hi<<8)|take();
            if(ptr==1) reg[1]=(v&0x1fd0)|0x6020;
            if(ptr>=2) reg[ptr]=v&(reg[1]&16 ? 0xfff8 : 0xfff0);
        } else return 3;
    }
}
