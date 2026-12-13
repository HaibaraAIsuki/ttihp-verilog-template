ENTRY(_start)
MEMORY { RAM (rwx) : ORIGIN = 0, LENGTH = 4096 }
SECTIONS {
    .text : { KEEP(*(.init)) *(.text*) } > RAM
    .rodata : { *(.rodata*) *(.srodata*) } > RAM
    .data : { *(.data*) *(.sdata*) } > RAM
    .bss (NOLOAD) : { *(.bss*) *(.sbss*) *(COMMON) } > RAM
    /DISCARD/ : { *(.comment) *(.eh_frame*) *(.riscv.attributes) }
    ASSERT(SIZEOF(.bss) == 0, "Startup has no BSS clearing routine")
    ASSERT(. <= 3584, "Reserve two disjoint 256-byte stack regions")
}
