"""Real serial host frames + TT wrapper + ROM firmware + independent sensor."""
import argparse
from pathlib import Path
import random
from tools.onewire import read_rom
from verification.onewire_peer import Device, ref_crc
from verification.top_sim import Top


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,default=Path('runs/verification/top/top.so'))
    args=p.parse_args()
    prefix=bytes.fromhex('28 aa 55 33 cc 01 80')
    rom=prefix+bytes([ref_crc(prefix)])
    for case,half in [('valid',4),('valid',39),('bad_crc',12),('absent',11),('deadline',4)]:
        sensor=rom if case!='bad_crc' else prefix+bytes([rom[-1]^1])
        peer=Device(sensor,random.Random(0x18b20),behavior=case)
        top=Top(args.library,peer,half)
        try:
            try: value=read_rom(top.host,1 if case=='deadline' else 120000)
            except ValueError as exc:
                assert case=='bad_crc' and 'CRC' in str(exc)
            except TimeoutError:
                assert case=='deadline' and top.host.status()==0xa4
            except RuntimeError as exc:
                assert case=='absent' and 'fault' in str(exc)
            else:
                assert case=='valid' and value==rom
            print('PASS',case,'serial half',half,'engine clocks',top.time,
                  'master low pulses',peer.edge,'ROM',rom.hex())
        finally: top.close()


if __name__=='__main__':main()
