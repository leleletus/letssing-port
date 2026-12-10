"""Busca llamadas virtuales IL2CPP (blr tras cargar vtable[off]) cerca de una carga de una ranura GOT concreta.

En IL2CPP (metadata v31) la vtable empieza en klass+0x138 y cada entrada mide 16 bytes (methodPtr, MethodInfo*),
así que la ranura N se lee con `ldp x9, x1, [x8, #0x138+16*N]` o `ldr x9, [x8, #...]`.
Este script encuentra todas las cargas de esa vtable y se queda con las que tienen, en las `ventana` instrucciones
previas, un `adrp` a la página de la ranura GOT + `ldr` con su desplazamiento (p. ej. MicrophoneManager_TypeInfo).

Uso: python3 vcall_scan.py <il2cpp_work> 0xVTABLE_OFF 0xGOT_SLOT_ADDR [ventana=40]
"""
import bisect, json, sys
import numpy as np

W = sys.argv[1]
voff = int(sys.argv[2], 16)
slot = int(sys.argv[3], 16)
win = int(sys.argv[4]) if len(sys.argv) > 4 else 40
names = {int(k): v for k, v in json.load(open(W + '/names.json')).items()}
starts = sorted(names)
text_end = 0x061b4000
words = np.fromfile(W + '/main.raw', dtype='<u4', count=(0x100 + text_end) // 4)[0x100 // 4:]

# ldp x9, xT2, [x8, #voff]  (64 bits, offset con signo, imm7 = voff/8)
ldp_mask, ldp_val = 0xFFFF83FF, 0xA9400000 | ((voff // 8) << 15) | (8 << 5) | 9
# ldr x9, [x8, #voff]       (64 bits, imm12 = voff/8)
ldr_val = 0xF9400000 | ((voff // 8) << 10) | (8 << 5) | 9
hits = np.nonzero(((words & ldp_mask) == ldp_val) | (words == ldr_val))[0]

page, lo = slot & ~0xfff, slot & 0xfff
for h in hits:
    found = False
    for k in range(max(0, h - win), h):
        w = int(words[k])
        if (w & 0xFFC00000) == 0xF9400000 and ((w >> 10) & 0xfff) * 8 == lo:
            rn = (w >> 5) & 31
            # buscar el adrp de rn hacia atrás
            for j in range(k - 1, max(0, k - 200), -1):
                a = int(words[j])
                if (a & 0x9F000000) == 0x90000000 and (a & 31) == rn:
                    imm = ((a >> 29) & 3) | (((a >> 5) & 0x7FFFF) << 2)
                    if imm & (1 << 20):
                        imm -= 1 << 21
                    if ((j * 4) & ~0xfff) + (imm << 12) == page:
                        found = True
                    break
        if found:
            break
    if found:
        rva = int(h) * 4
        i = bisect.bisect_right(starts, rva) - 1
        print(f'{rva:#x}  in {names[starts[i]]} (+{rva - starts[i]:#x})')
