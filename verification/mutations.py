"""Run plausible faulty assembly images against unchanged wire-level scoreboards."""
import argparse
from pathlib import Path
from tools.assembler import assemble
from tools import programs as fw
from tools.onewire import read_rom_source, crc8
from verification.engine_sim import Engine,check_terminal
from verification.protocols import uart_input,uart_output,spi_transfer,jtag_transfer
from verification.i2c_peer import i2c_transfer
from verification.onewire_peer import one_read


def replace_once(text, old, new):
    if text.count(old)!=1:
        raise ValueError(f"mutation site needs review: {old!r}")
    return text.replace(old,new)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/v3/engine.so'))
    args=p.parse_args();d=Engine(args.library)
    killed=0
    def exercise(name,src,old,new,check,od=0):
        nonlocal killed
        modified=replace_once(src,old,new)
        d.load(assemble(src),od)
        check()  # a mutation is meaningful only if the unchanged image passes
        d.load(assemble(modified),od)
        try: check()
        except AssertionError as exc:
            print("DETECTED",name,repr(str(exc))[:120])
            killed+=1
        else: raise RuntimeError(f"oracle failed to detect {name}")

    try:
        uart=fw.uart_rx_source()
        def rx(): check_terminal(uart_input(d,0xb2,434,1),0xb2)
        exercise('UART receive-count 7',uart,'COUNT 8','COUNT 7',rx)
        def bad_stop(): check_terminal(uart_input(d,0xb2,434,1,stop=0),fault=True)
        exercise('UART accepts missing stop',uart,'EXPECT 1, 1','DELAY 1',bad_stop)
        exercise('UART clears high data before release',fw.uart_tx_source(),'DRIVE 1, 1, 0\n','',
                 lambda:uart_output(d,0xa5,434))
        sp=fw.spi_source(0)
        def spi(): spi_transfer(d,0x3a,0xcd,0,9)
        exercise('SPI SCK half-period one tick short',sp,'DELAY 22','DELAY 21',spi)
        exercise('SPI reversed MISO bit order',sp,'SAMPLE 2, MSB','SAMPLE 2, LSB',spi)
        exercise('SPI CS data changes on release',sp,'DRIVE 9, 8, 0\n','',spi)
        i2=fw.i2c_source(True)
        def read(): i2c_transfer(d,read=True,graceful=True)
        exercise('I2C read-bit low two ticks short',i2,'read_bit:\nDELAY 69','read_bit:\nDELAY 67',read,3)
        def nack(): i2c_transfer(d,read=True,nack=1,graceful=True)
        exercise('I2C NACK unchecked',i2,'BRPIN 1, 1, nack','DELAY 1',nack,3)
        def stretch(): i2c_transfer(d,read=True,stretch=400,stretch_at=5,graceful=True)
        exercise('I2C data-clock stretch ignored',i2,
                 'TXBIT 1, MSB\nDELAY 69\nDRIVE 1, 1, 1\nWAIT 0, 1, 512',
                 'TXBIT 1, MSB\nDELAY 69\nDRIVE 1, 1, 1\nDELAY 1',stretch,3)
        exercise('I2C final byte incorrectly ACKed',i2,
                 'the ninth high period.\nDELAY 69','the ninth high period.\nDRIVE 2, 0, 2',read,3)
        def js(): jtag_transfer(d,8,2,4,0xa6,0xc3,'pause_ir',3)
        jtag=fw.jtag_source()
        exercise('JTAG missing fifth reset edge',jtag,'COUNT 5','COUNT 4',js)
        exercise('JTAG exits Shift-DR before final sample',jtag,
                 'DRIVE 2, 2, 2\nTXBIT 2, LSB\nSAMPLE 3, LSB\nCALL clock',
                 'DRIVE 2, 0, 2\nTXBIT 2, LSB\nSAMPLE 3, LSB\nCALL clock',js)
        rom=b'\x28ABCDEF';rom+=bytes([crc8(rom)])
        src=read_rom_source()
        for name,old,new in [('1-Wire invalid zero-low duration','DELAY 3149','DELAY 2700'),
                             ('1-Wire one-high command bit inverted','CALL write_one\nCALL write_one',
                              'CALL write_one\nCALL write_zero')]:
            one_read(d,rom)
            try: one_read(d,rom,image=assemble(replace_once(src,old,new)))
            except AssertionError as exc:
                print('DETECTED',name,repr(str(exc))[:120]);killed+=1
            else: raise RuntimeError('oracle survived '+name)
    finally: d.close()
    print(f'PASS valid controls and {killed} intentionally broken program variants distinguishable')


if __name__=='__main__':main()
