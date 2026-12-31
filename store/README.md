# Publicación en tiendas de Switch 2 (`hpak` y `BrewStore`)

Esta carpeta guarda los metadatos para las tiendas de **Nintendo Switch 2 (kaiHEN)**:

- `store/package.json`: archivo que **debe subirse en cada release de GitHub** (el sync diario de `hpak` lo lee del último release).
- `store/hpak/letssing-peanuts.json`: ficha del paquete para `ouncebrew/hpak-repo`.
- `store/brewstore/letssing-peanuts/manifest.json`: ficha del paquete para `HerXayah/brewstore-repo`.
- `store/icon.jpg`: icono del paquete.

## Reglas obligatorias en cada release

1. **Solo binario de Switch 2 (NO Switch 1):**
   - El asset de las tiendas **siempre** debe llamarse exactamente **`LetsSing-Peanuts.nro`** y debe ser el build compilado para **Switch 2 (kaiHEN)**.
   - Nunca subir un `.nro` de Switch 1 con ese nombre ni cambiar el nombre fijo del asset.

2. **Crear el release siempre como borrador (`--draft`) primero:**
   - Sube primero todos los archivos (`LetsSing-Peanuts.nro`, `package.json`, `icon.jpg`, `SHA256SUMS.txt` y el resto de plataformas).
   - Solo cuando **todos** estén subidos, publica el release como `latest` (`gh release edit vX.Y.Z --draft=false --latest`).
   - Así el sync automático de `hpak` nunca lee un release incompleto sin `package.json`.

3. **Campos de `package.json` (y `store/hpak/letssing-peanuts.json`):**
   - Actualizar `version` (sin la `v`, ej. `"11.1.3"`) y `changelog`.
   - Mantener siempre:
     ```json
     "dependencies": {},
     "requiredDeletion": [],
     "userDeletion": [
       "sdmc:/switch/peanuts/"
     ]
     ```
   - `userDeletion` debe listar la carpeta completa `sdmc:/switch/peanuts/` (donde están los datos preparados del juego, configuración y partidas; `hpak` pregunta al usuario antes de borrarla). `requiredDeletion` queda vacío (`[]`).

## Ejemplo rápido de subida

```bash
# 1. Crear release en borrador con el .nro de Switch 2 y package.json
gh release create vX.Y.Z LetsSing-Peanuts.nro store/package.json --draft --title "vX.Y.Z"

# 2. Subir el resto de assets si faltan y verificar SHA-256
# 3. Publicar como latest cuando esté TODO arriba
gh release edit vX.Y.Z --draft=false --latest
```
