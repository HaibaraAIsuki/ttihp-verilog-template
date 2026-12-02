"""Exercise every 8-bit receive-to-transmit conversion in both shift orders."""

def forwarding(s):
    for direction in (0,1):
        tx_lane=2;rx_lane=1
        bits=lambda b: [(b>>(7-i if direction else i))&1 for i in range(8)]
        words=[w for _ in range(8) for w in (0x1001,0x4000|(direction<<2)|rx_lane)]
        words += [0xa055,0xa101]+[0x5000|(direction<<2)|tx_lane]*8+[0]
        for byte in range(256):
            s.load(words,od=0,data=byte^0xa5,start=False)
            s.tick(5,len(words))
            for bit in bits(byte):
                for _ in range(3): s.tick(pins=bit<<rx_lane)
            assert s.model.rx==byte
            s.tick()  # TXIMM preceding A101
            assert s.model.tx==0x55
            s.tick(8,byte^0xc3)  # lawful same-edge enqueue and forward
            assert s.model.tx==byte and s.model.rx==byte and s.model.txq==[byte^0xc3]
            for bit in bits(byte):
                s.tick()
                assert (s.model.out>>tx_lane)&1==bit and (s.model.oe>>tx_lane)&1
            s.tick()
            assert s.model.state=='done' and s.model.result==byte
    for illegal in (0xa102,0xa1ff,0xa200,0xafff):
        s.load([illegal,0]);s.run(1);assert s.model.state=='fault'
