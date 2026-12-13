"""Python bus adapter to public Tiny Tapeout pins and system clock ticks."""
import ctypes
from pathlib import Path
from tools.host import Host


class Top:
    def __init__(self,library,peer,half=4,trace=None,host_type=Host):
        self.lib=ctypes.CDLL(str(Path(library).resolve()))
        ptr,u=ctypes.c_void_p,ctypes.c_uint
        self.lib.top_new.restype=ptr;self.lib.top_new.argtypes=[ctypes.c_char_p]
        for n,args,result in [('close',[],None),('ui',[u],None),('peer',[u],None),
                              ('uo',[],u),('pins',[],u),('time',[],ctypes.c_uint64),
                              ('step',[u],None)]:
            f=getattr(self.lib,'top_'+n)
            f.argtypes=[ptr,*args];f.restype=result
        self.handle=self.lib.top_new(None if trace is None else str(trace).encode())
        self.peer=peer;self.half=half
        peer.inspect(self)
        self.host=host_type(self.write_ui,self.read_uo,self.wait_half)

    def close(self): self.lib.top_close(self.handle)
    def write_ui(self,value): self.lib.top_ui(self.handle,value)
    def read_uo(self): return self.lib.top_uo(self.handle)
    def pins(self,value): self.lib.top_peer(self.handle,value)

    @property
    def time(self): return self.lib.top_time(self.handle)
    @property
    def state(self): return self.lib.top_pins(self.handle)

    def wait_half(self):
        self.advance(self.half)

    def advance(self,ticks):
        end=self.time+ticks
        while self.time<end:
            self.peer.inspect(self)
            event=self.peer.events[0][0] if self.peer.events else end
            self.lib.top_step(self.handle,min(end,event)-self.time)
        self.peer.inspect(self)
