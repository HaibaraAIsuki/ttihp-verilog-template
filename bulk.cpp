// SPDX-License-Identifier: Apache-2.0
// Check the driver on the rising-edge public API. A falling edge stages the
// router before each observable sample. No access to DUT internals.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
extern "C" unsigned tick(unsigned reset_n, unsigned ui, unsigned pads);
static unsigned clocks, sample;
static void check(bool good,const char *why){
    if (!good) {
        std::fprintf(stderr,"%s at tick %u, sampled %06x\n",why,clocks,sample);
        std::exit(2);
    }
}
static unsigned step(unsigned ui=0, unsigned pads=0, unsigned reset_n=1){
    ++clocks;
    return sample=tick(reset_n,ui,pads);
}
static unsigned wait_oe(unsigned mask){
    for(unsigned n=0;n<30000;++n){
        unsigned oe=(step()>>8)&255;
        if(oe==mask) return sample;
        check(!oe || !mask,"unexpected ownership");
    }
    check(false,"ownership timeout");
    return 0;
}
static void pulse(){
    check(wait_oe(1)&1,"program pulse");
    wait_oe(0);
}
static void stream(){
    check(wait_oe(15)==0x100f08,"stream select");
    step(0x19,0xe0);
    check((step(0,0xf0)&255)==13,"stream pair 1");
    check(step(32,128)==0x3e0f0e,"stream pair 2");
    step(0,128);
    check((step()>>16)==0x90,"stream completion");
    wait_oe(0);
}
int main(int argc,char **argv){
    check(argc==5,"arguments");
    std::ifstream boot(argv[1]),wire(argv[2],std::ios::binary);
    std::ofstream host(argv[3],std::ios::binary);
    std::ofstream txwire(std::string(argv[3])+".tx",std::ios::binary);
    check(boot && wire && host && txwire,"files");
    int speed=std::atoi(argv[4]);
    check(speed==10 || speed==100,"rate");
    auto route=[speed](unsigned x){
        x&=255;
        return speed==100 ? ((x&15)<<4)|(x>>4) : x;
    };
    for(int n=0;n<8;n++)check(!(step(0,0,n>=4)&65535),"reset");
    unsigned x,len=0;
    while(boot>>std::hex>>x){
        check(x<256 && !(step(x)&65535),"boot isolation");
        ++len;
    }
    check(boot.eof() && len==8196 && step()>>16==0x51,"CRC");
    step(0x40);
    pulse();
    stream();
    check(route(wait_oe(route(15))>>16)==0x90,"MAC lease");
    unsigned tx=0,rx=0,cycles=0,blocked=0,active=0,last=0;
    bool held=false;
    unsigned char vec[3];
    while(wire.read(reinterpret_cast<char*>(vec),3)){
        unsigned ui=vec[0];
        unsigned pins=step(route(ui),route(vec[1]));
        unsigned status=route(pins>>16),data=route(pins);
        check((status&192)==128 && route(pins>>8)==15,"MAC lease");
        check((data&7)==vec[2],"TX dibit or enable");
        if(ui&16){check(status&16,"unaccepted TX nibble");++tx;}
        if(data&4){
            if(active%(100/speed)==0)txwire.put(data&3);
            ++active;
        }
        unsigned item=(status&15)|((data&8)<<1);
        if(held)check((status&32) && item==last,"changed stalled item");
        held=(status&32)&&!(ui&32);
        last=item;
        if(held)++blocked;
        if((status&32)&&(ui&32)){host.put(item);++rx;}
        ++cycles;
    }
    txwire.close();
    check(txwire.good(),"TX capture");
    host.close();
    check(wire.eof() && !wire.gcount() && !held && host.good(),"transfer completion");
    wait_oe(0);
    stream();
    pulse();
    for(int i=0;i<500;i++)step();
    check(sample==0xc10000,"firmware completion");
    std::printf("{\"mac_clocks\":%u,\"tx_enabled_clocks\":%u,\"host_tx_nibbles\":%u,\"host_rx_items\":%u,\"blocked_rx_clocks\":%u,\"total_clocks\":%u}\n",cycles,active,tx,rx,blocked,clocks);
}
