# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import sys
src = Path(sys.argv[1]) / 'src'
raw = (src/'picorv32.v').read_text()
assert 'picorv32 #(.ENABLE_COUNTERS(0),.ENABLE_COUNTERS64(0)) cpu(' in (src/'owned.v').read_text()
port = 'input clk, resetn,'
raw = raw.replace(port, port + '''
    // Formal observers only. No extra assignments to CPU state.
    input [4:0] probe_s1,probe_s2,probe_jump,probe_watch,
    output [31:0] observed_s1,observed_s2,observed_jump,observed_watch,
''',1)
end = raw.index('endmodule')
raw = raw[:end] + '''
    assign observed_s1=probe_s1 ? cpuregs[probe_s1] : 0;
    assign observed_s2=probe_s2 ? cpuregs[probe_s2] : 0;
    assign observed_jump=cpuregs[probe_jump];
    assign observed_watch=probe_watch ? cpuregs[probe_watch] : 0;
''' + raw[end:]
Path('observed.v').write_text(raw)
# Count each opcode class exactly once, plus each branch outcome and corner.
goals={}
for label,code in [('LUI',0x37),('AUIPC',0x17),('JAL',0x6f),('JALR',0x67)]:
    goals[label]=f"opc==7'h{code:x}"
for label,code in [('BEQ',0),('BNE',1),('BLT',4),('BGE',5),('BLTU',6),('BGEU',7)]:
    goals[label+'_taken']=f'is_branch && f=={code} && take'
    goals[label+'_fallthrough']=f'is_branch && f=={code} && !take'
for label,code in [('LB',0),('LH',1),('LW',2),('LBU',4),('LHU',5)]:
    goals[label]=f'is_load && f=={code}'
for label,code in [('SB',0),('SH',1),('SW',2)]:
    goals[label]=f'is_store && f=={code}'
for f,label in enumerate(('ADD','SLL','SLT','SLTU','XOR','SRL','OR','AND')):
    goals[label]=f'is_reg && f=={f} && hi==0'
    goals['SLTIU' if label=='SLTU' else label+'I']=f'is_imm && f=={f}'+(' && hi==0' if f==5 else '')
goals.update(SUB='is_reg && f==0 && hi==32', SRA='is_reg && f==5 && hi==32',
             SRAI='is_imm && f==5 && hi==32', FENCE='is_fence', ECALL='is_sys && !op[20]',
             EBREAK='is_sys && op[20]', SHIFT31='is_reg && f==5 && hi==32 && b[4:0]==31 && a[31]',
             ALIAS='is_reg && s1==s2 && s2==dst && dst==watch && dst!=0 && observed!=old',
             X0='is_load && dst==0 && watch==0', ADDRESS_WRAP='pc==32\'hfffffffc && npc==0 && is_upper',
             BYTE3='is_store && f==0 && ea[1:0]==3')
assert len(goals)==51
Path('goals.vh').write_text(''.join(f'    {name}: cover(target && live && !completed && ({cond}));\n' for name,cond in goals.items()))
import binascii
# Four word-store and four halfword-store offsets. Each boot is independent.
with Path('images.hex').open('w') as fw:
    for width in [2,1]:
        for lane in range(4):
            store=(2<<20)|(1<<15)|(width<<12)|(lane<<7)|0x23
            image=b''.join(x.to_bytes(4,'big') for x in [0x10b7,0xa023,0x05500113,store,0x6f]).ljust(4096,b'\xa5')
            crc=binascii.crc_hqx(image,0xffff)
            fw.writelines(f'8{x}\n' for x in image.hex())
            fw.writelines(f'9{x}\n' for x in f'{crc:04x}')
pico=(src/'picorv32.v').read_text()
# Turn off optional checker and fairness restrictions in upstream source.
assert pico.count('`ifdef FORMAL')==2
pico=pico.replace('`ifdef FORMAL','`ifdef OMIT_UPSTREAM_CHECKER')
pico=pico.replace('endmodule','`include "invariants.vh"\nendmodule',1)
Path('invariants.v').write_text(pico)
