# SPDX-License-Identifier: Apache-2.0
# LibreLane dev8 selects corner_name before sourcing this file. OpenSTA
# requires the same scene explicitly for a multi-scene power report.
if {[namespace exists ::ord] && [dict size [lln::get_corner_dict]] > 1} {
    set ::ppe_power_scene $corner_name
    rename ::report_power ::ppe_original_report_power
    proc ::report_power {args} {
        if {![llength $args]} {
            puts "PPE power report scene $::ppe_power_scene"
            return [::ppe_original_report_power -scene $::ppe_power_scene]
        }
        return [::ppe_original_report_power {*}$args]
    }
}
