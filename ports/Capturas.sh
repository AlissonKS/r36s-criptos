#!/bin/bash
# =============================================================================
#  Capturas - gera PNGs dos temas do Criptos no proprio aparelho
#
#  Resultado: /roms/ports/capturas/prints/*.png
#             (= F:\ports\capturas\prints\ no PC)
#  Log:       /roms/ports/capturas/log.txt
#
#  Nao precisa de internet: usa o dados.json que o Criptos ja gravou.
#  Precisa do port Criptos instalado em /roms/ports/criptos/.
# =============================================================================

export TERM=linux
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
export PYTHONIOENCODING=utf-8
export PYTHONDONTWRITEBYTECODE=1

XDG_DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
controlfolder=""
for d in /opt/system/Tools/PortMaster /opt/tools/PortMaster "$XDG_DATA_HOME/PortMaster" /roms/ports/PortMaster; do
  if [ -f "$d/control.txt" ]; then controlfolder="$d"; break; fi
done
if [ -n "$controlfolder" ]; then
  . "$controlfolder/control.txt" >/dev/null 2>&1
  get_controls >/dev/null 2>&1
fi
directory=${directory:-roms}
ESUDO=${ESUDO:-sudo}

PORTS_DIR="/$directory/ports"
APP_DIR="$PORTS_DIR/capturas"
mkdir -p "$APP_DIR/prints" 2>/dev/null

LOG="$APP_DIR/log.txt"
log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }

cd "$APP_DIR" 2>/dev/null || cd "$PORTS_DIR" 2>/dev/null || cd /

# ---------- tela ----------
CUR_TTY=/dev/tty0
[ -c /dev/tty0 ] || CUR_TTY=/dev/tty1
$ESUDO chmod 666 /dev/tty0 /dev/tty1 "$CUR_TTY" 2>/dev/null
if [ -r "$CUR_TTY" ] && [ -w "$CUR_TTY" ]; then
  exec < "$CUR_TTY" > "$CUR_TTY" 2>&1
else
  exec > /dev/null 2>&1
fi

H=20
W=64
PY=""
for p in python3 python; do
  if command -v "$p" >/dev/null 2>&1 && \
     "$p" -c 'import sys; sys.exit(0 if sys.version_info[0] >= 3 else 1)' >/dev/null 2>&1; then
    PY="$p"; break
  fi
done

log "==== inicio ==== python=$PY"

if [ -z "$PY" ]; then
  dialog --timeout 30 --title "Capturas" --msgbox \
"Python 3 nao encontrado neste sistema.\n\nSem ele o app nao pode rodar." $H $W
  printf "\033c" > /dev/tty0 2>/dev/null
  exit 1
fi

if [ ! -f "$APP_DIR/captura.py" ]; then
  dialog --timeout 30 --title "Capturas" --msgbox \
"captura.py nao encontrado em:\n\n/roms/ports/capturas/" $H $W
  printf "\033c" > /dev/tty0 2>/dev/null
  exit 1
fi

if [ ! -f "$PORTS_DIR/criptos/tela.py" ]; then
  dialog --timeout 30 --title "Capturas" --msgbox \
"O port Criptos nao esta instalado.\n\nEle precisa estar em:\n/roms/ports/criptos/" $H $W
  printf "\033c" > /dev/tty0 2>/dev/null
  exit 1
fi

# desenha no framebuffer e salva; nao usa gptokeyb
"$PY" "$APP_DIR/captura.py" >>"$LOG"
RC=$?
log "captura.py saiu com codigo $RC"

if [ "$RC" != "0" ]; then
  dialog --timeout 20 --title "Capturas" --msgbox \
"Falhou (codigo $RC).\n\nDetalhes em:\n/roms/ports/capturas/log.txt" 12 $W
fi

sync
[ -n "$ESUDO" ] && $ESUDO systemctl restart oga_events >/dev/null 2>&1 &
printf "\033c" > /dev/tty0 2>/dev/null
exit 0
