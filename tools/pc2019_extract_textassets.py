"""Lista/extrae TextAssets de Resources (vxla, vxla_duet, etc.) de Let's Sing 2019 PC.
Uso: python pc2019_extract_textassets.py <Let's Sing 2019_Data> <salida> [--list]"""
import sys, os, collections
import UnityPy
data, out = sys.argv[1], sys.argv[2]
only_list = '--list' in sys.argv
env = UnityPy.load(os.path.join(data, 'resources.assets'))
# Resources: mapa nombre->objeto en ResourceManager (globalgamemanagers)
gm = UnityPy.load(os.path.join(data, 'globalgamemanagers'))
paths = {}
for obj in gm.objects:
    if obj.type.name == 'ResourceManager':
        rm = obj.read_typetree()
        for name, ptr in rm['m_Container']:
            paths[(ptr['m_FileID'], ptr['m_PathID'])] = name
        break
cnt = collections.Counter()
for obj in env.objects:
    if obj.type.name != 'TextAsset':
        continue
    name = paths.get((0, obj.path_id)) or paths.get((1, obj.path_id))
    d = obj.read()
    key = name or ('_sin_ruta/' + d.m_Name)
    cnt[key.split('/')[0] + '/' + (key.split('/')[1] if '/' in key else '')] += 1
    if only_list:
        continue
    dst = os.path.join(out, key + '.txt')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    s = d.m_Script
    with open(dst, 'wb') as f:
        f.write(s.encode('utf-8', 'surrogateescape') if isinstance(s, str) else bytes(s))
for k, v in sorted(cnt.items()):
    print(v, k)
