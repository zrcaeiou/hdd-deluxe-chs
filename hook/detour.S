    .text
    .globl _detour
_detour:
    pushal
    leal 32(%esp), %eax
    pushl %eax
    call _on_create
    addl $4, %esp
    popal
    jmp *_g_tramp

    .globl _detour_sp
_detour_sp:
    pushal
    leal 32(%esp), %eax
    pushl %eax
    call _on_setpos
    addl $4, %esp
    popal
    jmp *_g_tramp_sp

    /* C_wide_text::GetExtent replacement: __thiscall, callee pops 4 args */
    .globl _detour_ge
_detour_ge:
    pushal
    leal 32(%esp), %eax
    pushl %eax
    call _on_getextent
    addl $4, %esp
    popal
    ret $0x10
