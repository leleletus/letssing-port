#!/usr/bin/env python3
"""Constructor de Let's Sing 2026: de tu volcado (NSP) y tus claves a los paquetes para Switch, Switch 2, PC Linux,
PC Windows y Android, con el mod (saltar intro y final, canción aleatoria, 4 micrófonos, CantaMic, salas, idioma).

  python3 builder/letssing_builder.py                 interfaz gráfica
  python3 builder/letssing_builder.py --revisar       qué tiene y qué le falta a este equipo para cada destino
  python3 builder/letssing_builder.py --cli --juego <carpeta o archivos> --keys prod.keys \\
          --destinos switch,pc_linux,android [--salida <carpeta>] [--canciones <salida del conversor>]

Destinos: switch, switch2, switch2_nro, pc_linux, pc_windows, android, cantamic, servidor.
Las rutas elegidas se recuerdan en ~/.config/letssing-port/constructor.json (nunca dentro del repositorio).
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleo  # noqa: E402
from nucleo import DESTINOS, Constructor, FalloPaso, Instalador, Opciones  # noqa: E402

lsconf = nucleo.lsconf
ESTADO = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'letssing-port' / 'constructor.json'


def cargar_estado():
    try:
        return json.loads(ESTADO.read_text())
    except (OSError, ValueError):
        return {}


def guardar_estado(d):
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(d, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------------------------------------ terminal

def revisar():
    for k, (nombre, desc) in DESTINOS.items():
        print(f'\n{nombre}: {desc}')
        for r in nucleo.requisitos(k):
            print(f'  [{"ok" if r.ok else "FALTA"}] {r.texto}' + ('' if r.ok or not r.ayuda else f' -> {r.ayuda}'))


def cli(a):
    destinos = {d.strip() for d in a.destinos.split(',') if d.strip()}
    malos = destinos - set(DESTINOS)
    if malos:
        sys.exit(f'destinos desconocidos: {", ".join(sorted(malos))}')
    op = Opciones(juego=a.juego or [], prod_keys=a.keys or '', title_keys=a.title_keys or '', salida=a.salida or '',
                  destinos=destinos, canciones=a.canciones or '', servidor_app=a.servidor_app or '')
    if a.juego:
        v = nucleo.analizar_volcado(a.juego)
        for x in v.archivos:
            print(f'{x.tipo:7} {x.ruta.name}')
        for w in v.avisos:
            print('aviso:', w)
    if nucleo.necesita_volcado(destinos):
        problemas = nucleo.revisar_claves(op.prod_keys) + ([] if nucleo.analizar_volcado(op.juego).completo
                                                           else ['volcado incompleto'])
        if problemas:
            sys.exit('; '.join(problemas))
    c = Constructor(op, log=lambda s: print(s, flush=True))
    hechos, pendientes, fallos = c.construir()
    print(f'\nSalida: {c.out}')
    for d, t in hechos:
        print(f'  hecho  {DESTINOS[d][0]}: {t}')
    for p in pendientes:
        print(f'  falta  {p}')
    for d, e in fallos:
        print(f'  ERROR  {DESTINOS[d][0]}: {e}')
    return 1 if fallos else 0


# ------------------------------------------------------------------------------------------------ interfaz

def gui(pestana=0):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from instrucciones import ayuda_destinos

    st = cargar_estado()
    root = tk.Tk()
    root.title(f"Constructor de Let's Sing 2026 · v{nucleo.VERSION}")
    root.geometry('980x720')
    root.minsize(860, 600)
    try:
        ttk.Style().theme_use('clam')
    except tk.TclError:
        pass

    cola = queue.Queue()
    trabajo = {'c': None}

    def log(texto):
        cola.put(('log', texto))

    nb = ttk.Notebook(root)
    nb.pack(fill='both', expand=True, padx=8, pady=8)

    def pestaña(titulo):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text=titulo)
        return f

    f1, f2, f3, f4, f5, f6 = (pestaña(x) for x in ('1. Tu juego', '2. Qué construir', '3. Canciones', '4. Construir',
                                                   '5. Instalar', '¿Dónde va cada cosa?'))

    def fila_ruta(parent, etiqueta, var, elegir, row, ayuda=''):
        ttk.Label(parent, text=etiqueta).grid(row=row, column=0, sticky='w', pady=3)
        ttk.Entry(parent, textvariable=var).grid(row=row, column=1, sticky='ew', padx=6)
        ttk.Button(parent, text='Elegir…', command=elegir).grid(row=row, column=2)
        if ayuda:
            ttk.Label(parent, text=ayuda, foreground='#666').grid(row=row + 1, column=1, sticky='w', padx=6)

    # ---- 1. Tu juego
    f1.columnconfigure(0, weight=1)
    ttk.Label(f1, text='Tu volcado de Let\'s Sing 2026: juego base, actualización v131072 y, si los tienes, los DLC '
                       '(.nsp, .xci, .nsz o .xcz).', wraplength=900).grid(row=0, column=0, columnspan=3, sticky='w')
    lista = tk.Listbox(f1, height=8)
    lista.grid(row=1, column=0, columnspan=3, sticky='nsew', pady=6)
    f1.rowconfigure(1, weight=1)
    juego = list(st.get('juego', []))
    if not juego:                                    # primera vez: la carpeta del juego de config.env, si tiene algo
        gd = lsconf.given('LS_GAME_DIR')
        if gd and Path(gd).is_dir() and any(p.suffix.lower() in nucleo.EXTS for p in Path(gd).iterdir()):
            juego.append(gd)

    def refrescar_juego():
        lista.delete(0, 'end')
        for j in juego:
            lista.insert('end', j)
        v = nucleo.analizar_volcado(juego)
        partes = [f'Base: {v.base.ruta.name if v.base else "falta"}',
                  f'Actualización: {v.update.ruta.name if v.update else "falta"}',
                  f'DLC: {len(v.dlc)}']
        estado = '   |   '.join(partes)
        estado += '\n' + ('Listo.' if v.completo and not v.avisos else 'Avisos: ' + '; '.join(v.avisos))
        estado_juego.set(estado)
        st['juego'] = juego

    def agregar_archivos():
        for p in filedialog.askopenfilenames(title='Archivos del juego',
                                             filetypes=[('Juego de Switch', '*.nsp *.xci *.nsz *.xcz'), ('Todos', '*')]):
            if p not in juego:
                juego.append(p)
        refrescar_juego()

    def agregar_carpeta():
        p = filedialog.askdirectory(title='Carpeta con el juego, la actualización y los DLC')
        if p and p not in juego:
            juego.append(p)
        refrescar_juego()

    def quitar():
        for i in reversed(lista.curselection()):
            del juego[i]
        refrescar_juego()

    b = ttk.Frame(f1)
    b.grid(row=2, column=0, columnspan=3, sticky='w')
    ttk.Button(b, text='Agregar archivos…', command=agregar_archivos).pack(side='left')
    ttk.Button(b, text='Agregar carpeta…', command=agregar_carpeta).pack(side='left', padx=6)
    ttk.Button(b, text='Quitar', command=quitar).pack(side='left')
    estado_juego = tk.StringVar()
    ttk.Label(f1, textvariable=estado_juego, wraplength=900).grid(row=3, column=0, columnspan=3, sticky='w', pady=6)

    claves = ttk.LabelFrame(f1, text='Claves de tu consola', padding=8)
    claves.grid(row=4, column=0, columnspan=3, sticky='ew', pady=6)
    claves.columnconfigure(1, weight=1)
    prod = tk.StringVar(value=st.get('prod_keys', str(Path.home() / '.switch' / 'prod.keys')
                                      if (Path.home() / '.switch' / 'prod.keys').is_file() else ''))
    title = tk.StringVar(value=st.get('title_keys', ''))
    fila_ruta(claves, 'prod.keys', prod, lambda: prod.set(filedialog.askopenfilename(title='prod.keys') or prod.get()), 0)
    fila_ruta(claves, 'title.keys (opcional)', title,
              lambda: title.set(filedialog.askopenfilename(title='title.keys') or title.get()), 1)
    estado_claves = tk.StringVar()
    ttk.Label(claves, textvariable=estado_claves).grid(row=2, column=1, sticky='w', padx=6)
    ttk.Label(claves, text='Solo se leen aquí, en tu equipo: no van dentro de ningún paquete ni se envían a ningún sitio.',
              foreground='#666').grid(row=3, column=1, sticky='w', padx=6)

    def refrescar_claves(*_):
        p = nucleo.revisar_claves(prod.get())
        estado_claves.set('prod.keys: listo' if not p else '; '.join(p))
        st['prod_keys'], st['title_keys'] = prod.get(), title.get()
    prod.trace_add('write', refrescar_claves)
    title.trace_add('write', refrescar_claves)

    # ---- 2. Qué construir
    f2.columnconfigure(1, weight=1)
    elegidos = {k: tk.BooleanVar(value=k in st.get('destinos', ['switch', 'cantamic'])) for k in DESTINOS}
    req_vars = {k: tk.StringVar() for k in DESTINOS}
    for i, (k, (nombre, desc)) in enumerate(DESTINOS.items()):
        ttk.Checkbutton(f2, text=nombre, variable=elegidos[k]).grid(row=i * 2, column=0, sticky='nw', pady=(6, 0))
        ttk.Label(f2, text=desc, wraplength=640).grid(row=i * 2, column=1, sticky='w', pady=(6, 0))
        ttk.Label(f2, textvariable=req_vars[k], foreground='#555', wraplength=640, justify='left').grid(
            row=i * 2 + 1, column=1, sticky='w')

    def refrescar_requisitos():
        for k in DESTINOS:
            partes = []
            for r in nucleo.requisitos(k):
                partes.append(('listo: ' if r.ok else 'FALTA: ') + r.texto + ('' if r.ok or not r.ayuda else
                                                                              f' ({r.ayuda})'))
            req_vars[k].set('  ·  '.join(partes))

    n = len(DESTINOS) * 2
    opc = ttk.LabelFrame(f4, text='Opciones', padding=8)
    opc.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 8))
    opc.columnconfigure(1, weight=1)
    salida = tk.StringVar(value=st.get('salida', lsconf.get('LS_OUT_DIR')))
    fila_ruta(opc, 'Carpeta de salida', salida,
              lambda: salida.set(filedialog.askdirectory(title='Carpeta de salida') or salida.get()), 0)
    servidor = tk.StringVar(value=st.get('servidor_app', lsconf.given('LS_APP_SERVER')))
    ttk.Label(opc, text='Servidor de salas en CantaMic').grid(row=1, column=0, sticky='w', pady=3)
    ttk.Entry(opc, textvariable=servidor).grid(row=1, column=1, sticky='ew', padx=6)
    ttk.Label(opc, text='opcional: tu dominio o IP; vacío = cada uno lo escribe en Ajustes de la app',
              foreground='#666').grid(row=2, column=1, sticky='w', padx=6)
    memoria = tk.BooleanVar(value=st.get('limitar_memoria', True))
    ttk.Checkbutton(opc, text='Limitar la memoria de los pasos pesados a 10 GB (recomendado con 16 GB o menos)',
                    variable=memoria).grid(row=3, column=1, sticky='w', padx=6, pady=3)
    hilos = tk.IntVar(value=st.get('hilos', Opciones().hilos))
    hf = ttk.Frame(opc)
    hf.grid(row=4, column=1, sticky='w', padx=6)
    ttk.Label(hf, text='Hilos para compilar:').pack(side='left')
    ttk.Spinbox(hf, from_=1, to=os.cpu_count() or 8, textvariable=hilos, width=4).pack(side='left', padx=4)
    ttk.Button(f2, text='Revisar este equipo de nuevo', command=refrescar_requisitos).grid(row=n + 1, column=0,
                                                                                           sticky='w', pady=10)

    # ---- 3. Canciones
    f3.columnconfigure(1, weight=1)
    ttk.Label(f3, wraplength=900, justify='left', text=(
        'Tus propias canciones se hacen con el conversor ultrastar2singIt: descarga canciones de USDB o usa las tuyas '
        '(formato UltraStar), revisa el tono y el ritmo, y arma un parche que el juego ve como un DLC más (hace falta '
        f'tener el DLC {nucleo.SONGS_DLC}). Indica aquí dónde está el conversor y su carpeta de salida: los botones de '
        '"5. Instalar" ponen las canciones en cada plataforma.')).grid(row=0, column=0, columnspan=3, sticky='w')
    conv = tk.StringVar(value=st.get('conversor', lsconf.given('LS_CONVERTER_DIR')))
    canciones = tk.StringVar(value=st.get('canciones', lsconf.given('LS_SONGS_DIR')))
    fila_ruta(f3, 'Conversor (carpeta)', conv,
              lambda: conv.set(filedialog.askdirectory(title='Carpeta del conversor') or conv.get()), 1)
    fila_ruta(f3, 'Canciones convertidas', canciones,
              lambda: canciones.set(filedialog.askdirectory(title='Salida del conversor') or canciones.get()), 3,
              f'la carpeta que contiene {nucleo.SONGS_DLC}/romfs')
    estado_canciones = tk.StringVar()
    ttk.Label(f3, textvariable=estado_canciones).grid(row=5, column=1, sticky='w', padx=6, pady=6)

    def refrescar_canciones(*_):
        r = Path(canciones.get()).expanduser() / nucleo.SONGS_DLC / 'romfs'
        js = r / 'songs_int.json'
        if js.is_file():
            try:
                n_can = len(json.loads(js.read_text(encoding='utf-8')).get('songs', []))
            except (OSError, ValueError, AttributeError):
                n_can = '?'
            estado_canciones.set(f'Parche de canciones listo: {n_can} canciones')
        elif canciones.get():
            estado_canciones.set(f'No encuentro {nucleo.SONGS_DLC}/romfs/songs_int.json en esa carpeta')
        else:
            estado_canciones.set('Sin canciones propias (opcional)')
    canciones.trace_add('write', refrescar_canciones)

    def abrir_conversor():
        d = Path(conv.get()).expanduser()
        lanzador = d / 'start_linux.sh'
        if lanzador.is_file() and os.name != 'nt':
            subprocess.Popen(['bash', str(lanzador)], start_new_session=True)
        elif (d / 'LetsSingUltraStarConverter.py').is_file():
            subprocess.Popen([sys.executable, 'LetsSingUltraStarConverter.py'], cwd=d, start_new_session=True)
        else:
            messagebox.showinfo('Conversor', 'No encuentro el conversor en esa carpeta. Descárgalo con el botón o '
                                             f'desde {nucleo.CONVERTER_URL}')

    def descargar_conversor():
        destino = filedialog.askdirectory(title='¿Dónde lo descargo? (se crea la carpeta ultrastar2singIt)')
        if not destino:
            return
        d = Path(destino) / 'ultrastar2singIt'
        conv.set(str(d))
        nb.select(3)
        def fn(c):
            if d.exists():
                c.log(f'ya existe {d}')
            else:
                c.cmd(['git', 'clone', '-b', 'linux-wine-support', nucleo.CONVERTER_URL + '.git', d])
            c.log('Para instalar sus dependencias sigue su README (en Linux: python3 -m venv venv && '
                  'venv/bin/pip install -r requirements.txt).')
        correr(fn)

    bf3 = ttk.Frame(f3)
    bf3.grid(row=6, column=1, sticky='w', padx=6, pady=8)
    ttk.Button(bf3, text='Abrir el conversor', command=abrir_conversor).pack(side='left')
    ttk.Button(bf3, text='Descargar el conversor…', command=descargar_conversor).pack(side='left', padx=6)

    # ---- 4. Construir
    f4.columnconfigure(0, weight=1)
    f4.rowconfigure(3, weight=1)
    top = ttk.Frame(f4)
    top.grid(row=1, column=0, sticky='ew')
    boton = ttk.Button(top, text='Construir')
    boton.pack(side='left')
    cancelar = ttk.Button(top, text='Cancelar', state='disabled', command=lambda: trabajo['c'] and trabajo['c'].cancelar())
    cancelar.pack(side='left', padx=6)
    abrir = ttk.Button(top, text='Abrir la carpeta de salida', state='disabled')
    abrir.pack(side='left')
    paso = tk.StringVar(value='Elige qué construir en "2. Qué construir" y pulsa Construir.')
    ttk.Label(top, textvariable=paso).pack(side='left', padx=12)
    barra = ttk.Progressbar(f4, mode='determinate')
    barra.grid(row=2, column=0, sticky='ew', pady=6)
    texto = tk.Text(f4, wrap='word', height=14, font=('monospace', 9))
    texto.grid(row=3, column=0, sticky='nsew')
    sb = ttk.Scrollbar(f4, command=texto.yview)
    sb.grid(row=3, column=1, sticky='ns')
    texto.configure(yscrollcommand=sb.set)

    def opciones():
        guardar()
        return Opciones(juego=list(juego), prod_keys=prod.get(), title_keys=title.get(), salida=salida.get(),
                        destinos={k for k, v in elegidos.items() if v.get()}, canciones=canciones.get(),
                        conversor=conv.get(),
                        servidor_app=servidor.get().strip(), limitar_memoria=memoria.get(), hilos=int(hilos.get()))

    def guardar():
        st.update(salida=salida.get(), servidor_app=servidor.get().strip(), limitar_memoria=memoria.get(),
                  hilos=int(hilos.get()), conversor=conv.get(), canciones=canciones.get(),
                  destinos=[k for k, v in elegidos.items() if v.get()])
        guardar_estado(st)

    def correr(fn, clase=Instalador):
        """Ejecuta fn(constructor) en un hilo; la interfaz sigue respondiendo."""
        if trabajo['c']:
            messagebox.showinfo('Ocupado', 'Ya hay un trabajo en marcha.')
            return
        c = clase(opciones(), log=log, estado=lambda p, i, t: cola.put(('estado', (p, i, t))))
        trabajo['c'] = c
        boton.configure(state='disabled')
        cancelar.configure(state='normal')
        nb.select(3)

        def hilo():
            try:
                r = fn(c)
                cola.put(('fin', r))
            except FalloPaso as e:
                log(f'ERROR: {e}')
                cola.put(('fin', None))
            except Exception as e:  # noqa: BLE001 (se muestra al usuario, la interfaz no debe quedar colgada)
                log(f'ERROR inesperado: {type(e).__name__}: {e}')
                cola.put(('fin', None))
        threading.Thread(target=hilo, daemon=True).start()

    def construir():
        op = opciones()
        if not op.destinos:
            messagebox.showwarning('Nada elegido', 'Elige al menos un destino en "2. Qué construir".')
            return
        if nucleo.necesita_volcado(op.destinos):
            v = nucleo.analizar_volcado(op.juego)
            prob = nucleo.revisar_claves(op.prod_keys) + ([] if v.completo else v.avisos)
            if prob:
                messagebox.showwarning('Falta algo', 'Para lo elegido hace falta tu volcado y tus claves:\n\n- ' +
                                       '\n- '.join(prob))
                nb.select(0)
                return
        faltan = [f'{DESTINOS[d][0]}: {r.texto}' for d in op.destinos for r in nucleo.requisitos(d) if not r.ok]
        if faltan and not messagebox.askyesno('Faltan herramientas', 'A este equipo le falta:\n\n- ' +
                                              '\n- '.join(faltan) + '\n\nLos destinos que las necesitan van a fallar. '
                                                                   '¿Construir igual?'):
            return
        texto.delete('1.0', 'end')
        correr(lambda c: c.construir(), clase=Constructor)

    boton.configure(command=construir)

    def abrir_salida():
        d = Path(salida.get()).expanduser() / f'LetsSing_v{nucleo.VERSION}'
        opener = 'xdg-open' if sys.platform.startswith('linux') else ('open' if sys.platform == 'darwin' else None)
        if opener and shutil.which(opener):
            subprocess.Popen([opener, str(d)], start_new_session=True)
        elif os.name == 'nt':
            os.startfile(d)  # noqa: S606
    abrir.configure(command=abrir_salida)

    # ---- 5. Instalar
    f5.columnconfigure(1, weight=1)
    ttk.Label(f5, wraplength=900, justify='left', text=(
        'Acciones sobre tus equipos (solo cuando pulses el botón). Usan lo construido en la carpeta de salida y tus '
        'canciones de "3. Canciones".')).grid(row=0, column=0, columnspan=3, sticky='w')
    serial = tk.StringVar(value=lsconf.given('LS_ANDROID_SERIAL'))
    ip_sw = tk.StringVar(value=lsconf.given('LS_SWITCH_IP'))
    perfil = tk.StringVar(value='normal')

    g1 = ttk.LabelFrame(f5, text='Este PC (Linux, AppImage)', padding=8)
    g1.grid(row=1, column=0, columnspan=3, sticky='ew', pady=6)
    ttk.Label(g1, text='Copia tus claves a la carpeta de Lichii (sin reemplazar las que ya tengas) y enlaza tus '
                       'canciones.', wraplength=820).pack(anchor='w')
    ttk.Button(g1, text='Instalar en este PC', command=lambda: correr(lambda c: c.pc_linux())).pack(anchor='w', pady=4)

    g2 = ttk.LabelFrame(f5, text='Celular Android (adb por USB o depuración inalámbrica)', padding=8)
    g2.grid(row=2, column=0, columnspan=3, sticky='ew', pady=6)
    r2 = ttk.Frame(g2)
    r2.pack(anchor='w')
    ttk.Label(r2, text='Dispositivo adb:').pack(side='left')
    ttk.Entry(r2, textvariable=serial, width=24).pack(side='left', padx=4)
    ttk.Label(r2, text='Perfil:').pack(side='left', padx=(12, 0))
    ttk.Combobox(r2, textvariable=perfil, values=('normal', 'gama-baja'), width=10, state='readonly').pack(side='left')
    ttk.Label(g2, text='Instala el APK y copia los ajustes, el juego importado, el paquete con el mod y tus canciones '
                       '(la primera vez son varios GB).', wraplength=820).pack(anchor='w', pady=4)
    ttk.Button(g2, text='Enviar al celular',
               command=lambda: correr(lambda c: c.android(serial.get() or None, perfil.get()))).pack(anchor='w')

    g3 = ttk.LabelFrame(f5, text='Switch (Wi-Fi, ftpd abierto en la consola)', padding=8)
    g3.grid(row=3, column=0, columnspan=3, sticky='ew', pady=6)
    r3 = ttk.Frame(g3)
    r3.pack(anchor='w')
    ttk.Label(r3, text='IP de la Switch:').pack(side='left')
    ttk.Entry(r3, textvariable=ip_sw, width=18).pack(side='left', padx=4)
    ttk.Label(g3, text='Sube a la SD solo las canciones que cambiaron (herramienta del conversor). El mod se instala '
                       'descomprimiendo el zip en la SD.', wraplength=820).pack(anchor='w', pady=4)
    ttk.Button(g3, text='Canciones a la Switch',
               command=lambda: correr(lambda c: c.canciones_switch(ip_sw.get() or None))).pack(anchor='w')

    def buscar():
        def fn(c):
            c.log('buscando en la red de casa...')
            for ip, info in sorted(lsconf.find_games().items()):
                c.log(f'  juego con el mod: {ip} ({info.get("platform", "?")}, {info.get("name", "")})')
            found = lsconf.discover(fresh=True)
            cola.put(('red', found))
            for k, v in found.items():
                c.log(f'  {k}: {v}')
        correr(fn)
    ttk.Button(f5, text='Buscar la Switch y el celular en la red', command=buscar).grid(row=4, column=0, sticky='w',
                                                                                       pady=8)

    # ---- ayuda
    ayuda = tk.Text(f6, wrap='word', font=('sans', 10))
    sb6 = ttk.Scrollbar(f6, command=ayuda.yview)
    sb6.pack(side='right', fill='y')
    ayuda.configure(yscrollcommand=sb6.set)
    ayuda.pack(fill='both', expand=True)
    ayuda.insert('1.0', ayuda_destinos())
    ayuda.configure(state='disabled')

    # ---- bucle de mensajes del hilo de trabajo
    def atender():
        try:
            while True:
                tipo, dato = cola.get_nowait()
                if tipo == 'log':
                    texto.insert('end', dato + '\n')
                    texto.see('end')
                elif tipo == 'estado':
                    p, i, t = dato
                    paso.set(f'{p} ({i + 1}/{t})' if p != 'listo' else 'Listo.')
                    barra.configure(maximum=max(t, 1), value=i)
                elif tipo == 'red':
                    if dato.get('LS_ANDROID_SERIAL') and not serial.get():
                        serial.set(dato['LS_ANDROID_SERIAL'])
                    if dato.get('LS_SWITCH_IP') and not ip_sw.get():
                        ip_sw.set(dato['LS_SWITCH_IP'])
                elif tipo == 'fin':
                    trabajo['c'] = None
                    boton.configure(state='normal')
                    cancelar.configure(state='disabled')
                    abrir.configure(state='normal')
                    if isinstance(dato, tuple):
                        hechos, pendientes, fallos = dato
                        msg = [f'Hecho: {DESTINOS[d][0]}' for d, _ in hechos]
                        msg += [f'Falta: {p}' for p in pendientes]
                        msg += [f'Error en {DESTINOS[d][0]}: {e}' for d, e in fallos]
                        texto.insert('end', '\n' + '\n'.join(msg) + '\nInstrucciones: LEEME.md en la carpeta de '
                                                                     'salida.\n')
                        texto.see('end')
                        (messagebox.showwarning if fallos else messagebox.showinfo)(
                            'Constructor', '\n'.join(msg) + '\n\nLas instrucciones están en LEEME.md, en la carpeta '
                                                            'de salida.')
        except queue.Empty:
            pass
        root.after(100, atender)

    refrescar_juego()
    refrescar_claves()
    refrescar_canciones()
    refrescar_requisitos()
    root.after(100, atender)
    nb.select(min(max(pestana, 0), len(nb.tabs()) - 1))
    root.protocol('WM_DELETE_WINDOW', lambda: (guardar(), trabajo['c'] and trabajo['c'].cancelar(), root.destroy()))
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--revisar', action='store_true', help='qué tiene y qué le falta a este equipo')
    ap.add_argument('--cli', action='store_true', help='construir sin interfaz')
    ap.add_argument('--juego', nargs='*', help='archivos o carpetas del volcado')
    ap.add_argument('--keys', help='prod.keys')
    ap.add_argument('--title-keys', help='title.keys (opcional)')
    ap.add_argument('--destinos', default='', help='lista separada por comas')
    ap.add_argument('--salida', help='carpeta de salida (por defecto LS_OUT_DIR)')
    ap.add_argument('--canciones', help='salida del conversor (contiene 0100EE4020D19003)')
    ap.add_argument('--servidor-app', help='servidor de salas de fábrica en CantaMic')
    ap.add_argument('--pestana', type=int, default=1, help='interfaz: pestaña inicial (1 = Tu juego)')
    a = ap.parse_args()
    if a.revisar:
        revisar()
        return 0
    if a.cli:
        return cli(a)
    gui(a.pestana - 1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
