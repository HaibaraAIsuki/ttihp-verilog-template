# SPDX-License-Identifier: Apache-2.0
"""Programs for the unchanged PPE-1 V6 ISA, at a 50 MHz engine clock."""
from tools.resident import link
from tools.programs import delays


def ws_source():
    """One GRB pixel. DATA=G, push R then B before START. Lane 0 idle bias low."""
    out = ['DRIVE 1,0,1', delays(15000), 'CALL octet', 'TXGET 1', 'CALL octet',
           'TXGET 1', 'CALL octet', delays(15000), 'END', 'octet:']
    for i in range(8):
        # A short high prefix, then the next TX bit extends it only for a one.
        # The last low interval includes RET, TXGET and CALL at byte boundaries.
        period = 62 + i % 2
        out += ['DRIVE 1,1,1', 'DELAY 15', 'TXBIT 0,MSB', 'DELAY 14',
                'DRIVE 1,0,1', delays(period - 32 - (3 if i == 7 else 0))]
    return '\n'.join(out + ['RET']) + '\n'


def mdio_source(phy, reg, read):
    """MDC lane 0, MDIO lane 1 open drain. One preambled Clause 22 frame."""
    if not (0 <= phy < 32 and 0 <= reg < 32):
        raise ValueError('five-bit address required')
    out = ['DRIVE 3,2,3', 'DELAY 20', 'EXPECT 1,1',
           'COUNT 32', 'ones:', 'CALL bitclock', 'LOOP ones']
    header = '01' + ('10' if read else '01') + f'{phy:05b}{reg:05b}'
    for bit in header + ('' if read else '10'):
        out += [f'DRIVE 2,{2*int(bit)},2', 'CALL bitclock']
    if read:
        out += ['DRIVE 2,0,0', 'CALL bitclock', 'CALL turnaround']
        for _ in range(2):
            out += ['CALL sample'] * 8 + ['RXPUT 1']
    else:
        # DATA supplies the high byte, TX FIFO the low byte.
        out += ['TXBIT 1,MSB', 'CALL bitclock'] * 8 + ['TXGET 1']
        out += ['TXBIT 1,MSB', 'CALL bitclock'] * 8
    out += ['DRIVE 2,0,0', 'CALL bitclock', 'EXPECT 1,1', 'END']
    for name, observe in [('bitclock', 'DELAY 1'), ('turnaround', 'EXPECT 1,0'), ('sample', 'SAMPLE 1,MSB')]:
        if not read and name != 'bitclock':
            continue
        # Observe two clocks after a rising MDC edge to account for the synchronizer.
        out += [name + ':', 'DELAY 22', 'DRIVE 1,1,1', 'DELAY 1', observe,
                'DELAY 22', 'DRIVE 1,0,1', 'RET']
    return '\n'.join(out) + '\n'


def ws_image():
    return link([('ws', ws_source())])[0]


def mdio_image(phy, reg, read):
    return link([('mdio', mdio_source(phy, reg, read))])[0]
