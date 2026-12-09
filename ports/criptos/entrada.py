#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Le os botoes fisicos do console R36S.

O gamepad interno aparece em DOIS lugares ao mesmo tempo:
  - /dev/input/js0      (API de joystick - o ES nao consegue bloquear)
  - /dev/input/event2   (evdev)
Por isso cada aperto chegava duas vezes.

MEDIDO no aparelho (splash.log/entrada_debug.txt): no js0 o D-pad NAO usa
o mesmo mapa do evdev. Seta CIMA virava "back" (fechava o app!) e seta
BAIXO virava "logs"; a copia chegava junto com o evdev (que estava certo) e,
quando o js0 era lido primeiro, a acao correta era DESCARTADA -> tecla
"nao responde".

Agora:
  0) se existe evdev do controle (GO-Super/odroidgo3), o js* NAO e' aberto;
  1) todos os dispositivos prontos sao lidos na MESMA chamada;
  2) a acao e' deduplicada pelo HORARIO DO EVENTO (nao pelo horario da
     leitura), com janela curta de 0,15 s.
"""

import os
import re
import glob
import time
import struct
import select

ARQ = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'entrada_debug.txt')

# Codigos evdev (event*) -> acao  (layout Anbernic: A na direita, B embaixo)
MAPA = {
    1: 'back',       # KEY_ESC
    28: 'enter',     # KEY_ENTER
    57: 'enter',     # KEY_SPACE
    103: 'up',       # KEY_UP
    108: 'down',     # KEY_DOWN
    105: 'left',     # KEY_LEFT
    106: 'right',    # KEY_RIGHT
    304: 'back',     # BTN_SOUTH = B (embaixo)
    305: 'enter',    # BTN_EAST  = A (direita)
    # D-pad como KEY_DPAD_* (odroidgo3-keys / alguns drivers):
    544: 'up',       # KEY_DPAD_UP
    545: 'down',     # KEY_DPAD_DOWN
    546: 'left',     # KEY_DPAD_LEFT
    547: 'right',    # KEY_DPAD_RIGHT
    # TRIGGER_HAPPY: SELECT/START/L3/R3/FN tambem chegam aqui no R36S
    704: 'back',     # KEY_TRIGGER_HAPPY1 / SELECT TRIG1
    705: 'logs',     # KEY_TRIGGER_HAPPY2 / START TRIG2
    307: 'relmais',  # BTN_NORTH = X (cima)
    308: 'relmenos', # BTN_WEST  = Y (esquerda)
    310: 'tema',     # BTN_TL / L1
    311: 'tema',     # BTN_TR / R1
    312: 'tempo',    # BTN_TL2 / L2
    313: 'tempo',    # BTN_TR2 / R2
    314: 'back',     # BTN_SELECT
    315: 'logs',     # BTN_START
    288: 'enter',    # BTN_TRIGGER
    289: 'back',     # BTN_THUMB
}

EIXOS = {0: 'x', 1: 'y', 16: 'hat_x', 17: 'hat_y'}

# Indices da API de joystick (js*) -> acao
BOTOES_JS = {
    0: 'back',       # B (embaixo)
    1: 'enter',      # A (direita)
    2: 'relmais',    # X (cima)
    3: 'relmenos',   # Y (esquerda)
    4: 'tema',       # L1
    5: 'tema',       # R1
    6: 'tempo',      # L2
    7: 'tempo',      # R2
    8: 'back',       # SELECT
    9: 'logs',       # START
}

# Eixos da API de joystick que funcionam como D-pad / analogico esquerdo
EIXOS_JS = {0: 'x', 1: 'y', 4: 'hat_x', 5: 'hat_y', 6: 'hat_x', 7: 'hat_y'}

# Mesma acao repetida dentro dessa janela = copia do outro dispositivo
JANELA = 0.15


def depurar(txt):
    try:
        with open(ARQ, 'a') as f:
            f.write(time.strftime('%H:%M:%S') + ' ' + str(txt) + '\n')
    except Exception:
        pass


def nomes_por_handle():
    """Le /proc/bus/input/devices e devolve {handle: nome}."""
    saida = {}
    try:
        txt = open('/proc/bus/input/devices', errors='replace').read()
    except Exception:
        return saida
    for bloco in txt.split('\n\n'):
        m = re.search(r'N: Name="([^"]*)"', bloco)
        h = re.search(r'H: Handlers=(.*)', bloco)
        if not m or not h:
            continue
        for handle in h.group(1).split():
            saida[handle] = m.group(1)
    return saida


class Entrada:
    def __init__(self):
        self.ev = []        # (fd, path)
        self.js = []        # (fd, path)
        self.nomes = []
        self.antes = {}
        self.antes_js = {}
        self.offset = {}    # fd -> menor atraso de leitura observado
        self.ultimo_q = 0.0
        self.ultima_acao = ''
        handles = nomes_por_handle()

        # ---- 1) evdev (GO-Super / teclado interno) = fonte CORRETA
        for path in sorted(glob.glob('/dev/input/event*')):
            nome = handles.get(os.path.basename(path), '')
            if not any(x in nome for x in ('GO-Super', 'odroidgo3')):
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except Exception:
                continue
            self.ev.append((fd, path))
            self.nomes.append('%s (%s)' % (nome or '?', os.path.basename(path)))
            depurar('ev aberto: %s' % self.nomes[-1])

        # ---- 2) API de joystick SO como fallback (sem evdev)
        #      no R36S o js0 repete o D-pad com numeros de botao errados:
        #      CIMA -> 0 ("back"), BAIXO -> 9 ("logs"). Isso fechava o app e
        #      fazia a tecla correta ser descartada quando o js vinha primeiro.
        if not self.ev:
            for path in sorted(glob.glob('/dev/input/js*')):
                nome = handles.get(os.path.basename(path), '')
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                except Exception:
                    continue
                self.js.append((fd, path))
                self.nomes.append('%s (%s)' % (nome or '?', os.path.basename(path)))
                depurar('js aberto (fallback): %s' % self.nomes[-1])

        # descarta eventos antigos (o A que abriu o app, por exemplo)
        self.limpa()

    # ------------------------------------------------------------------
    def limpa(self):
        for fd, _ in self.ev + self.js:
            try:
                while os.read(fd, 24 * 64):
                    pass
            except Exception:
                pass

    def _aceita(self, acao, quando, fonte='?'):
        agora = time.time()
        if not quando or quando > agora:
            quando = agora
        ultimo_q = getattr(self, 'ultimo_q', 0.0)
        # copia do MESMO aperto vinda do outro dispositivo: mesmo horario
        # de evento, mesmo que a leitura aconteca muito depois.
        if acao == self.ultima_acao and quando - ultimo_q < JANELA:
            return None
        self.ultima_acao = acao
        self.ultimo_q = quando
        depurar('acao=%s (%s)' % (acao, fonte))
        return acao

    def _quando(self, fd, bruto, agora):
        """Converte o horario do evento para o nosso relogio (time.time).

        Guarda o MENOR atraso de leitura ja visto: leituras atrasadas nao
        estragam a calibracao.
        """
        if bruto <= 0:
            return agora
        atraso = agora - bruto
        if fd not in self.offset or atraso < self.offset[fd]:
            self.offset[fd] = atraso
        return bruto + self.offset[fd]

    def _dir(self, valor, hat):
        limite = 1 if hat else 16000
        if valor > limite:
            return 'mais'
        if valor < -limite:
            return 'menos'
        return 'centro'

    # ------------------------------------------------------------------
    def ler(self):
        fds = [x[0] for x in self.ev] + [x[0] for x in self.js]
        if not fds:
            return None
        try:
            prontos = select.select(fds, [], [], 0.03)[0]
        except Exception:
            return None

        # Le TODOS os dispositivos prontos nesta chamada: as duas copias
        # do mesmo aperto (js0 + event2) sao vistas juntas.
        acao_final = None
        for fd in prontos:
            try:
                data = os.read(fd, 24 * 64)
            except Exception:
                continue
            if not data:
                continue
            agora = time.time()

            if any(fd == x[0] for x in self.ev):
                # ---------- evdev ----------
                eventos = []
                for off in range(0, len(data) - 23, 24):
                    s, u, tipo, code, val = struct.unpack('QQHHi', data[off:off + 24])
                    eventos.append((s + u / 1000000.0, tipo, code, val))
                for bruto, tipo, code, val in eventos:
                    if tipo == 1:                       # EV_KEY
                        chave = (fd, code)
                        if val == 1 and self.antes.get(chave) != 1:
                            self.antes[chave] = 1
                            acao = MAPA.get(code)
                            if acao:
                                r = self._aceita(acao, self._quando(fd, bruto, agora), 'ev')
                                if r and acao_final is None:
                                    acao_final = r
                        elif val == 0:
                            self.antes[chave] = 0
                    elif tipo == 3 and code in EIXOS:   # EV_ABS
                        eixo = EIXOS[code]
                        chave = (fd, code)
                        if code >= 16:
                            estado = self._dir(val, True)
                        else:
                            estado = ('mais' if val > 192 else
                                      ('menos' if val < 64 else 'centro'))
                        anterior = self.antes.get(chave, 'centro')
                        self.antes[chave] = estado
                        if estado == anterior or estado == 'centro':
                            continue
                        if eixo in ('y', 'hat_y'):
                            acao = 'down' if estado == 'mais' else 'up'
                        else:
                            acao = 'right' if estado == 'mais' else 'left'
                        r = self._aceita(acao, self._quando(fd, bruto, agora), 'ev')
                        if r and acao_final is None:
                            acao_final = r
                continue

            # ---------- joystick (js*) ----------
            eventos = []
            for off in range(0, len(data) - 7, 8):
                t, val, tipo, num = struct.unpack('IhBB', data[off:off + 8])
                eventos.append((t / 1000.0, tipo & 0x7F, num, val))
            for bruto, tipo, num, val in eventos:
                chave = (fd, num)
                if tipo == 1:           # botao
                    if val == 1 and self.antes_js.get(chave) != 1:
                        self.antes_js[chave] = 1
                        acao = BOTOES_JS.get(num)
                        if acao:
                            r = self._aceita(acao, self._quando(fd, bruto, agora), 'js')
                            if r and acao_final is None:
                                acao_final = r
                    elif val == 0:
                        self.antes_js[chave] = 0
                    continue

                if tipo == 2 and num in EIXOS_JS:   # eixo
                    eixo = EIXOS_JS[num]
                    hat = eixo.startswith('hat')
                    estado = self._dir(val, hat)
                    anterior = self.antes_js.get(chave, 'centro')
                    self.antes_js[chave] = estado
                    if estado == anterior or estado == 'centro':
                        continue
                    if eixo in ('y', 'hat_y'):
                        acao = 'down' if estado == 'mais' else 'up'
                    else:
                        acao = 'right' if estado == 'mais' else 'left'
                    r = self._aceita(acao, self._quando(fd, bruto, agora), 'js')
                    if r and acao_final is None:
                        acao_final = r
        return acao_final

    def fecha(self):
        for fd, _ in self.ev + self.js:
            try:
                os.close(fd)
            except Exception:
                pass
        self.ev = []
        self.js = []
