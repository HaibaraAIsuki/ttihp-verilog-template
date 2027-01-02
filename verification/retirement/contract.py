# SPDX-License-Identifier: Apache-2.0
"""Generate direct RV32I decode checks from instruction classes."""
from pathlib import Path


def build(source,path):
    classes={
        'lui':"opc==7'h37", 'auipc':"opc==7'h17",'jal':"opc==7'h6f",'jalr':"opc==7'h67 && !f",
        'ecall_ebreak':'is_sys', 'fence':'is_fence'}
    for kind,labels in [('is_branch','beq bne _ _ blt bge bltu bgeu'),
                        ('is_store','sb sh sw'),('is_load','lb lh lw _ lbu lhu')]:
        for i,name in enumerate(labels.split()):
            if name!='_':
                classes[name]=f'{kind} && f=={i}'
    for i,name in enumerate('add sll slt sltu xor srl or and'.split()):
        classes[name]=f'is_reg && f=={i} && !hi'
        classes[name+'i' if name!='sltu' else 'sltiu']=f'is_imm && f=={i}'+(' && !hi' if i in (1,5) else '')
    classes.update(sub='is_reg && !f && hi==32',sra='is_reg && f==5 && hi==32',
                   srai='is_imm && f==5 && hi==32')
    spec=(source/'verification/v10/cpu/cpu.sv').read_text()
    start=spec.index('  wire [6:0] opc=')
    header=spec[start:spec.index('  wire writes=')]
    effect=spec[spec.index('  wire writes='):spec.index('  wire target=')]
    (path/'model.vh').write_text(header+'''  wire legal = is_imm || is_reg || is_branch || is_jump || is_load || is_store ||
               is_upper || is_sys || is_fence;
  wire [4:0] s1=op[19:15],s2=op[24:20],dst=op[11:7];
  wire is_j=opc==7'h6f;
''')
    (path/'effect.vh').write_text(effect)
    fixed=[
        'dbg_next && dbg_valid_insn && !dbg_rs1val_valid && !dbg_rs2val_valid',
        'rvfi_valid || (!rvfi_rd_addr && !rvfi_rd_wdata)',
        'dbg_insn_addr==pc && reg_pc==pc && dbg_insn_opcode==op',
        '!irq_state && !irq_active && !pcpi_valid && !dbg_irq_enter && !dbg_irq_call',
        '!decoder_trigger && !decoder_pseudo_trigger',
        '!trap && !mem_valid && !mem_state && !mem_ready',
        '!mem_do_rdata && !mem_do_wdata && !compressed_instr',
        '!latched_store && !latched_stalu && !latched_compr && !latched_is_lb && !latched_is_lh && !latched_is_lu',
        'decoded_rs1==s1 && decoded_rs2==s2 && latched_rd==dst && decoded_rd==dst',
        'dbg_insn_rs1==s1 && dbg_insn_rs2==s2',
        'cpu_state==(is_j ? cpu_state_fetch : cpu_state_ld_rs1)',
        'latched_branch==is_j && mem_do_rinst==is_j',
        "mem_do_prefetch==(!is_j && opc!=7'h67)",
        "reg_next_pc==pc+(is_j ? jimm : 32'd4)",
        '!instr_rdcycle && !instr_rdcycleh && !instr_rdinstr && !instr_rdinstrh',
        '!instr_getq && !instr_setq && !instr_retirq && !instr_maskirq && !instr_waitirq && !instr_timer',
        'is_beq_bne_blt_bge_bltu_bgeu==is_branch',
        'is_lui_auipc_jal==(is_upper || is_j)',
        'is_lb_lh_lw_lbu_lhu==is_load','is_sb_sh_sw==is_store',
        'is_alu_reg_imm==is_imm','is_alu_reg_reg==is_reg',
        'is_slli_srli_srai==(is_imm && (f==1 || f==5))',
        'is_sll_srl_sra==(is_reg && (f==1 || f==5))',
        "is_jalr_addi_slti_sltiu_xori_ori_andi==(opc==7'h67 || (is_imm && f!=1 && f!=5))",
        "!(is_load || is_imm || opc==7'h67) || decoded_imm==imm",
        '!is_upper || decoded_imm==upper','!is_store || decoded_imm==simm',
        '!is_branch || decoded_imm==bimm','!is_j || decoded_imm_j==jimm',
    ]
    fixed.extend(f'instr_{n}==({expr})' for n,expr in classes.items())
    (path/'contract.vh').write_text(''.join(f'            `BOUND({line});\n' for line in fixed))
