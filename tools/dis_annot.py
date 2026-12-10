"""Desensambla [ini,fin) de un NSO descomprimido (memoria = archivo-0x100) y anota cadenas apuntadas por adrp+add.
Uso: python dis_annot.py main.raw 0xINI 0xFIN"""
import sys, re, subprocess, os, tempfile
raw, a, b = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
d = open(raw, 'rb').read()
with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f:
    f.write(d[0x100 + a:0x100 + b]); tmp = f.name
out = subprocess.run(['llvm-objdump', '-D', '-b', 'binary', '--triple=aarch64', f'--adjust-vma={a:#x}', tmp],
                     capture_output=True, text=True).stdout
if not out.strip():
    elf = tmp + '.elf'; subprocess.run(['llvm-objcopy', '-I', 'binary', '-O', 'elf64-littleaarch64', tmp, elf])
    out = subprocess.run(['llvm-objdump', '-D', f'--adjust-vma={a:#x}', elf], capture_output=True, text=True).stdout
    os.unlink(elf)
os.unlink(tmp)
page = {}
def s_at(m):
    if not (0 <= m < len(d) - 0x100): return None
    s = d[0x100 + m:0x100 + m + 120]; s = s[:s.find(b'\0')] if b'\0' in s else s
    return s.decode('latin1') if len(s) >= 3 and all(32 <= c < 127 for c in s) else None
for line in out.splitlines():
    m = re.match(r'\s*([0-9a-f]+):\s+[0-9a-f]{8}\s+(.*)', line)
    if not m: continue
    pc, ins = int(m.group(1), 16), m.group(2); note = ''
    k = re.match(r'adrp\s+(x\d+), 0x([0-9a-f]+)', ins)
    if k: page[k.group(1)] = int(k.group(2), 16)
    k = re.match(r'(add|ldr\w*)\s+(x\d+|w\d+), \[?(x\d+), #0x([0-9a-f]+)', ins)
    if k and k.group(3) in page:
        s = s_at(page[k.group(3)] + int(k.group(4), 16))
        if s: note = f'   ; "{s}"'
    print(f'{pc:8x}  {ins.split("//")[0].strip():45s}{note}')
