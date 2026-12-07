import struct, random
import traffic as m
seed = 73091
size = 1 << 20
header = struct.Struct(">IIII")
chunk = 1500 - header.size
m.MAXIMUM = (size + chunk - 1) // chunk
objects = {n: random.Random(seed+n).randbytes(size) for n in (1,2)}
counts = {1:0, 2:0}
original = m.body

def body(src, n):
    seq = counts[src]
    if seq >= m.MAXIMUM:
        return original(src, n)
    assert n == 1500
    counts[src] += 1
    data = objects[src][seq*chunk:(seq+1)*chunk]
    return original(src,0) + header.pack(src,seq,size,len(data)) + data.ljust(chunk,b'\0')

def recover(frames):
    result = bytearray()
    for i, packet in enumerate(frames):
        src, seq, total, length = header.unpack_from(packet)
        if (src,seq,total,length) != (2,i,size,min(chunk,size-len(result))):
            raise ValueError('wrong object, order or length')
        if len(packet)!=1500 or any(packet[header.size+length:]):
            raise ValueError('bad padding')
        result.extend(packet[header.size:header.size+length])
    if len(result)!=size or result!=objects[2]:
        raise ValueError('incomplete or corrupt object')
    return result

m.body = body
