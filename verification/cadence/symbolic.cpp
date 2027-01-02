// SPDX-License-Identifier: Apache-2.0
// Evaluate a flat Yosys BTOR2 transition system with ordered Boolean decision diagrams.
// Bits within every word are stored least significant first.
#include <algorithm>
#ifdef NDEBUG
#error Assertions must be enabled
#endif
#include <cassert>
#include <cstdint>
#include <fstream>
#include <functional>
#include <set>
#include <string>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <unordered_map>
#include <vector>
using namespace std;
using Bits=vector<int>;
struct Triple {
    int a,b,c;
    bool operator==(const Triple& t) const {return a==t.a && b==t.b && c==t.c;}
};
struct Hash {
    size_t operator()(const Triple& k) const {
        uint64_t t = (uint64_t(k.a)*0x9e3779b97f4a7c15ULL) ^
                     (uint64_t(k.b)*0x96de1b173f119089ULL) ^
                     (uint64_t(k.c)*0x37ef3cec6b2b3c95ULL);
        return t^(t>>32);
    }
};

// An ITE result is canonical because every internal node is ordered by
// variable, equal successors are removed and equal triples are interned.
constexpr int LAST = 712;

struct Diagram {
    struct Slot {Triple key; int result;};
    vector<Slot> cache;
    vector<Triple> nodes;
    unordered_map<Triple,int,Hash> ids;
    int fresh=0;
    Diagram() : cache(1<<21), nodes(2,{INT32_MAX,0,0}) {}
    int node(int var,int lo,int hi) {
        if(lo==hi) return lo;
        assert(var<nodes[lo].a && var<nodes[hi].a);
        if(nodes.size()>=13000000) throw runtime_error("decision diagram capacity");
        Triple key{var,lo,hi};
        auto p=ids.emplace(key,int(nodes.size()));
        if(p.second) nodes.push_back(key);
        return p.first->second;
    }
    int variable() { return node(++fresh,0,1); }
    int mux(int a,int b,int c) {
        if(!a || b==c) return c;
        if(a==1) return b;
        if(b==1 && !c) return a;
        Triple key{a,b,c};
        auto& entry=cache[Hash{}(key)&(cache.size()-1)];
        if(entry.key==key) return entry.result;
        int v=min({nodes[a].a,nodes[b].a,nodes[c].a});
        auto left=[&](int x){ return nodes[x].a==v ? nodes[x].b : x; };
        auto right=[&](int x){ return nodes[x].a==v ? nodes[x].c : x; };
        int lo=mux(left(a),left(b),left(c));
        int hi=mux(right(a),right(b),right(c));
        int out=node(v,lo,hi);
        entry={key,out};
        return out;
    }
    int neg(int x) {return mux(x,0,1);}
    int land(int x,int y) {return mux(x,y,0);}
    int lor(int x,int y) {return mux(x,1,y);}
    int diff(int x,int y) {return x==y ? 0 : mux(x,neg(y),y);}
} D;

Bits add(const Bits& a,const Bits& b,bool sub) {
    assert(a.size()==b.size());
    Bits out(a.size());
    // Two's complement subtraction. In an equal input pair, carry is x.
    int carry=sub;
    for(size_t i=0;i<a.size();++i) {
        int x=a[i],y=sub?D.neg(b[i]):b[i],p=D.diff(x,y);
        out[i]=D.diff(p,carry);
        carry=D.mux(p,carry,x);
    }
    return out;
}
int relation(const Bits& a,const Bits& b,const string& op) {
    assert(a.size()==b.size());
    int eq=1,lt=0;
    for(size_t i=0;i<a.size();++i) {
        int unequal=D.diff(a[i],b[i]);
        eq=D.land(eq,D.neg(unequal));
        int preferred=op=="slt" && i+1==a.size()?a[i]:b[i];
        lt=D.mux(unequal,preferred,lt);
    }
    if(op=="eq") return eq;
    if(op=="neq") return D.neg(eq);
    if(op=="slt" || op=="ult") return lt;
    if(op=="ugt") return D.neg(D.lor(lt,eq));
    if(op=="ulte") return D.lor(lt,eq);
    if(op=="ugte") return D.neg(lt);
    throw runtime_error("comparison "+op);
}
Bits constant(unsigned n,uint64_t x) {
    Bits out(n);
    for(auto& z:out) {z=x&1; x>>=1;}
    return out;
}

struct Op {
    string name;
    int n=0, a=0, b=0, c=0;
    Bits data;
};

// Only support the operators in the generated, flattened model. A constraint,
// a division or a new state representation must not pass silently.
const set<string> unary={"slice","uext","sext","redand","redor","not","neg"};
const set<string> binary={"concat","and","or","add","sub","mul","sll","srl",
                          "eq","neq","slt","ult","ugt","ulte","ugte"};
void evaluate(const Op& f,const Bits& x,const Bits& y,const Bits& z,Bits& out) {
    int n=f.n, w=x.size();
    const string& op=f.name;
    assert(int(out.size())==n);
    if(op=="ite") {
        assert(w==1 && int(y.size())==n && int(z.size())==n);
        if(x[0]<=1) out=x[0]?y:z;
        else for(int j=0;j<n;++j) out[j]=D.mux(x[0],y[j],z[j]);
    } else if(op=="slice") {
        assert(f.c>=0 && f.b<w && f.b-f.c+1==n);
        copy_n(x.begin()+f.c,n,out.begin());
    } else if(op=="concat") {
        assert(w+int(y.size())==n);
        copy(x.begin(),x.end(),copy(y.begin(),y.end(),out.begin()));
    } else if(op=="uext" || op=="sext") {
        assert(f.b>=0 && w+f.b==n);
        fill(copy(x.begin(),x.end(),out.begin()),out.end(),op=="sext"?x.back():0);
    } else if(op=="redand" || op=="redor") {
        assert(n==1);
        int q=op=="redand";
        for(int a:x) q=op=="redand"?D.land(q,a):D.lor(q,a);
        out[0]=q;
    } else if(op=="not") {
        assert(n==w);
        for(int i=0;i<n;++i) out[i]=D.neg(x[i]);
    } else if(op=="and" || op=="or") {
        assert(w==n && y.size()==x.size());
        for(int i=0;i<n;++i) out[i]=op=="and"?D.land(x[i],y[i]):D.lor(x[i],y[i]);
    } else if(op=="add" || op=="sub") {
        out=add(x,y,op=="sub");
    } else if(op=="neg") {
        out=add(Bits(n),x,true);
    } else if(op=="mul") {
        assert(w==n && y.size()==x.size());
        fill(out.begin(),out.end(),0);
        for(int i=0;i<n;++i) if(y[i]) {
            Bits t(n);
            for(int j=i;j<n;++j) t[j]=D.land(x[j-i],y[i]);
            out=add(out,t,false);
        }
    } else if(op=="srl" || op=="sll") {
        assert(w==n && y.size()==x.size());
        out=x;
        int shift=1;
        for(int v:y) {
            if(v) {
                Bits old=out;
                for(int i=0;i<n;++i) {
                    int src=i+(op=="sll"?-shift:shift);
                    out[i]=D.mux(v,(src<0||src>=n)?0:old[src],old[i]);
                }
            }
            shift=min(n,shift*2);
        }
    } else {
        assert(n==1);
        out[0]=relation(x,y,op);
    }
    assert(int(out.size())==n);
}

// Exercise the same operation evaluator with genuinely symbolic short words,
// evaluating each resulting Boolean function on every input assignment.
void selftest() {
    for(int n=1;n<=4;++n) {
        int base=D.fresh+1, mask=(1<<n)-1, sign=1<<(n-1);
        Bits a(n), b(n);
        for(auto& v:a) v=D.variable();
        for(auto& v:b) v=D.variable();
        Bits select={D.variable()};
        set<string> checked;
        auto check=[&](string op,int width,auto expected,int high=0,int low=0) {
            Bits value(width);
            if(op=="ite") evaluate({op,width,0,0,0,{}},select,a,b,value);
            else evaluate({op,width,0,high,low,{}},a,b,{},value);
            checked.insert(op);
            for(int assignment=0;assignment<(1<<(2*n+1));++assignment) {
                int actual=0;
                for(auto it=value.rbegin();it!=value.rend();++it) {
                    int k=*it;
                    while(k>1) {
                        auto f=D.nodes.at(k);
                        assert(f.a>=base && f.a<=base+2*n);
                        k=assignment&(1<<(f.a-base))?f.c:f.b;
                    }
                    actual=2*actual+k;
                }
                int want=expected(assignment&mask,(assignment>>n)&mask,assignment>>(2*n));
                assert(actual==(want&((1<<width)-1)));
            }
        };
        check("ite",n,[](int x,int y,int s){return s?x:y;});
        check("concat",2*n,[&](int x,int y,int){return (x<<n)|y;});
        for(int h=0;h<n;++h) for(int l=0;l<=h;++l)
            check("slice",h-l+1,[l](int x,int,int){return x>>l;},h,l);
        check("sext",n+1,[&](int x,int,int){return (x^sign)-sign;},1);
        check("uext",n+1,[](int x,int,int){return x;},1);
        check("redand",1,[&](int x,int,int){return x==mask;});
        check("redor",1,[](int x,int,int){return x!=0;});
        check("not",n,[](int x,int,int){return ~x;});
        check("neg",n,[](int x,int,int){return -x;});
        check("and",n,[](int x,int y,int){return x&y;});
        check("or",n,[](int x,int y,int){return x|y;});
        check("add",n,[](int x,int y,int){return x+y;});
        check("sub",n,[](int x,int y,int){return x-y;});
        check("mul",n,[](int x,int y,int){return x*y;});
        check("sll",n,[](int x,int y,int){return x<<y;});
        check("srl",n,[](int x,int y,int){return x>>y;});
        check("eq",1,[](int x,int y,int){return x==y;});
        check("neq",1,[](int x,int y,int){return x!=y;});
        check("slt",1,[&](int x,int y,int){return (x^sign)<(y^sign);});
        check("ult",1,[](int x,int y,int){return x<y;});
        check("ugt",1,[](int x,int y,int){return x>y;});
        check("ulte",1,[](int x,int y,int){return x<=y;});
        check("ugte",1,[](int x,int y,int){return x>=y;});
        set<string> supported=unary;
        supported.insert(binary.begin(),binary.end());
        supported.insert("ite");
        assert(checked==supported);
    }
    D=Diagram();
}

vector<Op> code(1);
vector<Bits> word;
vector<int> state, following, free_state;
int packet=0, bad=0;
vector<bool> live, terminal;

vector<int> operands(const Op& f) {
    if(f.name=="const" || f.name=="input" || f.name=="state") return {};
    if(unary.count(f.name)) return {f.a};
    if(f.name=="ite") return {f.a,f.b,f.c};
    assert(binary.count(f.name));
    return {f.a,f.b};
}

void cone(vector<bool>& need) {
    for(int id=int(code.size())-1;id>0;--id) if(need[id])
        for(int arg:operands(code[id])) need.at(arg)=true;
}

void load(const string& filename) {
    ifstream file(filename);
    assert(file);
    set<int> initialized, fixed, used;
    string s, kind;
    while(getline(file,s)) {
        istringstream row(s.substr(0,s.find(';')));
        row>>ws;
        if(row.eof()) continue;
        int id=0, type=0;
        Op cell;
        row>>id>>cell.name;
        assert(row && id==int(code.size()));
        const string& op=cell.name;
        if(op=="sort") {
            row>>kind>>cell.n;
            assert(kind=="bitvec" && cell.n>=1 && cell.n<=512);
        } else if(op=="bad") {
            assert(!bad);
            row>>bad;
            assert(bad>0 && bad<id && code[bad].n==1);
            used.insert(bad);
        } else {
            row>>type;
            assert(type>0 && type<id && code[type].name=="sort");
            int n=cell.n=code[type].n;
            if(op=="const") {
                row>>kind;
                assert(int(kind.size())==n);
                for(auto it=kind.rbegin();it!=kind.rend();++it) {
                    assert(*it=='0'||*it=='1');
                    cell.data.push_back(*it-'0');
                }
            } else if(op=="state") {
                state.push_back(id);
                if(n==280 || n==408) { assert(!packet); packet=id; }
            } else if(op=="init" || op=="next") {
                row>>cell.a>>cell.b;
                assert(cell.a>0 && cell.a<id && code[cell.a].name=="state");
                assert(cell.b>0 && cell.b<id && code[cell.b].n==n && code[cell.a].n==n);
                if(op=="init") {
                    // This parser requires the initialization to precede
                    // every use of its state, including other initializers.
                    assert(!used.count(cell.a) && !initialized.count(cell.a));
                    assert(cell.a!=cell.b && cell.a!=packet);
                    initialized.insert(cell.a);
                } else {
                    assert(!fixed.count(cell.a));
                    fixed.insert(cell.a);
                    following.push_back(id);
                    if(cell.a==packet) assert(cell.b==packet);
                }
                used.insert(cell.b);
            } else if(op!="input") {
                row>>cell.a;
                if(op=="slice" || op=="ite") row>>cell.b>>cell.c;
                else if(op=="uext" || op=="sext" || binary.count(op)) row>>cell.b;
                else if(!unary.count(op)) throw runtime_error("unsupported BTOR2 operator "+op);
                for(int arg:operands(cell)) {
                    assert(arg>0 && arg<id);
                    used.insert(arg);
                }
            }
        }
        assert(row);
        code.push_back(cell);
    }
    assert(file.eof() && bad && packet && fixed.count(packet));
    assert(state.size()==331 && initialized.size()==261 && fixed.size()==326);
    for(int i:state) if(!fixed.count(i)) free_state.push_back(i);

    // Only the selected frame is queried. At earlier frames compute all
    // transition and initialization fan-in. Every transition is retained.
    live.resize(code.size());
    terminal.resize(code.size());
    for(auto& f:code) if(f.name=="next" || f.name=="init") live.at(f.b)=true;
    terminal[bad]=true;
    cone(live);
    cone(terminal);
    word.resize(code.size());
    for(size_t k=1;k<code.size();++k) word[k].resize(code[k].n);

    // The variable order keeps the fields of each peer adjacent.
    // It is not an assumption on any two bits.
    auto& p=word[packet];
    for(int lane=0;lane<4;++lane) {
        for(int j=37;j>=32;--j) p[lane*38+j]=D.variable();
        if(p.size()==408)
            for(int j=0;j<32;++j) p[280+lane*32+j]=D.variable();
        for(int j=0;j<32;++j) p[152+lane*32+j]=D.variable();
        for(int j=0;j<32;++j) p[lane*38+31-j]=D.variable();
    }
    assert(*min_element(p.begin(),p.end())>1 && set<int>(p.begin(),p.end()).size()==p.size());
    for(int i:state) if(i!=packet) for(auto& v:word[i]) v=D.variable();
}

void step(int tick) {
    const auto& need=(tick==LAST?terminal:live);
    for(size_t id=1;id<code.size();++id) {
        const auto& f=code[id];
        const auto& op=f.name;
        auto& out=word[id];
        if(op=="init") {
            if(!tick) word[f.a]=word[f.b];
        } else if(!need[id] || op=="state") {
            continue;
        } else if(op=="const") {
            out=f.data;
        } else if(op=="input") {
            for(auto& x:out) x=D.variable();
        } else {
            // For slice/extension f.b and f.c are literals, not node IDs.
            bool single=(op=="slice" || op=="uext" || op=="sext");
            evaluate(f,word[f.a],word[single?0:f.b],word[op=="ite"?f.c:0],out);
        }
    }
}

void compact() {
    // Only state words survive one BTOR2 transition.
    auto prev=move(D.nodes);
    D.nodes.assign(2,{INT32_MAX,0,0});
    D.ids.clear();
    fill(D.cache.begin(),D.cache.end(),Diagram::Slot{});
    vector<int> known(prev.size());
    function<int(int)> visit = [&](int k) ->int {
        if(k<=1)return k;
        if(known[k])return known[k];
        auto f=prev[k];
        int lo=visit(f.b),hi=visit(f.c);
        return known[k]=D.node(f.a,lo,hi);
    };
    for(int k:state)for(auto& v:word[k])v=visit(v);
}

int early_failure() {
    // The monitor deliberately asks for an early sample on just one bit.
    const auto& p=word[packet];
    Bits prefix(p.begin()+108,p.begin()+114);
    Bits command(p.begin()+91,p.begin()+108);
    int present=D.land(relation(prefix,constant(6,25),"ugte"),relation(prefix,constant(6,32),"ulte"));
    // Only a ten-clock slot can have a six-clock low in the mixed case.
    int late=p.size()==408 ? D.land(p[240],p[368]) : p[240];
    return D.land(present,D.land(relation(command,constant(17,0x600),"eq"),D.neg(late)));
}

int main(int argc,char** argv) {
    if(argc!=3 || (string(argv[2])!="edges" && string(argv[2])!="early")) return 2;
    bool early=string(argv[2])=="early";
    selftest();
    load(argv[1]);
    for(int tick=0;tick<=LAST;++tick) {
        if(tick && D.nodes.size()>4000000) compact();
        if(tick) for(int i:free_state) for(auto& v:word[i]) v=D.variable();
        step(tick);
        if(tick==LAST) break;
        vector<Bits> pending;
        for(int j:following) pending.push_back(word[code[j].b]);
        size_t k=0;
        for(int j:following) word[code[j].a]=pending[k++];
    }
    int expected=early_failure();
    assert(expected>1);
    if(word[bad][0]!=(early?expected:0)) {
        cerr<<"different failure set"<<endl;
        return 1;
    }
    cout<<"PASS bound "<<LAST<<" bad == "<<(early?"early_READ2":"false")<<'\n';
}
