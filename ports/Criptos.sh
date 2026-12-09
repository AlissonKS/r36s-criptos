#!/bin/bash
# =============================================================================
#  Criptos - acompanhador de precos (Bitcoin, Ethereum, etc.)
#  R36S / dArkOSRE. Sem mineracao: so le precos publicos via CoinGecko.
#
#  - Precos em USD e BRL, variacao 24h, alertas e grafico de 7 dias
#  - MODO TICKER: painel que atualiza sozinho, estilo dispositivo de precos
#  - Favoritos: /roms/ports/criptos/moedas.txt (edivel no PC)
#  - Alertas:   /roms/ports/criptos/alertas.txt (edivel no PC)
#  - Log:       /roms/ports/criptos/log.txt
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
  if [ -n "$CFW_NAME" ] && [ -f "$controlfolder/mod_${CFW_NAME}.txt" ]; then
    . "$controlfolder/mod_${CFW_NAME}.txt" >/dev/null 2>&1
  fi
  get_controls >/dev/null 2>&1
fi
directory=${directory:-roms}
ESUDO=${ESUDO:-sudo}

PORTS_DIR="/$directory/ports"
APP_DIR="$PORTS_DIR/criptos"
mkdir -p "$APP_DIR" 2>/dev/null

LOG="$APP_DIR/log.txt"
[ -f "$LOG" ] && mv -f "$LOG" "$LOG.old" 2>/dev/null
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
  dialog --timeout 30 --title "Criptos" --msgbox \
"Python 3 nao encontrado neste sistema.\n\nSem ele o app nao pode rodar." $H $W
  printf "\033c" > /dev/tty0 2>/dev/null
  exit 1
fi

if [ ! -f "$APP_DIR/cripto.py" ]; then
  dialog --timeout 30 --title "Criptos" --msgbox \
"Arquivo cripto.py nao encontrado em:\n\n/roms/ports/criptos/" $H $W
  printf "\033c" > /dev/tty0 2>/dev/null
  exit 1
fi

# sem gptokeyb: o painel le /dev/input/event* (evdev) direto.
# IMPORTANTE (30/11): o evdev e' a fonte CORRETA; o js0 repetia o D-pad com
# numeros de botao errados (CIMA -> "back", fechava o app). O js* so e' usado
# como fallback quando nao existe evdev do controle.

# ---------- anti-screensaver (somente enquanto o app esta aberto) ----------
# O Criptos e' relogio/ticker: nao pode sair sozinho nem deixar o ES mostrar
# os videos do protetor de tela. Duas medidas:
#   1) es_settings.cfg: ScreenSaverBehavior = "black" (sem video), com backup;
#      o arquivo original volta quando o app encerrar;
#   2) keepalive.py: teclado virtual que envia KEY_UNKNOWN (240) de tempos em
#      tempos. O entrada.py ignora esse codigo; o ES nao.
# Coloque `anti_saver=0` em config.txt para desativar.
ANTI_SAVER=1
if grep -q '^anti_saver=' "$APP_DIR/config.txt" 2>/dev/null; then
  ANTI_SAVER=$(grep '^anti_saver=' "$APP_DIR/config.txt" | tail -n1 | cut -d= -f2 | tr -cd '01')
  [ -n "$ANTI_SAVER" ] || ANTI_SAVER=1
fi

ESCFG="${HOME:-/home/ark}/.emulationstation/es_settings.cfg"
[ -f "$ESCFG" ] || ESCFG="/home/ark/.emulationstation/es_settings.cfg"
SS_BAK="$APP_DIR/es_settings.cfg.cripto-bak"

restaura_screensaver() {
  [ -f "$SS_BAK" ] || return 0
  if [ -w "$ESCFG" ]; then
    cp -f "$SS_BAK" "$ESCFG" 2>/dev/null
  else
    $ESUDO cp -f "$SS_BAK" "$ESCFG" 2>/dev/null
  fi
  $ESUDO chown --reference="$SS_BAK" "$ESCFG" 2>/dev/null
  rm -f "$SS_BAK" 2>/dev/null
}

KA_PID=""
if [ "$ANTI_SAVER" = "1" ]; then
  restaura_screensaver                 # recupera execucao anterior interrompida
  if [ -f "$ESCFG" ]; then
    if cp -f "$ESCFG" "$SS_BAK" 2>/dev/null; then
      if [ -w "$ESCFG" ]; then
        sed -i 's|name="ScreenSaverBehavior" value="[^"]*"|name="ScreenSaverBehavior" value="black"|' "$ESCFG" 2>/dev/null
      else
        $ESUDO sed -i 's|name="ScreenSaverBehavior" value="[^"]*"|name="ScreenSaverBehavior" value="black"|' "$ESCFG" 2>/dev/null
      fi
      log "screensaver de video desligado enquanto o app roda"
    else
      log "nao consegui alterar $ESCFG (segue com o screensaver do sistema)"
    fi
  fi
  if [ -f "$APP_DIR/keepalive.py" ]; then
    $ESUDO chmod 666 /dev/uinput 2>/dev/null
    "$PY" "$APP_DIR/keepalive.py" 30 >>"$LOG" 2>&1 &
    KA_PID=$!
    log "keepalive anti-screensaver iniciado (pid $KA_PID)"
  fi
else
  log "anti-saver desativado (anti_saver=0)"
fi

# stdout vai para o log; stderr PRECISA ficar na tty (o painel desenha nela)
RC=0
if [ -c /dev/fb0 ] && [ -f "$APP_DIR/tela.py" ]; then
  "$PY" "$APP_DIR/tela.py" >>"$LOG"
  RC=$?
  # se o framebuffer falhar, cai para a interface de texto
  if [ "$RC" -ne 0 ] && { [ -f "$APP_DIR/erro_tela.txt" ] || [ "$RC" -eq 139 ]; }; then
    log "tela grafica falhou: $(cat "$APP_DIR/erro_tela.txt" 2>/dev/null)"
    "$PY" "$APP_DIR/cripto.py" >>"$LOG"
    RC=$?
  fi
else
  "$PY" "$APP_DIR/cripto.py" >>"$LOG"
  RC=$?
fi
log "cripto.py saiu com codigo $RC"

if [ "$RC" != "0" ]; then
  dialog --timeout 20 --title "Criptos" --msgbox \
"O aplicativo encerrou com erro (codigo $RC).\n\nDetalhes em:\n/roms/ports/criptos/log.txt" 12 $W
fi

if [ -n "$KA_PID" ]; then
  kill "$KA_PID" 2>/dev/null
  log "keepalive encerrado"
fi
restaura_screensaver

sync
[ -n "$ESUDO" ] && $ESUDO systemctl restart oga_events >/dev/null 2>&1 &
printf "\033c" > /dev/tty0 2>/dev/null
exit 0
