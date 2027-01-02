// SPDX-License-Identifier: Apache-2.0
// SPI mode 0 protocol observer. Host transitions never coincide with either core edge.
#include "Vsystem_spi.h"
#include <cstdlib>
#include <fstream>
#include <algorithm>
#include <vector>
#include <iostream>
#include <string>
using namespace std;
using Time = long long;
vector<int> image, map9;
int crc, window, low_ns, high_ns;
struct DUT{
    Vsystem_spi d;
    Time now=0,edge=10,changed=0,on=-1,off=-1;
    int nf=0,released=0;
    int pad() {return d.oe & 8 ? d.miso : -1;}
    void level(int p,int ns){
        d.spi=p;
        d.eval();
        Time end=now+ns;
        while(edge<=end){
            int prev=pad();
            d.clk=!d.clk;
            if(d.clk && d.fetch) ++nf;
            d.eval();
            if (d.oe & ~8) abort();
            int cur=pad();
            if(cur!=prev){
                changed=edge;
                if(cur!=-1 && prev==-1 && on<0) on=edge;
                if(cur==-1){off=edge;++released;}
            }
            edge+=10;
        }
        now=end;
    }
    void command(int c,int a){d.cmd=c;d.arg=a;d.cmd_valid=1;level(1,20);d.cmd_valid=0;}
    DUT(){
        d.live=0;d.control=0;d.write_map=0;d.cmd_valid=0;d.clk=0;
        level(1,80);d.live=1;
        for(int j=0;j<16;++j) {
            d.slot=j;d.data=(j^8)|((j^8)<<4)|(j==11?256:0);
            d.write_map=1;level(1,20);
        }
        d.write_map=0;d.control=1;d.data=1;level(1,20);
        d.control=0;level(1,60);
        command(1,0);
        for(int v:image)command(2,v);
        command(13,crc);
        command(10,window<<8);
        command(3,0);
        command(14,0xb601);
        command(5,image.size());
        level(1,700);
        if(!d.enabled||d.rejected||d.fault||!d.running){cerr<<"Setup failed"<<endl;abort();}
    }
    void run(int phase,int pre,int command,int n,int expect,int cut,int extra,string kind,int number){
        // phases are relative to a core rising edge at t=10+20k ns
        const int h=low_ns, hh=high_ns;
        level(1,640+int((10+phase-(now%20)+20)%20));
        nf=0;on=off=-1;released=0;
        int bad=0,slow=-1,idx=-1,other=-1;
        if(pad()!=-1) bad|=1;
        level(0,pre*20);
        for(int b=n-1;b>=0;--b){
            int p=((command>>b)&1)<<2;
            level(p,h);level(p+2,hh);
        }
        Time fall=now;
        if(on>=0) bad|=1;
        int abort_delta=-1,release=-1;
        if(cut>=0){
            if(extra==3){ // CS deasserts before first reply, SCK remains high
                level(3,20*cut);level(1,640);
            } else if(extra==1){ // pause SCK high mid-output, then raise CS
                level(0,h);level(2,hh);
                if(pad()!=((expect>>7)&1))bad|=2;
                level(3,640);
                if(pad()!=-1) bad|=16;
                level(1,640);
            } else if(extra==2){ // pause on selected SCK low before first sample
                level(0,20*cut);level(1,640);
            } else { // raise CS on or after last command fall, hold SCK low
                if(cut>0)level(0,cut*20);
                level(1,640);
            }
            Time tcs=fall+20*cut;
            if(extra==1)tcs=fall+h+hh;
            if(extra==3)tcs=fall;
            if(on>=tcs)abort_delta=on-tcs;
            if(off>=tcs)release=off-tcs;
            if(pad()!=-1) bad|=8;
        } else {
            for(int b=7;b>=0&&extra>0;--b){
                Time ti=now;
                level(0,h);
                int want=expect>=0 ? (expect>>b)&1 : -1;
                const int before=pad();
                if(before!=want){bad|=2;if(idx<0)idx=7-b;}
                if(changed>=ti && before==want){slow=max(slow,int(changed-ti));if(b<7)other=max(other,int(changed-ti));}
                level(2,hh);
                if(changed>=ti+h || pad()!=want){bad|=4;if(idx<0)idx=7-b;}
            }
            level(0,640);
            if(pad()!=-1)bad|=8;
            level(1,640);
            if(pad()!=-1)bad|=8;
            if(expect<0 && on>=0)bad|=32;
            if(expect>=0 && (on<0||released!=1))bad|=64;
        }
        if(d.fault || !d.running)bad|=128;
        cout<<h<<','<<hh<<','<<phase<<','<<pre<<','<<kind<<','<<number<<','<<expect<<','<<bad<<','<<idx<<','
            <<(on<0?-1:on-fall)<<','<<slow<<','<<other<<','<<abort_delta<<','<<release<<','<<nf<<'\n';
    }
};
vector<int> readhex(string f){ifstream src(f);vector<int> out;int x;while(src>>hex>>x)out.push_back(x);return out;}

int main(int argc, char **argv) {
    if(argc!=7) return 1;
    image=readhex(argv[1]);
    map9=readhex(argv[2]);
    if(image.size()!=256 || map9.size()!=128) return 1;
    crc=atoi(argv[3]);
    window=atoi(argv[4]);
    low_ns=atoi(argv[5]);
    high_ns=atoi(argv[6]);
    if (low_ns<=0 || high_ns<=0 || (low_ns|high_ns)&1) return 1;
    cout<<"low_ns,high_ns,phase_ns,pre,kind,id,expected,error,first_bad_bit,oe_ns,transition_ns,subsequent_ns,oe_after_cs_ns,release_ns,fetches\n";
    for(int phase=1; phase<20; phase+=2) for(int pre:{32,33}) {
        DUT a;
        auto read=[&](int addr,string kind="read"){
            int val=(addr<128 && (map9[addr]&256)) ? (map9[addr]&255) : -1;
            a.run(phase,pre,0x030000|addr,24,val,-1,1,kind,addr);
        };
        auto status=[&](int wel){a.run(phase,pre,5,8,wel,-1,1,"status",wel);};
        auto cmd=[&](int opcode, int len, string kind, int wel){
            a.run(phase,pre,opcode,len,-1,-1,0,kind,0);
            status(wel);
        };
        status(0);
        cmd(3,7,"short_wren",0);
        cmd(6<<8,16,"long_wren",0);
        cmd(6,8,"wren",2);
        cmd(2,7,"short_wrdi",2);
        cmd(4<<8,16,"long_wrdi",2);
        cmd(4,8,"wrdi",0);
        for(int addr=0;addr<256;++addr) read(addr);
        for(int upper=1;upper<256;++upper) read(upper*256+(upper&3),"upper");
        a.run(phase,pre,0xff,8,-1,-1,1,"bad_opcode",0);
        for(int j=1;j<=23;++j)
            a.run(phase,pre,0x30000>>(24-j),j,-1,-1,0,"prefix",j);
        read(0,"recovery");
        for(int k=0;k<=8;++k) {
            a.run(phase,pre,0x30000,24,map9[0]&255,k,0,"abort",k);
            read(0,"recovery");
        }
        a.run(phase,pre,0x30000,24,map9[0]&255,0,1,"high_abort",0);
        read(0,"recovery");
        a.run(phase,pre,0x30000,24,map9[0]&255,540,2,"stall540",0);
        read(0,"after_stall");
        a.run(phase,pre,0x30000,24,map9[0]&255,540,3,"high_sck",0);
        read(0,"high_sck_retry");
    }
}
