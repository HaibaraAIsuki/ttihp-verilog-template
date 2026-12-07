// SPDX-License-Identifier: Apache-2.0
#pragma once
namespace ppe { namespace pins {
using Word=unsigned;
static_assert(sizeof(Word)==4);
struct Map {
    Word words[16];
    Word inputs,outputs;
    bool grouped,valid;
    explicit Map(bool grouped_mode):inputs(0),outputs(0),grouped(grouped_mode),valid(true){
        for(Word i=0;i<16;++i)words[i]=i;
    }
    bool allowed(Word l,Word p) const {
        return valid && l<16 && p<16 && (!grouped || ((l^p)&4)==0);
    }
    bool input(Word l,Word p){
        if(!allowed(l,p) || (inputs&(1u<<l)))return valid=false;
        inputs|=1u<<l;
        words[l]=(words[l]&~15u)|p;
        return true;
    }
    bool output(Word l,Word p,bool od=false){
        if(!allowed(l,p) || (outputs&(1u<<p)) || (od && p<8))return valid=false;
        outputs|=1u<<p;
        words[p]=(words[p]&15)|(l<<4)|256|(od?512:0);
        return true;
    }
    bool bidirectional(Word l,Word p,bool od=false){
        if(p<8 || !allowed(l,p) || (inputs&(1u<<l)) || (outputs&(1u<<p)))return valid=false;
        return input(l,p) && output(l,p,od);
    }
    bool check() const {
        if(!valid)return false;
        for(Word i=0;i<16;++i){
            Word w=words[i];
            if((w>>10) || ((w&512) && (i<8 || !(w&256))))return false;
            if(grouped && ((w^i)&4))return false;
            if(grouped && (w&256) && (((w>>4)^i)&4))return false;
        }
        return true;
    }
};
#ifndef PPE_PINS_IO
inline volatile Word& reg(Word address){
    return *reinterpret_cast<volatile Word*>(address);
}
#else
inline auto reg(Word address)->decltype(PPE_PINS_IO(address)){return PPE_PINS_IO(address);}
#endif
inline bool ready(Word want,Word budget){
    while(budget--){
        Word s=reg(0x401c)&15;
        if(s&8)return false;
        if(s==want)return true;
    }
    return false;
}
// Finish or abort all clients before this call. A blocked park can leave
// the prior mapping active. Always check the return value.
inline bool park(Word budget=64){
    if(!budget)return false;
    reg(0x401c)=0;
    return ready(0,budget);
}
inline bool apply(const Map& m,bool stream=false,Word rate=0,Word budget=64){
    if(!m.check() || rate>3 || !park(budget))return false;
    if(stream)reg(0x4018)=rate;
    for(Word i=0;i<16;++i)reg(0x40c0+4*i)=m.words[i];
    reg(0x401c)=stream?2:1;
    return ready(stream?3:1,budget);
}
} }
