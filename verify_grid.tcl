source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_db $::env(CURRENT_ODB)
foreach net {VPWR VGND} {
    set path [file join $::env(STEP_DIR) $net-grid-errors.rpt]
    close [open $path w]
    check_power_grid -net $net -error_file $path
}
