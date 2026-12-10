"""Desensambla un método IL2CPP del ejecutable de Switch (main.elf/main.raw, memoria = archivo - 0x100) con anotaciones.

Mejora sobre il2cpp_work/dis2.py: el seguimiento de adrp se invalida cuando el registro se sobrescribe (dis2 anotaba
cargas de campos como si fueran ranuras de la GOT), nombra destinos de bl/b con names.json, y sigue un nivel de
indirección (x8 = &TypeInfo  ->  ldr x0,[x8]  =  *TypeInfo).

Uso (desde cualquier carpeta; no importa nada de la carpeta del juego):
  python3 dis_il2cpp.py <il2cpp_work> 0xINICIO [0xFIN]        sin FIN: hasta el siguiente método de names.json
"""
import bisect, json, re, struct, subprocess, sys

W = sys.argv[1]
start = int(sys.argv[2], 16)
names = {int(k): v for k, v in json.load(open(W + '/names.json')).items()}
starts = sorted(names)
if len(sys.argv) > 3:
    end = int(sys.argv[3], 16)
else:
    i = bisect.bisect_right(starts, start)
    end = starts[i] if i < len(starts) else start + 0x400
meta = {int(k): v for k, v in json.load(open(W + '/meta_idx.json')).items()}
raw = open(W + '/main.raw', 'rb')

# Ayudantes del runtime sin nombre en names.json (Let's Sing 2026, build 1C344DD1...; identificados por su uso, ver docs/03).
HELPERS = {
    0x75be00: 'il2cpp_init_metadata(slot)',         # il2cpp_codegen_initialize_runtime_metadata (igual en el mod skip_intro)
    0x75c050: 'il2cpp_class_init(klass)',           # se llama si klass+0xe4 (cctor terminado) es 0
    0x75bd30: 'il2cpp_wbarrier(dst,val)',           # Il2CppCodeGenWriteBarrier, tras guardar un puntero en un campo
    0x75c1e0: 'il2cpp_object_new(klass)',           # seguido del .ctor de la clase
    0x75bf70: 'il2cpp_array_new(klass,n)',          # new short[0x1388] en Microphone..ctor / MicrophoneFmod.Start
    0x75c070: 'il2cpp_box(klass,&value)',           # antes de Enum.Equals
}


def slot_name(mem):
    raw.seek(mem + 0x100)
    b = raw.read(8)
    if len(b) < 8:
        return None
    v = struct.unpack('<Q', b)[0]
    n = meta.get(v)
    return n[1] if n else None


def fn_name(t):
    if t in names:
        return names[t]
    if t in HELPERS:
        return HELPERS[t]
    j = bisect.bisect_right(starts, t) - 1
    if j >= 0 and t - starts[j] < 0x4000:
        return f'{names[starts[j]]}+{t - starts[j]:#x}'
    return '?'


out = subprocess.run(['llvm-objdump', '-d', '--no-show-raw-insn', f'--start-address={start + 0x100:#x}',
                      f'--stop-address={end + 0x100:#x}', W + '/main.elf'], capture_output=True, text=True).stdout
page = {}   # reg -> página adrp
ref = {}    # reg -> nombre de la ranura GOT cuyo contenido (puntero) tiene el registro
NOWRITE = ('str', 'stp', 'stur', 'strb', 'strh', 'sturb', 'cmp', 'cmn', 'tst', 'b', 'bl', 'br', 'blr', 'ret',
           'cbz', 'cbnz', 'tbz', 'tbnz', 'nop', 'fcmp', 'prfm')
for line in out.splitlines():
    m = re.match(r'\s*([0-9a-f]+):\s+(.*)', line)
    if not m:
        continue
    pc = int(m.group(1), 16) - 0x100
    ins = re.sub(r'\s*<[^>]*>', '', m.group(2)).split('//')[0].strip()
    op = ins.split()[0] if ins else ''
    note = ''
    regs = re.findall(r'\b([xw]\d+)\b', ins)
    dst = None
    if regs and op not in NOWRITE and not op.startswith('b.'):
        dst = 'x' + regs[0][1:]
    k = re.match(r'adrp\s+(x\d+), 0x([0-9a-f]+)', ins)
    c = re.match(r'(bl|b)\s+0x([0-9a-f]+)$', ins)
    if k:
        # objdump calcula la página con el pc del ELF (= RVA + 0x100); se rehace con el pc real
        page[k.group(1)] = (pc & ~0xfff) + (int(k.group(2), 16) - ((pc + 0x100) & ~0xfff))
        ref.pop(k.group(1), None)
        dst = None
        ins = f'adrp {k.group(1)}, {page[k.group(1)]:#x}'
    elif c:
        t = int(c.group(2), 16) - 0x100
        ins = f'{c.group(1)} {t:#x}'
        note = fn_name(t)
        if c.group(1) == 'bl':
            for r in ['x%d' % i for i in range(19)]:
                page.pop(r, None); ref.pop(r, None)
    else:
        c = re.match(r'(b\.\w+|cbn?z|tbn?z)(\s+.*?)0x([0-9a-f]+)$', ins)
        if c:
            ins = f'{c.group(1)}{c.group(2)}{int(c.group(3), 16) - 0x100:#x}'
        k = re.match(r'ldr\s+(x\d+), \[(x\d+)(?:, #0x([0-9a-f]+))?\]$', ins)
        if k and k.group(2) in page:
            n = slot_name(page[k.group(2)] + int(k.group(3) or '0', 16))
            if n:
                note = f'&{n}'
                page.pop(k.group(1), None)
                ref[k.group(1)] = n
                dst = None
        elif k and k.group(2) in ref and not k.group(3):
            note = f'*{ref[k.group(2)]}'
        elif k and k.group(2) in ref and k.group(3) == 'b8':
            note = f'{ref[k.group(2)]}->static_fields'
        k2 = re.match(r'add\s+(x\d+), (x\d+), #0x([0-9a-f]+)$', ins)
        if k2 and k2.group(2) in page:
            note = f'= {page[k2.group(2)] + int(k2.group(3), 16):#x}'
    if dst and not note.startswith('&'):
        page.pop(dst, None)
        ref.pop(dst, None)
    print(f'{pc:8x}  {ins:48s}{("; " + note) if note else ""}')
