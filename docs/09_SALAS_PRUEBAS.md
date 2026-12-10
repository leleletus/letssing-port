# 09 — Salas: pruebas en equipos reales y arreglos (8 y 9 de diciembre de 2026)

Switch real (Atmosphère, mod normal), Galaxy S24 Ultra (peanuts-native, mod de ganchos fijos), PC Linux (Lichii) y el
ejecutable de Windows bajo Wine; servidor de salas propio en la red de casa, también por la IP pública (TCP 47900 reenviado en el router)
y en la red de casa.

## Probado y funcionando
| Caso | Resultado |
|---|---|
| Sala Switch + Android por internet, misma canción | salida a la vez; desfase medido 0,00–0,10 s; voz del amigo 600/600 cuadros en los dos sentidos |
| Tres consolas (Switch + Android + PC Linux) | misma canción y salida |
| Windows (Wine, GPU real) en la sala | entra, elige la canción de la sala con el azar y canta |
| 4 jugadores por consola (3 de casa + amigo) | Classic, sin cierres |
| Feat entre Switch y Android | numeración de jugadores igual en las dos casas; voz del amigo 600/600 |
| Pausa común (pausa en una casa, reanuda otra) | cuenta atrás a la vez; ±0,2 s después |
| Saltar la intro en una sola consola | la otra salta sola antes de la primera nota |
| 5 canciones seguidas con Repetir | sin cierres ni desfase acumulado |
| Canción al azar en sala (Classic y Feat) | abre la canción de la sala |
| Micrófono que se va y vuelve | pausa del juego; recupera su puesto; reanudar |
| Al amigo se le cierra el juego | los demás siguen sin pausa |
| Servidor sin respuesta / IP que no responde / red cortada | reintento en 5 s, vigilante de 15 s, vuelve sola a la sala |
| Amigo que llega tarde; volver a la selección | entra solo; los amigos recuperan su puesto |
| CantaMic: el juego se reinicia | la app la vuelve a meter en la sala (si no está en otra) |
| Código del celular caducado | se regenera solo cuando la app lo busca |

## Fallos encontrados y corregidos (resumen; detalle en los commits del mod y de este repositorio)
1. Invitado que entraba antes que el anfitrión cantaba solo (45 s de desfase): el primero en una sala libre fija la canción.
2. Repetir con la canción retenida cerraba el juego (Update con el reloj viejo): con la canción retenida no corre Update.
3. Saltar en mitad de la canción cerraba el juego (ChunkController): el alcance solo salta antes de la primera nota.
4. Amigo que se va pausaba a los demás: su teléfono virtual sigue contestando hasta el final.
5. Barra de progreso pintada con el puntaje de la canción anterior: puntaje del amigo a cero en cada canción.
6. Amigo asignado mientras se construye la escena cerraba el juego: solo canta para asignarse con la selección activa.
7. Hilo del enlace colgado en la Switch: un `static` local con valor de ejecución (guard de inicialización).
8. Cierre por una importación inexistente (`duo::nn::oe::GetCurrentFocusState`): `build.sh` ahora falla si se repite.
9. Reanudar dejaba la otra consola 5 s atrás: el aviso sale al pulsar Reanudar (`MainPauseLayer.OnResume`).
10. Conexión que tardaba minutos sin internet: connect con tiempo límite y envío sin bloqueo.
11. Revisión independiente del código: 9 arreglos más (código regenerado sin pedirlo, sincronía con otra canción…).

## Límites conocidos
- HOME en la Switch congela el juego al instante: la pausa común no siempre llega a tiempo; al volver, "micrófono
  desconectado" y reanudar. En Android, peanuts da 0,3 s fuera de foco antes de congelar (parche 0003).
- Un amigo de la sala que no entra a la canción ocupa un puesto con 0 % (solo visual). Excluirlo rompía la entrada de
  amigos (el aviso "enter" solo sale al pulsar EMPEZAR).
- Sin probar: Switch 2, Windows en un PC real, micrófonos USB (última prueba 1-dic), amigos reales en otra red.

## Canciones (biblioteca propia, herramientas en el repositorio del convertidor)
Las correcciones de la biblioteca quedaron registradas aparte: páginas que cerraban el juego (`fix_ghost_pages.py`), artistas
equivocados (`rename_songs.py`), vídeos que se quedaban en negro (`check_bk2_black.py`, `fix_black_videos.py`).
