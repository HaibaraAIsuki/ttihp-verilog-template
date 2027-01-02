# SPDX-License-Identifier: Apache-2.0
# Read-only timing of all external data and control ports for one duty and corner.
if {![check_setup -verbose]} {error "check_setup failed"}
foreach p [get_ports *] {
    set id [get_property $p full_name]
    if {$id eq "clk"} { continue }
    set dir [get_property $p direction]
    switch $dir {
        input {set point -from}
        output {set point -to}
        default {error "Unexpected port direction $dir"}
    }
    foreach how {min max} {
        set paths [find_timing_paths -path_delay $how -group_path_count 1 -endpoint_path_count 1 -sort_by_slack $point $p]
        if {![llength $paths]} {
            puts "PORT $id $dir $how none - -"
        } else {
            set path [lindex $paths 0]
            puts "PORT $id $dir $how [get_property $path slack] [get_property [get_property $path startpoint] full_name] [get_property [get_property $path endpoint] full_name]"
        }
    }
}
# Quantify data and hold margin on the private links of the PPE and reset synchronizers.
if {![check_setup -verbose]} {error "check_setup failed"}
foreach {first second} $pairs {
    foreach how {max min} {
        set end_port [get_pins ${second}/D]
        set paths [find_timing_paths -path_delay $how -group_path_count 1 -endpoint_path_count 1 -to $end_port -sort_by_slack]
        if {[llength $paths] != 1} {error "Unexpected path count at $second"}
        set path [lindex $paths 0]
        set a [get_property [get_property $path startpoint] full_name]
        set b [get_property [get_property $path endpoint] full_name]
        if {$a ne "${first}/Q" || $b ne "${second}/D"} {error "Wrong first or second stage $a $b"}
        puts "SYNC $first $second $how [get_property $path slack]"
        report_checks -to $end_port -sort_by_slack -path_delay $how -fields {net cap slew fanout} -format full_clock_expanded
    }
}
if {![check_setup -verbose]} {error "check_setup failed"}
if {[llength [get_clocks *]] != 1} {error "Unexpected number of clocks"}
set endpoint_count 0
foreach terminal {CLK A_CLK} {
    foreach p [get_pins */$terminal] {
        if {![get_property $p is_clock]} {error "Unexpected non-clock sink"}
        puts "SINK [get_property $p full_name] [get_property $p arrival_min_rise] [get_property $p arrival_max_rise] [get_property $p arrival_min_fall] [get_property $p arrival_max_fall] [get_property $p slew_max_rise] [get_property $p slew_max_fall]"
        incr endpoint_count
    }
}
if {$endpoint_count!=$expected_count} {error "Incomplete clock endpoints ($endpoint_count)"}
report_clock_latency -digits 9
report_clock_skew -setup -digits 9
report_clock_skew -hold -digits 9
puts "DUTY COMPLETE"
