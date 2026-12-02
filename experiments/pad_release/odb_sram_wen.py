"""Strengthen only the non-inverting buffer which actually drives the SRAM WEN.

This deliberately fails when placement, synthesis, the cell library, macro or
signal topology no longer matches the measured case. No generated instance or
net names are hardcoded. No cell is inserted into the RTL or its FPGA model.
"""
import click
from reader import click_odb

MACRO = "RM_IHPSG13_1P_256x16_c2_bm_bist"
WEAK = "sg13cmos5l_buf_1"
STRONG = "sg13cmos5l_buf_2"


def require(test, msg):
    if not test:
        raise click.ClickException(msg)


def nets(inst):
    return {p.getMTerm().getName(): p.getNet().getName() if p.getNet() else None for p in inst.getITerms()}


@click.command()
@click.option("--timing-lib", type=click.Path(exists=True), required=True)
@click_odb
def upsize(reader, timing_lib):
    # OpenROAD updates its STA graph on a master swap. Its Liberty cells must
    # already exist, including in an ODB-only step where no library is preloaded.
    require("}" not in timing_lib and "{" not in timing_lib, "Unsupported braces in Liberty path")
    reader.design.evalTclString("read_liberty {" + timing_lib + "}")
    block = reader.block
    macros = [i for i in block.getInsts() if i.getMaster().getName() == MACRO]
    require(len(macros) == 1, f"Expected one {MACRO}, found {len(macros)}")
    wen = macros[0].findITerm("A_WEN")
    require(wen is not None and wen.getMTerm().getIoType() == "INPUT" and wen.getNet() is not None,
            "Unconnected or incorrect SRAM A_WEN")
    net = wen.getNet()
    drivers = [p for p in net.getITerms() if p.getMTerm().getIoType() == "OUTPUT"]
    require(len(drivers) == 1 and not list(net.getBTerms()), "Expected exactly one internal driver of SRAM A_WEN")
    driver = drivers[0].getInst()
    original = driver.getMaster().getName()
    require(original in (WEAK, STRONG) and drivers[0].getMTerm().getName() == "X",
            f"Unrecognized WEN driver {driver.getName()} ({original}). Inspect routing before applying a new rule")
    before = nets(driver)
    require(set(before) == {"A", "X", "VDD", "VSS"} and all(before.values()), f"Unexpected buffered nets: {before}")
    require(before["VDD"] == "VPWR" and before["VSS"] == "VGND" and before["X"] == net.getName(),
            f"Unexpected power or signal connection: {before}")
    if original == WEAK:
        target = block.getDataBase().findMaster(STRONG)
        require(target is not None, f"Missing standard cell {STRONG}")
        require(driver.swapMaster(target), "OpenDB rejected the WEN buffer replacement")
    require(driver.getMaster().getName() == STRONG and nets(driver) == before,
            "Buffer replacement changed pin connectivity")
    print(f"SIZE_WEN {macros[0].getName()}/A_WEN net={net.getName()} "
          f"driver={driver.getName()} {original} -> {STRONG} nets={before}")


if __name__ == "__main__":
    upsize()
