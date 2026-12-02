"""Known-word and validation tests. Plain standard-library unittest."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.assembler import assemble, AssemblyError, encode_v1, encode_v2
from tools import programs as fw
from tools.onewire import read_rom_source
from tools.jtag_idcode import idcode_source
from experiments.v2 import firmware as v2
from experiments.v3 import firmware as v3


ROOT = Path(__file__).resolve().parents[1]


class AssemblerTests(unittest.TestCase):
    def test_instruction_words(self):
        source = """
            top: END # code and comments
            delay 1
            DELAY 4096
            DRIVE 10, 6, 14
            WAIT 2,1,512
            SAMPLE 1,LSB
            TXBIT 3,msb
            COUNT 255
            LOOP top
            EXPECT 2,1
            JUMP 1
            TXIMM 0x93
            TXRELOAD
            CALL 2
            RET
        """
        self.assertEqual(assemble(source), [0,0x1000,0x1fff,0x2a6e,0x3bff,0x4001,
                                           0x5007,0x60ff,0x7000,0x8006,0x9001,
                                           0xa093,0xa100,0xb002,0xc000])
        self.assertEqual(v2.assemble("target: BRPIN 3,1,target\nFAIL"),[0xde00,0xe000])

    def test_numeric_boundaries(self):
        for source in ["", "# empty", "END\n"*65, "a: END\na: END", "bad-label: END",
                       "WAIT 4,0,2", "WAIT 1,2,2", "WAIT 1,0,0", "WAIT 1,0,513",
                       "NOTHING", "DELAY 0", "DELAY 4097", "DRIVE 16,0,0",
                       "TXBIT 4,MSB", "SAMPLE 1,down", "COUNT 0", "COUNT 256",
                       "LOOP missing", "JUMP -1", "JUMP 1", "TXIMM 256", "END 1",
                       "TXRELOAD 0", "RET 1", "JUMP end\nend:", "RXPUT 0",
                       "TXGET 2048", "TXGET", "FAIL 1"]:
            with self.subTest(source=source):
                with self.assertRaises(AssemblyError):
                    assemble(source)
        self.assertEqual(assemble("JUMP end\n"+"END\n"*62+"end: END")[0],0x903f)
        for source in ["BRPIN 4,1,0","BRPIN 0,2,0","BRPIN 0,1,2","BRPIN",
                       "FAIL 0"]:
            with self.assertRaises(AssemblyError):
                v2.assemble(source)

    def test_revisions_and_address_limit(self):
        v3_source = "BRPIN 0,1,0\nTXGET 1\nRXPUT 2047\nTXGET FOREVER\nRXPUT forever\nFAIL"
        self.assertEqual(assemble(v3_source),[0xd200,0xf000,0xfffe,0xf7ff,0xffff,0xe000])
        with self.assertRaises(AssemblyError): assemble("BRPIN 0,1,0",encoder=encode_v1)
        with self.assertRaises(AssemblyError): assemble("FAIL",encoder=encode_v1)
        with self.assertRaises(AssemblyError): assemble("TXGET FOREVER",encoder=encode_v2)
        self.assertEqual(len(assemble("END\n"*65,limit=128)),65)
        with self.assertRaises(AssemblyError):
            assemble("JUMP distant\n"+"END\n"*63+"distant: END",limit=128)
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"future.ppe"; src.write_text("TXGET FOREVER")
            rejected=subprocess.run([sys.executable,"-B","-m","tools.assembler",src,"--isa","v2"],
                                    cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(rejected.returncode,1)
            self.assertIn("line 1",rejected.stderr)

    def test_bundled_images_match_generators(self):
        baseline = {'uart_rx':fw.uart_rx_source(),'uart_tx':fw.uart_tx_source(),
                    'spi':fw.spi_source(),'i2c_read':fw.i2c_source(True),
                    'i2c_write':fw.i2c_source(),'jtag':fw.jtag_source(),'pulse_rx':fw.pulse_rx_source(),
                    'uart_rx_rearm':v2.uart_rearm_source(),'uart_tx_stream':v3.uart_tx(434),
                    'uart_rx_stream':v3.uart_rx(434), 'onewire_read_rom':read_rom_source(),
                    'jtag_idcode':idcode_source()}
        experimental = {'uart_rx_rearm':v2.uart_rearm_source(),'i2c_read':v2.i2c_checked_source(True),
                        'i2c_write':v2.i2c_checked_source(),'spi_target':v2.spi_target_source(),
                        'i2c_target_read':v2.i2c_target_source(read=True),
                        'i2c_target_write':v2.i2c_target_source()}
        for folder, images, asm in [('programs',baseline,assemble),('experiments/v2/programs',experimental,v2.assemble)]:
            for name, source in images.items():
                actual = (ROOT/folder/(name+'.ppe')).read_text()
                self.assertEqual(source,actual,name)
                self.assertLessEqual(len(asm(source)),64)

    def test_cli_little_endian(self):
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory)/'sample.ppe'
            packed = Path(directory)/'sample.bin'
            src.write_text('TXIMM 0xab\nEND')
            result = subprocess.run([sys.executable,'-B','-m','tools.assembler',src],
                        cwd=ROOT,check=True,capture_output=True,text=True)
            self.assertEqual(result.stdout,'a0ab\n0000\n')
            subprocess.run([sys.executable,'-B','-m','tools.assembler',src,'-o',packed,'--format','bin'],
                           cwd=ROOT,check=True)
            self.assertEqual(packed.read_bytes(),bytes([0xab,0xa0,0,0]))


if __name__ == '__main__':
    unittest.main()
