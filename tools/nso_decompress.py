"""Descomprime un NSO (LZ4 por segmento) al mismo formato que hactool --uncompressed (cabecera 0x100 + memoria).
Uso: python nso_decompress.py in.nso out.raw"""
import struct, sys, lz4.block
d = open(sys.argv[1], 'rb').read()
flags = struct.unpack('<I', d[0xc:0x10])[0]
segs = []
for i in range(3):
    foff, moff, size = struct.unpack('<III', d[0x10 + i * 0x10:0x1c + i * 0x10])
    csize = struct.unpack('<I', d[0x60 + i * 4:0x64 + i * 4])[0]
    raw = d[foff:foff + csize]
    data = lz4.block.decompress(raw, uncompressed_size=size) if flags & (1 << i) else raw
    segs.append((moff, data))
end = max(m + len(x) for m, x in segs)
mem = bytearray(end)
for m, x in segs: mem[m:m + len(x)] = x
open(sys.argv[2], 'wb').write(bytes(d[:0x100]) + bytes(mem))
print('ok', hex(end))
