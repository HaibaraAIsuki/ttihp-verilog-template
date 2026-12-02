# SPDX-License-Identifier: Apache-2.0
"""Optional V6 A101 byte move. Earlier legal images keep their encodings."""
from pathlib import Path
import argparse
from tools.assembler import AssemblyError, assemble
from tools.resident import encode_v4
from tools.programs import bit_period, delays, i2c_source


def encode(op,args,labels,length):
    if op=='TXFROMRX':
        if args: raise AssemblyError('TXFROMRX takes no operands')
        return 0xa101
    return encode_v4(op,args,labels,length)


def assemble_forward(source):
    return assemble(source,encoder=encode,limit=256)


def send_received(lane,baud=115200):
    """TXFROMRX followed by a complete 8N1 frame with no host payload operation."""
    period=bit_period(baud); m=1<<lane
    return f"""# Send the last complete received byte on a separate GPIO.
TXFROMRX
COUNT 8
DRIVE {m}, 0, {m}
{delays(period-1)}
serial_bit:
TXBIT {lane}, LSB
{delays(period-2)}
LOOP serial_bit
DRIVE {m}, {m}, {m}
{delays(period-1)}
DRIVE {m}, {m}, 0
END
"""


def echo_source(baud=115200):
    bit=bit_period(baud)
    return f"""# One autonomous UART echo. Wait up to 512 observations to acquire START.
# RX lane 1 and TX lane 0. Bias idle high. One transaction per host START.
DRIVE 1, 1, 0
DRIVE 1, 1, 1
WAIT 1, 0, 512
{delays(bit//2-1)}
EXPECT 1, 0
COUNT 8
capture_bit:
{delays(bit-2)}
SAMPLE 1, LSB
LOOP capture_bit
{delays(bit-2)}
EXPECT 1, 1
"""+send_received(0,baud)


def sensor_source(khz=400, baud=115200):
    """Read a register from I2C, then report its returned value on UART lane 2."""
    base=i2c_source(read=True,khz=khz)
    return ('# SCL lane 0, SDA lane 1 (both open drain), UART TX on lane 2.\n'
            'DRIVE 4, 4, 0\nDRIVE 4, 4, 4\n'+
            base.replace('\nEND\n','\nJUMP report\n',1)+'\nreport:\n'+send_received(2,baud))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('--hex',type=Path)
    a=p.parse_args()
    try: image=''.join(f'{w:04x}\n' for w in assemble_forward(a.source.read_text()))
    except (OSError,AssemblyError) as e:p.exit(1,str(e)+'\n')
    if a.hex:a.hex.write_text(image)
    else: print(image,end='')
