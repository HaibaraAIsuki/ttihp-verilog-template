"""Software-only contract tests independent of RTL and USB / chip availability."""
import binascii
import itertools
import random
import unittest
from tools.assembler import AssemblyError
from tools.host import image_crc, frame_levels
from tools.resident import link


class LinkingAndTransport(unittest.TestCase):
    def test_full_address_space_and_relocation(self):
        sources=[("padding","END\n"*248),("entry","top: BRPIN 3,1,finish\nCALL sub\nCOUNT 2\nLOOP top\nJUMP finish\nsub: RET\nCHECKPOINT\nfinish: END")]
        w, seg=link(sources)
        self.assertEqual(len(w),256)
        self.assertEqual(seg["entry"],dict(first=248,last=255))
        self.assertEqual(w[248:],[0xdeff,0xb0fd,0x6002,0x70f8,0x90ff,0xc000,0xe001,0])
        for bad in [[],[("x","END"),("x","END")],[("a","CALL 1"),("b","END")],[("x","END\n"*257)],[("x","JUMP after\nEND\nafter:")]]:
            with self.assertRaises(AssemblyError): link(bad)

    def test_forward_version_and_backwards_compatibility(self):
        words, windows = link([("echo", "TXFROMRX\nEND")], isa="v6")
        self.assertEqual(words, [0xa101, 0])
        self.assertEqual(windows, {"echo": {"first": 0, "last": 1}})
        for isa, program in [("v5", "TXFROMRX"), ("v6", "TXFROMRX 0"), ("v7", "END")]:
            with self.assertRaises(AssemblyError):
                link([("program", program)], isa=isa)
        program = [("legacy", "COUNT 2\nLOOP 0\nEND")]
        self.assertEqual(link(program), link(program, isa="v5"))

    def test_crc_single_bit_errors_and_byte_order(self):
        rng=random.Random(0x29b1)
        # Verify every single-bit perturbation of this complete 256-word image.
        words=[rng.randrange(65536) for _ in range(256)]
        raw=b"".join(w.to_bytes(2,"big") for w in words)
        reference=binascii.crc_hqx(raw,0xffff)
        self.assertEqual(image_crc(words),reference)
        for i,k in itertools.product(range(256),range(16)):
            changed=bytearray(raw)
            changed[i*2+int(k<8)] ^= 1<<(k%8)
            self.assertNotEqual(binascii.crc_hqx(changed,0xffff),reference)
        self.assertEqual(binascii.crc_hqx(b"123456789",0xffff),0x29b1)

    def test_host_frame_all_opcodes_and_pages(self):
        rng=random.Random(39401)
        for opcode,page in itertools.product(range(16),range(4)):
            payload=rng.randrange(65536)
            seq=list(frame_levels(opcode,payload,page))
            self.assertEqual(len(seq),52)
            self.assertTrue(seq[0]&1 and seq[-1]&1)
            self.assertTrue(all((v>>3)==page for v in seq))
            sampled=[]
            for a,b in zip(seq,seq[1:]):
                if not (a&2) and b&2:
                    self.assertEqual(a&4,b&4)
                    self.assertFalse(b&1)
                    sampled.append((b>>2)&1)
            self.assertEqual(sampled,[int(b) for b in f"{opcode<<16|payload:024b}"])


if __name__=="__main__": unittest.main()
