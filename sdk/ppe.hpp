// SPDX-License-Identifier: Apache-2.0
#pragma once
namespace ppe {
using u32=unsigned;
using u16=unsigned short;
using u8=unsigned char;
static_assert(sizeof(u32)==4 && sizeof(u16)==2 && sizeof(u8)==1);
inline volatile u32& io(unsigned offset) {
    return *reinterpret_cast<volatile u32*>(0x4000u+offset);
}
inline unsigned hart(){return io(0);}
inline bool rejected(){return io(16)!=0;}
inline void acknowledge(){io(16)=1;}
inline bool route(bool wide){io(20)=wide; return io(20)==unsigned(wide) && !rejected();}
enum class Error : unsigned {ok, invalid, busy, denied, fault, timeout};
struct Image {const u16 *data; unsigned size; u16 crc;};
class Engine {
    unsigned id;
    // A rejected write leaves the old image, SEALED and DONE observable.
    // Keep sticky diagnostics intact for the caller to acknowledge.
    bool available() const {return owned() && !rejected() && !(io(28)&6u);}
    static bool valid(const Image& image) {
        return image.data && image.size && image.size<=256;
    }
    void cmd(unsigned op,unsigned arg=0) const {io(128+4*id)=(op<<16)|(arg&65535);}
public:
    explicit Engine(unsigned n):id(n){}
    bool owned() const {return id<LANES && (HARTS==1 || (id&1)==hart());}
    unsigned status() const {return owned()?io(64+4*id):0x80000000u;}
    void park() const {if(owned())cmd(11);}
    void request_stop() const {if(owned())cmd(12);}
    Error load(const Image& image,u8 drain=0) const {
        if(!available())return Error::denied;
        if(!valid(image))return Error::invalid;
        if(status()&1)return Error::busy;
        cmd(1);cmd(3,drain);
        for(unsigned i=0;i<image.size;++i)cmd(2,image.data[i]);
        cmd(13,image.crc);
        if(rejected())return Error::denied;
        unsigned s=status();
        return (s&4) || !(s&(1u<<23)) ? Error::fault : Error::ok;
    }
    Error start(const Image& image,u8 byte) const {
        if(!available())return Error::denied;
        if(!valid(image))return Error::invalid;
        unsigned s=status();
        if(s&1)return Error::busy;
        if((s&4) || !(s&(1u<<23)))return Error::fault;
        cmd(4,byte);cmd(5,image.size);
        if(rejected())return Error::denied;
        return (status()&4) ? Error::fault : Error::ok;
    }
    Error wait(u8& result,unsigned budget=1024) const {
        if(!available())return Error::denied;
        while(budget--){
            unsigned s=status();
            if(s&4)return Error::fault;
            if(s&2){result=u8(s>>8);return Error::ok;}
        }
        return Error::timeout;
    }
};
}
