// SPDX-License-Identifier: Apache-2.0
// External peer harness, linked only to the frozen public tick bridge.
#include <fstream>
#include <iostream>
#include <vector>
#include <utility>
#include <cstdlib>
extern "C" unsigned tick(unsigned,unsigned,unsigned);
static void check(bool v){if(!v)std::abort();}
int main(int argc,char **argv){
    check(argc==4);
    std::ifstream input(argv[1],std::ios::binary),peer(argv[2]);
    std::ofstream log(argv[3]);
    check(input && peer && log);
    std::vector<unsigned char> commands(std::istreambuf_iterator<char>(input),{});
    check(commands.size()==8196);
    unsigned idle=0,dt,v;
    peer>>idle;
    std::vector<std::pair<unsigned,unsigned>> stim;
    while(peer>>dt>>v)stim.emplace_back(dt,v);
    for(unsigned rst:{0,0,1,1,1,1})check((tick(rst,0,255)&0xff00)==0);
    unsigned raw=0;
    for(auto ui:commands){raw=tick(1,ui,255);check(!(raw&0xa0ff00));}
    check(raw>>16==0x51 && tick(1,64,255)>>16==0xc0);
    unsigned prev=0,left=0,idx=0,ext=idle;
    bool started=false;
    for(unsigned n=1;n<=35000000;n++){
        if(started && !left){
            if(idx<stim.size()){
                left=stim[idx].first;
                ext=stim[idx++].second;
            }else ext=idle;
        }
        if(left)--left;
        raw=tick(1,0,ext?255:251);
        check(!(raw&0xfe00) && (raw>>16&0xd0)==0xc0);
        if(raw!=prev)log<<n<<" "<<raw<<"\n";
        if((prev&256) && !(raw&256))started=true;
        prev=raw;
        if(raw&0x210000){
            check(!(raw&0xff00));
            return 0;
        }
    }
    return 1;
}
