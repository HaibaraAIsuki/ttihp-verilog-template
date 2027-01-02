// SPDX-License-Identifier: Apache-2.0
// Every trit represents {0}, {1} or both. An inconclusive output fails.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#ifdef NDEBUG
#error Build with assertions enabled
#endif
using namespace std;
using Bit = uint8_t;
constexpr Bit both = 2;
constexpr Bit combine(Bit a, Bit b) { return a==b ? a : both; }
// Union over both branches when a mux selector is indeterminate.
constexpr Bit mux(Bit sel, Bit a, Bit b) { return sel==0 ? a : sel==1 ? b : combine(a,b); }
constexpr Bit land(Bit a, Bit b) { return mux(a,0,b); }
using Wire = unsigned;
struct Cell {
    array<Wire,5> p;
    const Bit *table;
    Wire dst;
    void eval(Bit *v) const {
        unsigned x = v[p[0]];
        for(unsigned i=1;i<5;++i) x = 3*x + v[p[i]];
        v[dst] = table[x];
    }
};
struct Reg { Wire q,d; bool clearable; };
struct Bank {
    unsigned ab, width;
    Wire men, wen, ren;
    array<Wire,10> address;
    array<Wire,32> din, mask, dout;
    vector<Bit> bits;
    size_t uncertain=0, writes=0, reads=0;
    void parse(istream &in) {
        in >> ab >> width >> men >> wen >> ren;
        assert(8<=ab && ab<=10 && (width==16 || width==32));
        for(unsigned i=0;i<ab;++i) in>>address[i];
        for(auto bus:{&din,&mask,&dout})
            for(unsigned i=0;i<width;++i) in>>(*bus)[i];
        bits.assign(width<<ab,both);
    }
    void step(const Bit *v, Bit *next, bool skip) {
        Bit wr=land(v[men],v[wen]), rd=land(v[men],v[ren]);
        for(unsigned j=0;j<width;++j) next[dout[j]]=v[dout[j]];
        if(!rd && !wr) return;
        unsigned addr=0, wild=0;
        for(unsigned i=0;i<ab;++i) {
            auto bit=v[address[i]];
            if(bit==1) addr|=1u<<i;
            if(bit==both) wild|=1u<<i;
        }
        writes+=wr==1;
        reads+=rd==1;
        if(wild || wr==both || rd==both) ++uncertain;
        if(skip && ab==10 && wr==1 && addr==0 && !wild) return;
        // Include every matching word. A possible write to one of multiple
        // addresses preserves the old word as one of the alternatives.
        unsigned sub=wild;
        for(;;) {
            Bit *word=bits.data()+(addr|sub)*width;
            for(unsigned j=0;j<width;++j) {
                Bit merge=mux(land(wr,v[mask[j]]),word[j],v[din[j]]);
                auto q=dout[j];
                // The pinned ideal model returns the merged word if both
                // enables are asserted. With no read it holds its output.
                Bit out=mux(rd,v[q],merge);
                next[q]=sub==wild ? out : combine(next[q],out);
                word[j]=wild ? combine(merge,word[j]) : merge;
            }
            if(!sub) break;
            sub=(sub-1)&wild;
        }
    }
};
struct Machine {
    unsigned nets, sources, nops, ntypes;
    Wire clk, en, rst;
    array<Wire,8> ui, pads;
    array<Wire,24> pins;
    vector<Bit> v, next;
    vector<array<Bit,243>> tables;
    vector<Cell> all, before_fall;
    array<vector<Reg>,2> regs;
    array<Bank,6> mem;
    uint64_t starts=0, unconstrained=0;
    explicit Machine(istream &in) {
        in>>nets>>sources>>nops>>ntypes;
        assert(sources==3235 && nets==sources+nops && nets<100000 && ntypes<100);
        in>>clk>>en>>rst;
        for(auto &i:ui) in>>i;
        for(auto &i:pads) in>>i;
        for(auto &i:pins) in>>i;
        v.assign(nets+1,both);
        v[nets]=0; // Leading zero digits for tables with fewer than five inputs.
        next.assign(sources,both);
        tables.resize(ntypes);
        vector<unsigned> n(ntypes);
        for(unsigned j=0;j<ntypes;++j) {
            string s;
            in>>n[j]>>s;
            unsigned count=1;
            for(unsigned i=0;i<n[j];++i) count*=3;
            assert(n[j]<=5 && s.size()==count);
            for(unsigned i=0;i<count;++i) {
                assert('0'<=s[i] && s[i]<='2');
                tables[j][i]=s[i]-'0';
            }
        }
        for(unsigned i=sources;i<nets;++i) {
            unsigned k;
            in>>k;
            assert(k<ntypes);
            Cell cell;
            cell.dst=i;
            cell.table=tables[k].data();
            cell.p.fill(nets);
            for(unsigned j=5-n[k];j<5;++j) {
                in>>cell.p[j];
                assert(cell.p[j]<i);
            }
            all.push_back(cell);
        }
        for(unsigned i=0;i<3088;++i) {
            unsigned edge;
            Reg reg;
            in>>edge>>reg.clearable>>reg.q>>reg.d;
            assert(edge<=1 && reg.q<sources && reg.d<nets);
            regs[edge].push_back(reg);
        }
        for(auto &m:mem) m.parse(in);
        assert(in.good() && regs[1].size()==24 && regs[0].size()==3064);
        string extra;
        assert(!(in>>extra));
        // Only the falling-edge D cones are needed after the rising update.
        vector<bool> need(nets+1);
        for(auto r:regs[1]) need[r.d]=true;
        for(auto it=all.rbegin();it!=all.rend();++it) if(need[it->dst]) {
            for(auto p:it->p) need[p]=true;
            before_fall.push_back(*it);
        }
        reverse(before_fall.begin(),before_fall.end());
        cerr<<"GATES "<<all.size()<<" FALL "<<before_fall.size()<<'\n';
    }
    void rise(bool skip) {
        // Evaluate all state inputs from the same pre-edge snapshot.
        for(auto r:regs[0]) next[r.q]=(r.clearable && !v[en]) ? 0 : v[r.d];
        for(auto &m:mem) m.step(v.data(),next.data(),skip);
        for(auto r:regs[0]) v[r.q]=next[r.q];
        for(auto &m:mem) for(unsigned j=0;j<m.width;++j) v[m.dout[j]]=next[m.dout[j]];
    }
    void fall() {
        for(auto &c:before_fall) c.eval(v.data());
        for(auto r:regs[1]) next[r.q]=v[r.d];
        for(auto r:regs[1]) v[r.q]=next[r.q];
    }
    bool sample(uint64_t word,unsigned i,bool feedback,bool skip) {
        assert(word<(1ull<<41));
        if(i) rise(skip);
        // The trace updates the pins between rising and falling edges.
        if(i==0 || (v[en] && !(word>>40))) {
            ++starts;
            fill(v.begin(),v.begin()+sources,both);
            for(auto &m:mem) fill(m.bits.begin(),m.bits.end(),both);
        }
        v[en]=v[rst]=word>>40;
        v[clk]=0; // Clock trees have no data fanout (verified by the compiler).
        if(!v[en]) {
            for(auto r:regs[0]) if(r.clearable) v[r.q]=0;
        }
        for(unsigned j=0;j<8;++j) {
            v[ui[j]]=(word>>(32+j))&1;
            v[pads[j]]=(word>>(24+j))&1;
            if(feedback && j>=4) {
                v[pads[j]]=both;
                ++unconstrained;
            }
        }
        if(i) fall();
        for(auto &c:all) c.eval(v.data());
        for(unsigned j=0;j<24;++j) {
            if(v[pins[j]]!=((word>>j)&1)) {
                cerr<<"UNRESOLVED cycle "<<i<<" bit "<<j<<" want "<<((word>>j)&1)
                    <<" set "<<int(v[pins[j]])<<'\n';
                return false;
            }
        }
        return true;
    }
};
// Starting from a reachable set of states, use arbitrary pin data on
// every subsequent edge. Forget all memories except the read-only program.
// Repeating an abstract state discharges every future iteration of the loop.
bool isolated(Machine m,const string &observer) {
    ifstream f(observer);
    constexpr int widths[]={1,1,1,1,2,2,2,4,4,32};
    vector<vector<Wire>> obs;
    for(auto w:widths) {
        vector<Wire> row(w);
        for(auto &n:row) { assert(f>>n); assert(n<m.sources+2); }
        obs.push_back(row);
    }
    string extra;
    assert(!(f>>extra));
    auto check=[&](int i,uint32_t expected) {
        unsigned k=0;
        for(auto n:obs.at(i)) {
            auto bit=n<m.sources ? m.v[n] : n-m.sources;
            if(bit!=((expected>>k++)&1u)) return false;
        }
        return true;
    };
    ofstream orbit("orbit.bin",ios::binary), program("program.bin",ios::binary);
    for(const auto &b:m.mem) if(b.ab==10)
        program.write(reinterpret_cast<const char*>(b.bits.data()),b.bits.size());
    assert(program);
    map<vector<Bit>,int> seen;
    for(int step=0;step<1024;++step) {
        for(auto pin:m.ui) m.v[pin]=both;
        for(auto pin:m.pads) m.v[pin]=both;
        assert(m.v[m.en]==1 && m.v[m.rst]==1);
        for(auto &b:m.mem) if(b.ab!=10) {
            fill(b.bits.begin(),b.bits.end(),both);
            for(unsigned i=0;i<b.width;++i) m.v[b.dout[i]]=both;
        }
        // Sources include every FF, RAM output and primary input. Memories
        // omitted from the key are either immutable or just reset to top.
        vector<Bit> key(m.v.begin(), m.v.begin()+m.sources);
        orbit.write(reinterpret_cast<const char*>(key.data()),key.size());
        assert(orbit);
        if(seen.count(key)) {
            cout<<"PERIOD "<<seen.at(key)<<' '<<step-seen.at(key)<<' '<<step<<'\n';
            return true;
        }
        seen.emplace(key,step);
        for(auto &g:m.all) g.eval(m.v.data());
        if(!check(0,1) || !check(1,1) || !check(2,1) || !check(3,0) ||
           !check(4,0) || !check(7,0)) {
            cerr<<"CONTROL "<<step<<'\n';
            return false;
        }
        // Even a possible valid request must be a program-space read.
        if(!check(5,0) && !check(6,1)) {
            if(!check(8,0)) { cerr<<"STORE "<<step<<'\n'; return false; }
            for(int i=12;i<32;++i) {
                Wire pin=obs.at(9)[i];
                if((pin<m.sources ? m.v[pin] : pin-m.sources)!=0) {
                    cerr<<"ADDRESS "<<step<<'\n';
                    return false;
                }
            }
        }
        for(const auto &b:m.mem) if(b.ab==10) {
            if(land(m.v[b.men],m.v[b.wen])!=0) {
                cerr<<"PROGRAM WRITE "<<step<<'\n';
                return false;
            }
        }
        m.rise(false);
        m.fall();
    }
    cerr<<"NO RECURRENCE\n";
    return false;
}

int main(int argc,char**argv) {
    assert(argc>=6 && argc<=8);
    ifstream net(argv[1]),trace(argv[2]);
    Machine dut(net);
    unsigned count=stoul(argv[3]);
    bool feedback=stoi(argv[4]),skip=stoi(argv[5]);
    unsigned cut=argc>=7 ? stoul(argv[6]) : 0;
    assert(argc<8 || cut);
    ofstream dump("last.txt"), state, image;
    if(cut) {
        assert(8209<cut && cut<count);
        state.open("steps.bin",ios::binary);
        image.open("image.bin",ios::binary);
    }
    for(unsigned i=0;i<count;++i) {
        uint64_t word=0;
        assert(trace>>hex>>word);
        if(i==0) assert(!(word>>40));
        if(!dut.sample(word,i,feedback,skip)) {
            for(auto s:dut.v) dump<<int(s);
            dump<<'\n';
            return 2;
        }
        if(cut && i>=8209 && i<=cut) {
            state.write(reinterpret_cast<const char*>(dut.v.data()),dut.sources);
            assert(state);
            if(i==18126) {
                ofstream program("launch.bin",ios::binary);
                for(auto &m:dut.mem) if(m.ab==10)
                    program.write(reinterpret_cast<const char*>(m.bits.data()),m.bits.size());
                assert(program);
            }
            if(i==cut) for(auto &m:dut.mem) if(m.width==16) {
                image.write(reinterpret_cast<const char*>(m.bits.data()),m.bits.size());
                assert(image);
            }
        }
        if(i==cut && argc==8 && !isolated(dut,argv[7])) return 3;
        if((i+1)%20000==0) cerr<<"SAMPLES "<<i+1<<'\n';
    }
    string trailing;
    assert(!(trace>>trailing));
    for(auto &m:dut.mem) {
        cout<<"BANK "<<m.ab<<' '<<m.width<<' '<<m.reads<<' '<<m.writes<<' '
            <<m.uncertain<<' '<<count_if(m.bits.begin(),m.bits.end(),[](Bit x){return x==both;})<<'\n';
    }
    cout<<"PASS "<<count<<' '<<24ull*count<<' '<<dut.unconstrained<<' '<<dut.starts<<'\n';
}
