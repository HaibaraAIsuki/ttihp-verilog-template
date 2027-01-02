set sta_report_default_digits 9
set clk [lindex [all_clocks] 0]
if {[llength [all_clocks]]!=1 || [get_property $clk is_generated] || ![get_property $clk is_propagated] || [llength [all_registers -level_sensitive]]!=0} {error "Expected exactly one propagated clock and no latches"}
report_clock_properties [all_clocks]
if {![check_setup -verbose]} {error "check_setup failed"}
report_parasitic_annotation -report_unannotated
foreach edge {rise fall} {
 foreach p [all_registers -${edge}_clock [all_clocks] -clock_pins] {
  puts "SINK $edge [get_property $p full_name] [get_property $p slew_min_rise] [get_property $p slew_min_fall] [get_property $p slew_max_rise] [get_property $p slew_max_fall]"
 }
}
puts "SINKS [llength [all_registers -clock_pins]]"
foreach mode {min max} {
 foreach pair {all rr rf fr ff} {
  set args {}
  if {$pair ne "all"} {
    set src [expr {[string index $pair 0] eq "r" ? "rise" : "fall"}]
    set dst [expr {[string index $pair 1] eq "r" ? "rise" : "fall"}]
    set args [list -${src}_from [all_clocks] -${dst}_to [all_clocks]]
  }
  set paths [find_timing_paths -path_delay $mode -group_path_count 99999 -endpoint_path_count 1 -sort_by_slack {*}$args]
  puts "SIZE $mode $pair [llength $paths]"
  foreach p $paths {
    puts "PATH $mode $pair [get_property $p slack] [get_property [get_property $p startpoint] full_name] [get_property [get_property $p endpoint] full_name]"
  }
 }
 report_checks -path_delay $mode -sort_by_slack -fields {slew cap input net fanout} -format full_clock_expanded -group_path_count 1
}
report_checks -path_delay max -to [all_outputs] -sort_by_slack -group_path_count 24 -endpoint_path_count 1 -fields {slew cap input net fanout} -format full
puts "START PULSE"
report_check_types -min_pulse_width -max_count 99999 -format end -digits 9 -no_line_splits
puts "START PERIOD"
report_check_types -min_period -max_count 99999 -format end -digits 9 -no_line_splits
puts "START ELECTRICAL"
report_check_types -max_slew -max_capacitance -max_fanout -format end -digits 9 -no_line_splits
puts "DUTY COMPLETE"
