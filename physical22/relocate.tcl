source [file join [file dirname $::env(SAVE_ODB)] patch.tcl]
set block [ord::get_db_block]
set repair {}
set n 0
foreach {name kind oldx oldy x y orient} $relocations {
    set inst [$block findInst $name]
    if {$inst eq "NULL"} {error "missing placement anchor $name"}
    if {[[$inst getMaster] getName] ne $kind || [$inst getLocation] ne "$oldx $oldy"} {error "identity mismatch $name"}
    foreach term [$inst getITerms] {
        if {[$term getSigType] in {POWER GROUND}} {continue}
        set net [$term getNet]
        if {$net eq "NULL"} {continue}
        if {[$net getSigType] ne "SIGNAL"} {error "non-signal $name [$net getName]"}
        dict set repair [$net getId] $net
    }
    incr n
}
puts "ECO $n cells and [dict size $repair] signal nets"
global_route -start_incremental
dict for {id net} $repair {
    set wire [$net getWire]
    if {$wire ne "NULL"} {odb::dbWire_destroy $wire}
}
foreach {name kind oldx oldy x y orient} $relocations {
    place_inst -name $name -location [list $x $y] -orientation $orient -status PLACED
}
check_placement -verbose
global_route -end_incremental -congestion_iterations 80 -verbose
