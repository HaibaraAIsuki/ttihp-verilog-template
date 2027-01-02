# V10 public-pin regressions exercise all four B601-capable engines.
# Makefile
# See https://docs.cocotb.org/en/stable/quickstart.html for more info

# defaults
SIM ?= icarus
FST ?= -fst # Use more efficient FST format
TOPLEVEL_LANG ?= verilog
SRC_DIR = $(CURDIR)/../src
PROJECT_SOURCES = tt_um_haibara_ppe1_cplus.v ppe_engine.v ppe_sample_filter.v sram_bb.v bb10.v bb9.v picorv32.v owned.v stream.v router.v mac.v
ifneq ($(GATES),yes)

COMPILE_ARGS += -DSIM -DPPE_PORTABLE_RAM
SIM_BUILD				= sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))

else

# Gate level simulation:
SIM_BUILD				= sim_build/gl
COMPILE_ARGS    += -DGL_TEST
COMPILE_ARGS    += -DFUNCTIONAL
COMPILE_ARGS    += -DSIM
# Cell models for the PDK in $(PDK) (ihp-sg13cmos5l or ihp-sg13g2), e.g. sg13cmos5l_stdcell.v
PDK ?= ihp-sg13cmos5l
PDK_CELL_PREFIX = $(patsubst ihp-%,%,$(PDK))
PDK_LIBS_REF = $(PDK_ROOT)/$(PDK)/libs.ref
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_io/verilog/$(PDK_CELL_PREFIX)_io.v
# Newer PDK versions ship the UDP (user-defined primitive) models in a separate file
VERILOG_SOURCES += $(wildcard $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_udp.v)
VERILOG_SOURCES += $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_stdcell/verilog/$(PDK_CELL_PREFIX)_stdcell.v

SRAM_DIR = $(PDK_LIBS_REF)/$(PDK_CELL_PREFIX)_sram/verilog
SRAM_KINDS = core_behavioral 256x16_c2 512x32_c2 1024x32_c2
VERILOG_SOURCES += $(foreach kind,$(SRAM_KINDS),$(SRAM_DIR)/RM_IHPSG13_1P_$(kind)_bm_bist.v)

# this gets copied in by the GDS action workflow
VERILOG_SOURCES += $(CURDIR)/gate_level_netlist.v

endif

# Allow sharing configuration between design and testbench via `include`:
COMPILE_ARGS 		+= -I$(SRC_DIR)

# Include the testbench sources:
VERILOG_SOURCES += $(CURDIR)/tb.v
TOPLEVEL = tb

# List test modules to run, separated by commas and without the .py suffix:
COCOTB_TEST_MODULES = test,b601

# include cocotb's make rules to take care of the simulator setup
include $(shell cocotb-config --makefiles)/Makefile.sim

# Optional fixture check. Normal RTL and gate runs use the committed image.
.PHONY: check-b601-image
check-b601-image:
	mkdir -p build
	riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -msmall-data-limit=0 -T ../sdk/rv.ld ../sdk/crt.S b601.c -o build/b601.elf
	riscv64-unknown-elf-objcopy -O binary build/b601.elf build/b601.bin
	python3 -c 'from pathlib import Path; assert Path("build/b601.bin").read_bytes() == bytes.fromhex(Path("b601.code").read_text())'

.PHONY: check-v10-images
check-v10-images: check-b601-image
	python3 -IB ../programs/v10/build.py build/v10
	python3 -c 'from pathlib import Path; assert Path("build/v10/unrolled/host.bin").read_bytes() == bytes.fromhex(Path("quad.code").read_text())'
	python3 -c 'from pathlib import Path; assert Path("build/v10/fast/host.bin").read_bytes() == bytes.fromhex(Path("fast.code").read_text())'
