"""Imports dinámicos (PLT/GOT) de un NSO descomprimido (hactool --uncompressed, cabecera 0x100).
Uso: python nso_imports.py main.raw [filtro]  -> 'GOT_mem  PLT_stub_mem  símbolo'"""
import struct, sys, re
data = open(sys.argv[1], 'rb').read(); flt = sys.argv[2] if len(sys.argv) > 2 else ''
B = 0x100
mem = lambda a, n: data[B + a:B + a + n]
q = lambda a: struct.unpack('<Q', mem(a, 8))[0]
mod0 = struct.unpack('<I', mem(4, 4))[0]
dyn = mod0 + struct.unpack('<i', mem(mod0 + 4, 4))[0]
d = {}
a = dyn
while True:
    tag, val = q(a), q(a + 8); a += 16
    if tag == 0: break
    d.setdefault(tag, val)
symtab, strtab, jmprel, pltsz = d[6], d[5], d.get(23), d.get(2, 0)
rela, relasz = d.get(7), d.get(8, 0)
def name(i):
    st = struct.unpack('<I', mem(symtab + 24 * i, 4))[0]
    s = mem(strtab + st, 512); return s[:s.index(0)].decode()
got = {}
for base, size in ((jmprel, pltsz), (rela, relasz)):
    if not base: continue
    for o in range(0, size, 24):
        off, info, add = struct.unpack('<QQq', mem(base + o, 24))
        sym = info >> 32
        if sym: got[off] = name(sym)
# stubs PLT: adrp x16, page; ldr x17,[x16,#off]; add x16..; br x17
text = struct.unpack('<I', mem(0, 0) or b'\0\0\0\0')[0] if False else None
hdr = data[:0x100]
tsz = struct.unpack('<I', hdr[0x18:0x1c])[0]
stubs = {}
for pc in range(0, tsz - 8, 4):
    w = struct.unpack('<I', mem(pc, 4))[0]
    if (w & 0x9F00001F) != 0x90000010: continue
    w2 = struct.unpack('<I', mem(pc + 4, 4))[0]
    if (w2 & 0xFFC003FF) != 0xF9400211: continue
    immlo, immhi = (w >> 29) & 3, (w >> 5) & 0x7FFFF
    imm = (immhi << 2 | immlo); imm = imm - (1 << 21) if imm & (1 << 20) else imm
    slot = (pc & ~0xFFF) + (imm << 12) + ((w2 >> 10) & 0xFFF) * 8
    if slot in got: stubs.setdefault(slot, pc)
for slot, n in sorted(got.items(), key=lambda x: x[1]):
    if re.search(flt, n):
        print(f'{slot:#x}  {stubs.get(slot, 0):#x}  {n}')
