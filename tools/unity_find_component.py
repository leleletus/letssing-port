"""Busca en bundles de Addressables los MonoBehaviour de una clase (por nombre de MonoScript) y vuelca sus primeros
campos serializados en crudo (sirve aunque el bundle no traiga TypeTree).

Uso: python unity_find_component.py <carpeta aa/Switch> <NombreClase> <patrón de bundle> [...]
Ejemplo: ... MicrophoneManagerLetsSing startupscenes basegame_scenes
Solo lectura. Carga los bundles de uno en uno (memoria acotada)."""
import glob, os, struct, sys
import UnityPy
UnityPy.config.FALLBACK_UNITY_VERSION = "6000.0.25f1"  # versión de globalgamemanagers (los bundles dicen 0.0.0)

folder, cls, pats = sys.argv[1], sys.argv[2], sys.argv[3:]

ms = glob.glob(os.path.join(folder, '*_monoscripts.bundle'))[0]
env = UnityPy.load(ms)
script_ids = set()
for o in env.objects:
    if o.type.name == 'MonoScript':
        d = o.read()
        if d.m_ClassName == cls:
            script_ids.add(o.path_id)
            print('MonoScript', cls, 'path_id', o.path_id, 'en', os.path.basename(ms))
del env

for pat in pats:
    for b in sorted(glob.glob(os.path.join(folder, f'*{pat}*.bundle'))):
        env = UnityPy.load(b)
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            raw = o.get_raw_data()
            # m_GameObject PPtr (int32 fileID, int64 pathID), m_Enabled (u8, alineado a 4), m_Script PPtr
            go_f, go_p = struct.unpack_from('<iq', raw, 0)
            sc_f, sc_p = struct.unpack_from('<iq', raw, 16)
            if sc_p not in script_ids:
                continue
            n = struct.unpack_from('<i', raw, 28)[0]
            off = 32 + ((n + 3) & ~3)
            name = raw[32:32 + n].decode('utf-8', 'replace')
            print(f'{os.path.basename(b)}  path_id={o.path_id}  m_Name="{name}"  primer campo (uint32) = '
                  f'{struct.unpack_from("<I", raw, off)[0]}')
            print('   bytes tras m_Name:', raw[off:off + 48].hex(' '))
        del env
