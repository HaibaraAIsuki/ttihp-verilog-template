// SPDX-License-Identifier: Apache-2.0
// Extract the pre-edge SRAM transactions from an Icarus zero-delay VCD.
// One little-endian 16-bit word per macro, ordered program, scratch, PPE0..3.
// 0 means disabled. 0x4000 and 0x8000 mark reads and writes respectively.
#include <array>
#include <charconv>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
using namespace std;
constexpr int N=6;
enum Port { CLK, MEN, WEN, REN, ADDR, BIST, COUNT };
const array<string,COUNT> ports={"A_CLK","A_MEN","A_WEN","A_REN","A_ADDR","A_BIST_EN"};
const int width[N]={10,9,8,8,8,8};
struct Signal { int unit, port; };
using Frame=array<array<int,COUNT>,N>;
unordered_map<uint64_t,vector<Signal>> selected;
Frame value, before;
array<string,N> names={"soc.program_ram.genblk1.mb","","soc.engine[0].genblk1.p.sram",
                       "soc.engine[1].genblk1.p.sram","soc.engine[2].genblk1.p.sram",
                       "soc.engine[3].genblk1.p.sram"};
uint64_t first, count, sample, now;
bool started=false;
void require(bool ok,const char *msg) {
    if (!ok) throw runtime_error(msg);
}
uint64_t identifier(const string& s, size_t pos) {
    require(s.size()>pos && s.size()-pos<=8,"unsupported VCD identifier");
    uint64_t result=0;
    for (;pos<s.size();++pos) result=(result<<8)|static_cast<unsigned char>(s[pos]);
    return result;
}
void header() {
    string s,tag,kind,label,word,pin;
    vector<string> path;
    Frame found{};
    bool end=false,ps=false;
    while (getline(cin,s)) {
        if (s=="$enddefinitions $end") { end=true;break; }
        if (s=="$timescale") {
            require(bool(getline(cin,s)) && s.find("1ps")!=string::npos,"timescale");
            require(bool(getline(cin,s)) && s=="$end","timescale end");
            ps=true;
        } else if (s.compare(0,7,"$scope ")==0) {
            istringstream fields(s);
            require(bool(fields>>tag>>kind>>word),"scope");
            path.push_back(word);
        } else if (s.compare(0,8,"$upscope")==0) {
            require(!path.empty(),"scope depth");
            path.pop_back();
        } else if (path.size()==3 && s.compare(0,5,"$var ")==0) {
            int n;
            istringstream fields(s);
            require(bool(fields>>tag>>kind>>n>>label>>pin),"declaration");
            if (pin=="A_MEN") {
                require(path[0]=="pin_screen" && path[1]=="chip","unexpected SRAM");
                if (path[2]=="soc.genblk3.data0.genblk2.mb" || path[2]=="soc.scratch.data0.genblk2.mb") {
                    require(names[1].empty(),"duplicate scratch");
                    names[1]=path[2];
                }
            }
            // Scratch A_ADDR precedes A_MEN in Icarus, so match both hierarchy variants.
            for (int i=0;i<N;++i) {
                if (i==1 && path[2]!="soc.genblk3.data0.genblk2.mb" && path[2]!="soc.scratch.data0.genblk2.mb") continue;
                if (i!=1 && path[2]!=names[i]) continue;
                for (int k=0;k<COUNT;++k) if (ports[k]==pin) {
                    require(path[0]=="pin_screen" && path[1]=="chip","root");
                    require(kind=="wire" && n==(k==ADDR ? width[i] : 1),"port width");
                    require(++found[i][k]==1,"duplicate port");
                    selected[identifier(label,0)].push_back({i,k});
                }
            }
        }
    }
    require(end && ps && path.empty(),"incomplete VCD header");
    for (int i=0;i<N;++i) {
        require(!names[i].empty(),"missing memory");
        for (int k=0;k<COUNT;++k) require(found[i][k]==1,"missing port");
        value[i].fill(-1);
    }
}
void finish_time() {
    if (!started) return;
    if (now==first) {
        for (const auto& m:value) require(m[CLK]==0,"initial clock");
        return;
    }
    bool rising=before[0][CLK]==0 && value[0][CLK]==1;
    for (int i=0;i<N;++i) {
        auto &m=before[i];
        require(m[CLK]==before[0][CLK] && value[i][CLK]==value[0][CLK],"clock alignment");
        require(m[BIST]==0 && value[i][BIST]==0,"BIST");
        if (!rising) continue;
        require(now==first+1+sample*20000 && sample<count,"unexpected sample time");
        require(m[MEN]==0 || m[MEN]==1,"unknown enable");
        int e=0;
        if (m[MEN]) {
            require((m[REN]==1 && m[WEN]==0) || (m[WEN]==1 && m[REN]==0),"access direction");
            require(m[ADDR]>=0 && m[ADDR]<(1<<width[i]),"enabled address");
            e=(m[WEN] ? 0x8000 : 0x4000)|m[ADDR];
        }
        cout.put(char(e&255)).put(char(e>>8));
    }
    if (rising) ++sample;
}
void update(const string& s) {
    if (s.empty() || s[0]=='$') return;
    if (s[0]=='#') {
        finish_time();
        auto next=stoull(s.substr(1));
        require(started ? next>now : next==first,"VCD time order");
        now=next;
        started=true;
        before=value;
        return;
    }
    require(started,"value before time");
    bool bus=s[0]=='b';
    size_t end=bus ? s.find(' ') : 1;
    require(end!=string::npos,"VCD vector");
    auto it=selected.find(identifier(s,bus?end+1:1));
    if (it==selected.end()) return;
    int v=0;
    for (size_t j=bus?1:0;j<end;++j) {
        if (s[j]!='0' && s[j]!='1') { v=-1;break; }
        v=v*2+s[j]-'0';
    }
    for (Signal pin:it->second) {
        require(bus==(pin.port==ADDR),"scalar/vector mismatch");
        value[pin.unit][pin.port]=v;
    }
}
}
int main(int argc,char **argv) {
    try {
        require(argc==3,"first_ps cycles");
        first=stoull(argv[1]);
        count=stoull(argv[2]);
        cin.tie(nullptr);
        ios_base::sync_with_stdio(false);
        header();
        string s;
        while (getline(cin,s)) update(s);
        finish_time();
        require(cin.eof() && cout.good(),"stream");
        require(sample==count && now==first+1+20000*count,"window length");
        return 0;
    } catch (const exception& error) {
        cerr<<"SRAM event check at "<<now<<" ps: "<<error.what()<<'\n';
        return 1;
    }
}
