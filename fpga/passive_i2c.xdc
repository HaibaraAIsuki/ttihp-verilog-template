# Input-only. No PULLUP, PULLDOWN, or output driver is instantiated.
set_property PACKAGE_PIN U18 [get_ports clk]
set_property IOSTANDARD LVCMOS33 [get_ports clk]
create_clock -period 20.0 [get_ports clk]
set_property PACKAGE_PIN T10 [get_ports pcb_scl]
set_property IOSTANDARD LVCMOS33 [get_ports pcb_scl]
set_property PACKAGE_PIN R14 [get_ports pcb_sda]
set_property IOSTANDARD LVCMOS33 [get_ports pcb_sda]
