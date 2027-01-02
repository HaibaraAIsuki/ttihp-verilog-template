# SPDX-License-Identifier: Apache-2.0
"""Validate the Icarus VCD clock declaration before read_vcd."""


def check_header(stream):
    # VCD identifiers are arbitrary. The timing probe puts thousands of
    # internal connections before the top clock in Icarus' name order.
    rate = False
    scopes = []
    clocks = []
    for raw in stream:
        line = raw.strip()
        if line == b'$timescale':
            assert not rate and stream.readline().strip() == b'1ps'
            assert stream.readline().strip() == b'$end'
            rate = True
        if line.startswith(b'$scope '):
            if len(scopes) == 2:
                break
            scopes.append(line)
        if line.startswith(b'$var ') and line.split()[4] == b'clk':
            assert len(scopes) == 2
            tag, kind, width, label, pin, end = line.split()
            assert (tag, kind, width, pin, end) == (b'$var', b'wire', b'1', b'clk', b'$end')
            clocks.append(label)
        assert not line.startswith((b'$upscope', b'$enddefinitions'))
    else:
        raise ValueError('Incomplete VCD header')
    assert rate and scopes == [b'$scope module pin_screen $end', b'$scope module chip $end']
    assert len(clocks) == 1 and clocks[0]
