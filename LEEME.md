# Bot de Fichajes · LOSSPAINROB

## Instalación (una sola vez)
1. Python instalado (python.org, marcando "Add python.exe to PATH").
2. En una terminal dentro de esta carpeta: pip install -r requirements.txt

## Arrancar
Doble clic en `iniciar.bat` (o `python fichajes_bot.py`).
La primera vez pide el token del bot y lo guarda en token.txt. No lo compartas.

## Uso
1. Un admin escribe /panelfichajes en el canal donde quiera el panel.
2. Cada jugador pulsa "Fichar" al empezar y "Dejar de fichar" al terminar.
3. /verfichajes -> ranking con el tiempo de cada uno (los fichados ahora salen con 🟢).
4. /reiniciarfichajes (admin) -> pone todo a 0 tras confirmar.

## Notas
- Los datos se guardan en fichajes.json. Si apagas el bot, el tiempo de los que estén
  fichados sigue contando; los botones siguen funcionando al volver a arrancarlo.
- Invita al bot con los permisos bot y applications.commands.

## Railway
Variables: DISCORD_TOKEN=tu_token  y  DATA_DIR=/data
Volumen montado en /data (para que no se pierdan los fichajes).
Start command: python fichajes_bot.py
