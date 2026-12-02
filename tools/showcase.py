# SPDX-License-Identifier: Apache-2.0
"""Build the seven resident PPE-1 demo programs with a shared image checksum."""
import argparse
import hashlib
import json
from pathlib import Path
from .host import image_crc
from .i2c_recovery import bus_clear_source
from .jtag_idcode import idcode_source
from .jtag_timing import margin_scan_source
from .onewire import read_rom_source
from .programs import i2c_source, spi_source, uart_rx_source
from .resident import link


def sources():
    return [('uart',uart_rx_source()),('spi',spi_source(3)),('i2c',i2c_source(True)),
            ('jtag',margin_scan_source()),('clear',bus_clear_source(400)),
            ('onewire',read_rom_source()),('idcode',idcode_source())]


def build():
    words,segments=link(sources())
    masks={'i2c':3, 'clear':3,'onewire':1}
    for name,window in segments.items():
        window['words']=window['last']-window['first']+1
        window['open_drain']=masks.get(name,0)
        window['input_filter']=0
    manifest={'clock_hz':50000000,'capacity_words':256,'word_bits':16,'loaded_words':len(words),
              'crc16_ccitt_false':f'{image_crc(words):04X}',
              'sha256_msb_first_words':hashlib.sha256(b''.join(w.to_bytes(2,'big') for w in words)).hexdigest(),
              'windows':segments}
    return words,manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path);p.add_argument('--verify',action='store_true')
    a=p.parse_args();words,manifest=build()
    files={'showcase.hex':''.join(f'{w:04x}\n' for w in words),'windows.json':json.dumps(manifest,indent=2)+'\n'}
    if a.verify:
        for name,expected in files.items():
            if (a.directory/name).read_text()!=expected:p.exit(1,f'{name} differs from current program sources\n')
    else:
        a.directory.mkdir(parents=True,exist_ok=True)
        for name,s in files.items():(a.directory/name).write_text(s)
    print(f"{len(words)}/256 words, seven windows, CRC {manifest['crc16_ccitt_false']}, SHA-256 {manifest['sha256_msb_first_words']}")


if __name__=='__main__':main()
