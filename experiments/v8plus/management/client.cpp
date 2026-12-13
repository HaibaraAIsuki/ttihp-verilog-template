// SPDX-License-Identifier: Apache-2.0
// Bare-metal PPE client. Test assertions follow ordinary protocol checks.
#include "ppe.hpp"
using namespace ppe;
enum Op {MDIO_R, MDIO_W, WORD, BLOCK, WRITE, MODE, VOUT, STATUS, FRAG, TID};
enum Verdict {OK, WIRE, PEC, COUNT, FORMAT, DEVICE, HEADER, SEQUENCE, TAG, STALE, COMPLETION, DATA};
struct Job {Image image;Op op;unsigned arg,expected;Verdict verdict;};
#include "jobs.hpp"

static unsigned crc(unsigned state,unsigned v){
    state^=v;
    for(int i=0;i<8;++i)state=((state<<1)^((state&128)?7:0))&255;
    return state;
}
static bool exchange(const Job &j,u8 *buf,unsigned &n){
    const Engine e(0);
    if(e.load(j.image,j.op==MDIO_R || j.op==MDIO_W?2:3)!=Error::ok)return false;
    if(j.op==MDIO_W)io(128)=0x80000|(j.expected&255);
    if(e.start(j.image,j.arg)!=Error::ok)return false;
    n=0;
    for(unsigned poll=0;poll<32000;poll++){
        unsigned s=e.status();
        if(s&4)return j.verdict==WIRE;
        if(s&(1u<<16)){
            if(n>=74)return false;
            buf[n++]=s>>24;
            io(128)=0x90000;
        }else if(s&2)return j.verdict!=WIRE;
    }
    return false;
}
struct Receiver{
    unsigned exponent=0,tag=0,length=0,next=0;
    volatile u8 *const message=reinterpret_cast<volatile u8*>(0x1000);
    Verdict accept(const Job &j,const u8 *b,unsigned n){
        if(j.op==WRITE || j.op==MDIO_W)return n==0?OK:COUNT;
        if(j.op==MDIO_R)return n==2 && ((unsigned(b[0])<<8)|b[1])==j.expected?OK:DATA;
        if(j.op==FRAG || j.op==TID){
            if(n<10 || b[2]+4u!=n || b[2]>69)return COUNT;
            unsigned c=0;
            for(unsigned i=0;i<n;i++)c=crc(c,b[i]);
            if(c)return PEC;
            if(b[0]!=0x40 || b[1]!=15 || b[3]!=0x61 || b[4]!=1 || b[5]!=8 || b[6]!=9)return HEADER;
            unsigned f=b[7],seq=(f>>4)&3;
            if(j.op==TID){
                if(n<14 || (f&0xc8)!=0xc0 || b[8]!=1 || b[10]!=0 || b[11]!=2)return HEADER;
                if((f&7)!=(j.arg>>5))return TAG;
                if(n<14 || b[9]!=(j.arg&31))return STALE;
                if(b[12])return COMPLETION;
                return n==15 && b[13]!=255 && b[13]==j.expected?OK:DATA;
            }
            if(!(f&8))return HEADER;
            bool first=f&128,last=f&64;
            unsigned amount=n-9;
            if(first){
                if(length || last || amount!=64)return SEQUENCE;
                tag=f&7;
            }else{
                if(!length || next!=seq || !last)return SEQUENCE;
                if((f&7)!=tag)return TAG;
            }
            if(length+amount>128)return COUNT;
            for(unsigned i=0;i<amount;i++)message[length++]=b[8+i];
            next=(seq+1)&3;
            if(!last)return OK;
            if(length!=j.arg)return COUNT;
            // A whole-message fingerprint is a test oracle, not a wire MIC.
            unsigned hash=0;
            for(unsigned i=0;i<length;i++)hash=(hash<<5)-hash+message[i];
            length=0;
            return hash==j.expected?OK:DATA;
        }
        if(n<2)return COUNT;
        unsigned c=crc(crc(crc(0,128),j.arg),129);
        for(unsigned i=0;i<n;i++)c=crc(c,b[i]);
        if(c)return PEC;
        if(j.op==BLOCK){
            if(!b[0] || b[0]>32 || b[0]+2u!=n)return COUNT;
            unsigned hash=0;
            for(unsigned i=1;i<n-1;i++)hash=(hash<<5)-hash+b[i];
            return hash==j.expected?OK:DATA;
        }
        if(j.op==MODE){
            if(n!=2 || b[0]>=32 || b[0]<16)return FORMAT;
            exponent=32-b[0];
            return b[0]==j.expected?OK:DATA;
        }
        if(n!=3)return COUNT;
        unsigned word=b[1]*256u+b[0];
        if(j.op==STATUS && word)return DEVICE;
        if(j.op==VOUT){
            if(!exponent)return FORMAT;
            word=(word<<16)>>exponent;
        }
        return word==j.expected?OK:DATA;
    }
};
extern "C" unsigned demo(unsigned){
    if(!route(true))return 1;
    Receiver state;
    u8 buf[74];
    for(const Job &j:jobs){
        unsigned n;
        if(!exchange(j,buf,n))return 2;
        Verdict r=j.verdict==WIRE?WIRE:state.accept(j,buf,n);
        if(r!=j.verdict)return 10+unsigned(r);
        if(r!=OK){state.length=0;state.exponent=0;}
        Engine(0).park();
    }
    return state.length || rejected()?3:0;
}
