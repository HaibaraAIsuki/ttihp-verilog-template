from pathlib import Path
import sys
pico=(Path(sys.argv[1])/'src/picorv32.v').read_text()
assert pico.count('`ifdef FORMAL')==2
pico=pico.replace('`ifdef FORMAL','`ifdef OMIT_UPSTREAM_CHECKER')
pico=pico.replace('endmodule','`include "history.vh"\nendmodule',1)
Path('cpu.v').write_text(pico)
