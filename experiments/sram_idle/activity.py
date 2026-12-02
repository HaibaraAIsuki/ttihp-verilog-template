"""Count actual reads, writes and MEN transitions during peer-checked transfers."""
import argparse
import ctypes
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from verification.engine_sim import Engine,check_terminal
from verification.protocols import uart_input,uart_output,spi_transfer,jtag_transfer
from verification.i2c_peer import i2c_transfer
from tools.programs import uart_rx,uart_tx,bit_period,spi,i2c_read,jtag_scan


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=ROOT/'runs/engine/v5-activity/engine.so')
    p.add_argument('--out',type=Path,default=ROOT/'runs/engine/v5-activity/profile.json')
    a=p.parse_args()
    d=Engine(a.library);fn=d.lib.sim_metric;fn.argtypes=[ctypes.c_void_p,ctypes.c_uint];fn.restype=ctypes.c_uint64
    names=['v4d_read_clocks','v5_read_clocks','write_clocks','v4d_MEN_transitions','v5_MEN_transitions','v4d_read_transitions','v5_read_transitions','elapsed_clocks']
    def snap():return [fn(d.sim,i) for i in range(len(names))]
    records=[]
    def profile(label,words,od,cb):
        before=snap();d.load(words,od); loaded=snap();cb()
        # Include the first post-terminal idle clock so MEN's trailing edge
        # is counted symmetrically even when the peer returns exactly on END.
        d.step();after=snap()
        def delta(start,end):return dict(zip(names,[e-s for s,e in zip(start,end)]))
        row={'case':label,'image_words':len(words),'upload':delta(before,loaded),'transaction':delta(loaded,after)}
        assert row['upload']['write_clocks']==len(words) and row['transaction']['write_clocks']==0
        row['transaction']['read_reduction_percent']=round(100*(1-row['transaction']['v5_read_clocks']/row['transaction']['v4d_read_clocks']),4)
        records.append(row)
    for rate in (9600,115200):
        def ur(rate=rate):check_terminal(uart_input(d,0xa5,50_000_000/rate,13),0xa5)
        profile(f'UART RX 8N1 {rate}',uart_rx(rate),0,ur)
        profile(f'UART TX 8N1 {rate}',uart_tx(rate),0,lambda:uart_output(d,0xa5,bit_period(rate)))
    for mode in range(4):
        profile(f'SPI mode {mode} one byte',spi(mode),0,lambda:spi_transfer(d,0xa5,0x39,mode,miso_lag=12))
    for khz in (100,400):
        profile(f'I2C register read {khz} kHz with 200-clock stretch',i2c_read(0x52,khz),3,
                lambda:i2c_transfer(d,register=0x39,reply=0xa5,address=0x52,read=True,khz=khz,stretch_at=5,stretch=200))
    profile('JTAG four IR and eight DR bits',jtag_scan(8,2,4),0,lambda:jtag_transfer(d,8,2,4,0xa5,0x39,tdo_lag=12))
    def spin():
        d.start();d.step(4096);d.cmd(11);check_idle=d.state>>24==0;assert check_idle
    profile('JUMP to itself, 4096 clocks then PARK',[0x9000],0,spin)
    profile('TXGET empty, 4096 clocks then PARK',[0xf7ff],0,spin)
    d.close()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(records,indent=2)+'\n')
    for row in records:
        x=row['transaction'];print(f'{row["case"]}: {x["v4d_read_clocks"]} -> {x["v5_read_clocks"]} read clocks; MEN edges {x["v4d_MEN_transitions"]} -> {x["v5_MEN_transitions"]}')
if __name__=='__main__':main()
