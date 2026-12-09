#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Painel grafico de precos para R36S - estilo dispositivo de cripto.
Desenha direto no /dev/fb0 (sem X, sem dialog).

Botoes (somente os fisicos do console, layout Anbernic):
  A (direita) ... atualiza os precos agora
  B (baixo) ..... sai do aplicativo
  X (cima) ...... aumenta o relogio
  Y (esquerda) .. diminui o relogio
  R1 / L1 ....... troca o tema
  R2 / L2 ....... troca o intervalo de atualizacao
  START ......... mostra os logs na tela
  D-pad/analog .. rola os logs

Temas: classico, verde, azul, vermelho, branco (velas),
       so preco, ticker, painel, duplo, terminal, relogio

Configuracoes ficam em config.txt (edivel no PC):
  intervalo=30      segundos entre atualizacoes (5 a 300)
  tema=classico     veja a lista acima
  relogio_tam=3     tamanho do relogio (2 a 6)
  anti_saver=1      1 = impede o screensaver de video do ES (launcher)

O relogio e' atualizado 1x por segundo mesmo sem apertar botao. O app NAO
sai sozinho depois de um tempo: use B para voltar ao menu.
"""

import os
import sys
import ssl
import json
import time
import fcntl
import struct
import select
import threading
import urllib.request

APP = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(APP, 'config.txt')
DADOS = os.path.join(APP, 'dados.json')
GRAFICO = os.path.join(APP, 'grafico.json')
DEBUG = os.path.join(APP, 'tela_debug.txt')

# ------------------------------------------------------------ fonte 5x7
F = {
 '0': (0x0E,0x11,0x13,0x15,0x19,0x11,0x0E),
 '1': (0x04,0x0C,0x04,0x04,0x04,0x04,0x0E),
 '2': (0x0E,0x11,0x01,0x02,0x04,0x08,0x1F),
 '3': (0x1F,0x02,0x04,0x02,0x01,0x11,0x0E),
 '4': (0x02,0x06,0x0A,0x12,0x1F,0x02,0x02),
 '5': (0x1F,0x10,0x1E,0x01,0x01,0x11,0x0E),
 '6': (0x06,0x08,0x10,0x1E,0x11,0x11,0x0E),
 '7': (0x1F,0x01,0x02,0x04,0x08,0x08,0x08),
 '8': (0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E),
 '9': (0x0E,0x11,0x11,0x0F,0x01,0x02,0x0C),
 'A': (0x0E,0x11,0x11,0x1F,0x11,0x11,0x11),
 'B': (0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E),
 'C': (0x0F,0x10,0x10,0x10,0x10,0x10,0x0F),
 'D': (0x1E,0x11,0x11,0x11,0x11,0x11,0x1E),
 'E': (0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F),
 'F': (0x1F,0x10,0x10,0x1E,0x10,0x10,0x10),
 'G': (0x0F,0x10,0x10,0x17,0x11,0x11,0x0F),
 'H': (0x11,0x11,0x11,0x1F,0x11,0x11,0x11),
 'I': (0x0E,0x04,0x04,0x04,0x04,0x04,0x0E),
 'J': (0x07,0x02,0x02,0x02,0x02,0x12,0x0C),
 'K': (0x11,0x12,0x14,0x18,0x14,0x12,0x11),
 'L': (0x10,0x10,0x10,0x10,0x10,0x10,0x1F),
 'M': (0x11,0x1B,0x15,0x15,0x11,0x11,0x11),
 'N': (0x11,0x19,0x15,0x13,0x11,0x11,0x11),
 'O': (0x0E,0x11,0x11,0x11,0x11,0x11,0x0E),
 'P': (0x1E,0x11,0x11,0x1E,0x10,0x10,0x10),
 'Q': (0x0E,0x11,0x11,0x11,0x15,0x12,0x0D),
 'R': (0x1E,0x11,0x11,0x1E,0x14,0x12,0x11),
 'S': (0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E),
 'T': (0x1F,0x04,0x04,0x04,0x04,0x04,0x04),
 'U': (0x11,0x11,0x11,0x11,0x11,0x11,0x0E),
 'V': (0x11,0x11,0x11,0x11,0x11,0x0A,0x04),
 'W': (0x11,0x11,0x11,0x15,0x15,0x1B,0x11),
 'X': (0x11,0x11,0x0A,0x04,0x0A,0x11,0x11),
 'Y': (0x11,0x11,0x0A,0x04,0x04,0x04,0x04),
 'Z': (0x1F,0x01,0x02,0x04,0x08,0x10,0x1F),
 '+': (0x00,0x04,0x04,0x1F,0x04,0x04,0x00),
 '-': (0x00,0x00,0x00,0x1F,0x00,0x00,0x00),
 '.': (0x00,0x00,0x00,0x00,0x00,0x0C,0x0C),
 ',': (0x00,0x00,0x00,0x00,0x0C,0x0C,0x06),
 '%': (0x19,0x1A,0x02,0x04,0x08,0x0B,0x13),
 '/': (0x01,0x02,0x02,0x04,0x08,0x08,0x10),
 ':': (0x00,0x0C,0x0C,0x00,0x0C,0x0C,0x00),
 '$': (0x04,0x0F,0x14,0x0E,0x05,0x1E,0x04),
 '(': (0x02,0x04,0x08,0x08,0x08,0x04,0x02),
 ')': (0x08,0x04,0x02,0x02,0x02,0x04,0x08),
 ' ': (0,0,0,0,0,0,0),
}

PRETO = (0, 0, 0)
BRANCO = (235, 235, 235)
CINZA = (110, 110, 110)
CINZA2 = (45, 45, 45)
VERDE = (60, 220, 90)
VERMELHO = (240, 70, 70)
FUNDO = (12, 12, 12)

TEMAS = {
    # ---- layout de velas, so muda a cor
    'classico': {'nome': 'CLASSICO', 'layout': 'candles', 'cab': (255, 165, 0),
                 'cabtxt': PRETO, 'preco': (255, 215, 30), 'borda': (255, 165, 0)},
    'verde':    {'nome': 'VERDE', 'layout': 'candles', 'cab': (40, 170, 90),
                 'cabtxt': BRANCO, 'preco': (190, 255, 180), 'borda': (60, 220, 90)},
    'azul':     {'nome': 'AZUL', 'layout': 'candles', 'cab': (35, 110, 210),
                 'cabtxt': BRANCO, 'preco': (120, 210, 255), 'borda': (60, 150, 255)},
    'vermelho': {'nome': 'VERMELHO', 'layout': 'candles', 'cab': (190, 45, 45),
                 'cabtxt': BRANCO, 'preco': (255, 205, 90), 'borda': (240, 70, 70)},
    'branco':   {'nome': 'BRANCO', 'layout': 'candles', 'cab': (200, 200, 200),
                 'cabtxt': PRETO, 'preco': (255, 255, 255), 'borda': (220, 220, 220)},

    # ---- layouts diferentes
    'preco':    {'nome': 'SO PRECO', 'layout': 'preco', 'cab': (255, 165, 0),
                 'cabtxt': PRETO, 'preco': (255, 215, 30), 'borda': (255, 165, 0)},
    'ticker':   {'nome': 'TICKER', 'layout': 'ticker', 'cab': (18, 18, 18),
                 'cabtxt': (255, 215, 30), 'preco': (255, 215, 30), 'borda': (255, 165, 0)},
    'painel':   {'nome': 'PAINEL', 'layout': 'painel', 'cab': (25, 40, 70),
                 'cabtxt': BRANCO, 'preco': (120, 210, 255), 'borda': (60, 150, 255)},
    'duplo':    {'nome': 'DUPLO', 'layout': 'duplo', 'cab': (30, 30, 30),
                 'cabtxt': BRANCO, 'preco': (255, 255, 255), 'borda': (200, 200, 200)},
    'terminal': {'nome': 'TERMINAL', 'layout': 'terminal', 'cab': (0, 0, 0),
                 'cabtxt': (0, 255, 120), 'preco': (0, 255, 120), 'borda': (0, 140, 70)},
    'relogio':  {'nome': 'RELOGIO', 'layout': 'relogio', 'cab': (15, 15, 35),
                 'cabtxt': (200, 200, 255), 'preco': (255, 255, 255), 'borda': (90, 90, 200)},
}
ORDEM_TEMAS = ['classico', 'verde', 'azul', 'vermelho', 'branco',
               'preco', 'ticker', 'painel', 'duplo', 'terminal', 'relogio']
INTERVALOS = [5, 10, 30, 60, 120, 300]


def depurar(txt):
    try:
        with open(DEBUG, 'a') as f:
            f.write(time.strftime('%H:%M:%S') + ' ' + str(txt) + '\n')
    except Exception:
        pass


def carrega_cfg():
    cfg = {'intervalo': 30, 'tema': 'classico', 'relogio_tam': 3}
    lido = {}
    try:
        for line in open(CONFIG, errors='replace'):
            if '=' in line:
                k, v = line.strip().split('=', 1)
                lido[k.strip()] = v.strip()
    except Exception:
        pass

    if lido.get('tema') in TEMAS:
        cfg['tema'] = lido['tema']
    try:
        cfg['intervalo'] = int(lido.get('intervalo', 30))
    except Exception:
        cfg['intervalo'] = 30
    if cfg['intervalo'] not in INTERVALOS:
        cfg['intervalo'] = 30

    # relogio_tam = 2..6. Aceita o formato antigo relogio=normal/grande.
    v = lido.get('relogio_tam')
    if v is None:
        v = 5 if lido.get('relogio') == 'grande' else 3
    try:
        v = int(v)
    except Exception:
        v = 3
    cfg['relogio_tam'] = max(2, min(6, v))
    return cfg


def salva_cfg(cfg):
    try:
        with open(CONFIG, 'w') as f:
            f.write('intervalo=%s\n' % cfg['intervalo'])
            f.write('tema=%s\n' % cfg['tema'])
            f.write('relogio_tam=%s\n' % cfg['relogio_tam'])
    except Exception as e:
        depurar('erro ao salvar config: %s' % e)


# ------------------------------------------------------------ framebuffer
class Tela:
    def __init__(self):
        self.fd = os.open('/dev/fb0', os.O_RDWR)
        vi = fcntl.ioctl(self.fd, 0x4600, b'\x00' * 160)
        self.w, self.h = struct.unpack_from('<II', vi, 0)
        self.bpp = struct.unpack_from('<I', vi, 24)[0]
        # fb_var_screeninfo: red.offset=32, green.offset=44, blue.offset=56.
        # (28 e' grayscale e 60 e' blue.length - era o que estava sendo lido,
        # por isso o vermelho saia azul e os temas nao batiam com o nome.)
        ro = struct.unpack_from('<I', vi, 32)[0]
        go = struct.unpack_from('<I', vi, 44)[0]
        bo = struct.unpack_from('<I', vi, 56)[0]
        # sanidade: se vier algo impossivel, usa o padrao BGRA do R36S
        if (ro > 24 or go > 24 or bo > 24 or len({ro, go, bo}) < 3):
            depurar('offsets invalidos (%d,%d,%d): usando 16/8/0' % (ro, go, bo))
            ro, go, bo = 16, 8, 0
        self.bytes = max(2, self.bpp // 8)
        self.ro, self.go, self.bo = ro, go, bo
        self.stride = self.w
        self.buf = bytearray(self.stride * self.h * self.bytes)
        depurar('fb %dx%d bpp=%d bytes=%d ro=%d go=%d bo=%d' %
                (self.w, self.h, self.bpp, self.bytes, ro, go, bo))

    def cor(self, c):
        r, g, b = c
        if self.bpp == 16:
            return ((r >> 3) << self.ro) | ((g >> 2) << self.go) | ((b >> 3) << self.bo)
        return (r << self.ro) | (g << self.go) | (b << self.bo)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.w, int(x + w)), min(self.h, int(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        chunk = self.cor(c).to_bytes(self.bytes, 'little') * (x1 - x0)
        for yy in range(y0, y1):
            off = (yy * self.stride + x0) * self.bytes
            self.buf[off:off + len(chunk)] = chunk

    def vline(self, x, y0, y1, c):
        self.rect(x, min(y0, y1), 1, abs(y1 - y0) + 1, c)

    def glyph(self, ch, x, y, s, c):
        rows = F.get(str(ch).upper(), F[' '])
        for ry, bits in enumerate(rows):
            for rx in range(5):
                if bits & (1 << (4 - rx)):
                    self.rect(x + rx * s, y + ry * s, s, s, c)

    def texto(self, x, y, s, scale, c):
        for i, ch in enumerate(str(s)):
            self.glyph(ch, x + i * 6 * scale, y, scale, c)
        return x + len(str(s)) * 6 * scale

    def centro(self, y, s, scale, c):
        larg = len(str(s)) * 6 * scale
        self.texto(max(0, (self.w - larg) // 2), y, s, scale, c)

    def limpa(self, c=FUNDO):
        self.rect(0, 0, self.w, self.h, c)

    def mostra(self):
        os.lseek(self.fd, 0, os.SEEK_SET)
        vista = memoryview(self.buf)
        escrito = 0
        while escrito < len(vista):
            n = os.write(self.fd, vista[escrito:])
            if n <= 0:
                break
            escrito += n

    def fecha(self):
        os.close(self.fd)


# ------------------------------------------------------------ teclado
def le_char(timeout=0.2):
    try:
        if select.select([0], [], [], timeout)[0]:
            return sys.stdin.read(1)
    except Exception:
        pass
    return ''


_PEND = ''
_PEND_T = 0.0
_ULTIMA = ''
_ULTIMA_T = 0.0


def _tecla(k):
    """Uma tecla por pressionar: debounce + limpa duplicatas na fila."""
    global _ULTIMA, _ULTIMA_T
    if not k:
        return None
    agora = time.time()
    if k == _ULTIMA and agora - _ULTIMA_T < 0.25:
        return None
    _ULTIMA, _ULTIMA_T = k, agora
    # sem limpeza de fila: isso comia os bytes '[' / 'A' das setas seguintes
    return k


def le_tecla_tty():
    """Fallback: maquina de estados ESC [ A/B via teclado."""
    global _PEND, _PEND_T
    agora = time.time()

    # ESC isolado e' ignorado: alguns controles enviam ESC solto e isso
    # fechava o app. Para sair use o menu (A -> SAIR DO APLICATIVO).
    if _PEND == '\x1b' and agora - _PEND_T > 1.0:
        _PEND = ''
        depurar('ESC isolado ignorado')
        return None

    ch = le_char(0.05)
    if not ch:
        return None

    if ch == '\x1b':
        _PEND, _PEND_T = '\x1b', agora
        depurar('byte ESC recebido')
        return None

    if _PEND == '\x1b':
        _PEND = ''
        if ch == '[':
            _PEND, _PEND_T = '\x1b[', agora
            return None
        if ch == '\x1b':
            # dois ESC seguidos: continua esperando a sequencia
            _PEND, _PEND_T = '\x1b', agora
            return None
        # ESC seguido de outra coisa: nao e seta, ignora
        return None

    if _PEND == '\x1b[':
        _PEND = ''
        mapa = {'A': 'up', 'B': 'down', 'C': 'right', 'D': 'left'}
        if ch in mapa:
            depurar('seq ESC [ %s' % ch)
            return _tecla(mapa[ch])
        return None

    if ch in ('\r', '\n'):
        return _tecla('enter')
    if ch in ('w', 'W'):
        return _tecla('up')
    if ch in ('s', 'S'):
        return _tecla('down')
    return None   # byte desconhecido do teclado HID: ignora




# leitura direta do gamepad (evita conflito HID joystick + teclado + gptokeyb)
_ENTRADA = None


def le_tecla():
    # Fonte unica: eventos brutos do gamepad. Sem teclado virtual, sem ESC.
    if _ENTRADA is not None:
        return _ENTRADA.ler()
    return None


def loga_tecla(k):
    if k:
        depurar('tecla=%s' % k)


# ------------------------------------------------------------ dados
def http_json(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    ctx = None
    try:
        ctx = ssl._create_unverified_context()
    except Exception:
        pass
    try:
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return json.loads(r.read(2000000).decode('utf-8', 'replace'))
    except Exception as e:
        depurar('http erro: %s' % str(e)[:120])
        return None


def carrega_dados():
    try:
        with open(DADOS) as f:
            return json.load(f)
    except Exception:
        return None


def salva_dados(d):
    # escrita atomica: se o cartao for retirado, o arquivo nao fica vazio
    tmp = DADOS + '.tmp'
    try:
        with open(tmp, 'w') as f:
            json.dump(d, f)
        os.replace(tmp, DADOS)
    except Exception:
        try:
            os.remove(tmp)
        except Exception:
            pass


def pega_dados(precisa_chart):
    atual = carrega_dados() or {}
    url = ('https://api.coingecko.com/api/v3/simple/price?ids=bitcoin'
           '&vs_currencies=usd,brl&include_24hr_change=true')
    d = http_json(url) or {}
    btc = d.get('bitcoin') or {}
    cache = True
    if btc.get('usd'):
        cache = False
        atual.update({'usd': btc.get('usd'), 'brl': btc.get('brl'),
                      'chg': btc.get('usd_24h_change'), 'hora': time.time()})

    prices = []
    if precisa_chart or not atual.get('prices'):
        chart = http_json('https://api.coingecko.com/api/v3/coins/bitcoin/'
                          'market_chart?vs_currency=usd&days=7') or {}
        if chart.get('prices'):
            prices = chart['prices'][-400:]
            atual['prices'] = prices
            atual['chart_hora'] = time.time()
            try:
                open(GRAFICO, 'w').write(json.dumps({'prices': prices}))
            except Exception:
                pass
        else:
            prices = atual.get('prices') or []
    else:
        prices = atual.get('prices') or []

    if atual:
        salva_dados(atual)
    return atual, prices, cache


# ------------------------------------------------------------ desenho
def num_cur(v):
    s = ('%0.2f' % float(v)).split('.')
    a = s[0]
    g = []
    while a:
        g.insert(0, a[-3:])
        a = a[:-3]
    return '.'.join(g) + '.' + s[1]


def velas(t, prices, x, y, w, h):
    if not prices or w < 20:
        return
    nn = min(70, max(20, w // 8))
    step = max(1, len(prices) // nn)
    candles = []
    for i in range(0, len(prices) - step, step):
        grupo = [float(p[1]) for p in prices[i:i + step]]
        if grupo:
            candles.append((grupo[0], max(grupo), min(grupo), grupo[-1]))
    if len(candles) < 2:
        return
    lo = min(c[2] for c in candles)
    hi = max(c[1] for c in candles)
    rng = max(hi - lo, 0.000001)
    bw = max(2, w // len(candles) - 1)
    for k in range(1, 4):
        t.rect(x, y + h * k // 4, w, 1, CINZA2)
    for i, (o, maxv, minv, cl) in enumerate(candles):
        cx = x + i * (w // len(candles))
        c = VERDE if cl >= o else VERMELHO
        ymax = y + int((hi - maxv) / rng * (h - 4)) + 2
        ymin = y + int((hi - minv) / rng * (h - 4)) + 2
        yo = y + int((hi - o) / rng * (h - 4)) + 2
        yc = y + int((hi - cl) / rng * (h - 4)) + 2
        t.vline(cx + bw // 2, ymax, ymin, c)
        t.rect(cx, min(yo, yc), bw, max(2, abs(yc - yo)), c)


def desenha_loading(t, fase=0):
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = max(42, H // 10)
    t.rect(0, 0, W, cab, (255, 165, 0))
    t.texto(max(6, W // 40), 12, 'CRIPTOS', 4, PRETO)
    t.centro(max(70, H // 4), 'CARREGANDO' + '.' * (fase % 4), 4, (255, 215, 30))
    t.centro(max(150, H // 2), 'BTCUSDT - PRECOS', 2, CINZA)
    t.centro(H - 26, 'AGUARDE...', 2, CINZA)
    t.mostra()


def hora_txt():
    return time.strftime('%H:%M:%S')


def cabecalho(t, tema, cfg, titulo='BTCUSDT'):
    """Barra do topo: titulo a esquerda, relogio a direita (tamanho X/Y)."""
    W, H = t.w, t.h
    cab = max(46, H // 10)
    t.rect(0, 0, W, cab, tema['cab'])
    esc = 3 if len(titulo) <= 8 else 2
    t.texto(10, max(4, (cab - 7 * esc) // 2), titulo, esc, tema['cabtxt'])

    s = hora_txt()
    tam = max(2, min(6, int(cfg.get('relogio_tam', 3))))
    while len(s) * 6 * tam > W // 2 - 12 and tam > 2:
        tam -= 1
    x = W - len(s) * 6 * tam - 10
    y = max(2, (cab - 7 * tam) // 2)
    t.texto(x, y, s, tam, tema['cabtxt'])
    return cab


def selo_variacao(t, d, x, y, escala=2, centro=False):
    chg = d.get('chg')
    if chg is None:
        return
    s = ('+' if chg >= 0 else '-') + num_cur(abs(chg)) + '%'
    cor = VERDE if chg >= 0 else VERMELHO
    larg = len(s) * 6 * escala + 14
    alt = 7 * escala + 10
    if centro:
        x = max(4, (t.w - larg) // 2)
    t.rect(x, y, larg, alt, cor)
    t.texto(x + 7, y + 5, s, escala, PRETO)


def cache_txt(d, cache):
    if not cache:
        return ''
    try:
        return 'CACHE %ds  ' % int(time.time() - float(d.get('hora', 0)))
    except Exception:
        return 'CACHE  '


def rodape(t, cfg, cache, d):
    H = t.h
    t.centro(H - 44, 'R1/L1 TEMA   R2/L2 TEMPO   X Y RELOGIO', 2, CINZA)
    t.centro(H - 22, cache_txt(d, cache) + 'A ATUALIZAR   B SAIR', 2, CINZA)


def desenha_toast(t, texto):
    """Mensagem rapida na propria tela."""
    W, H = t.w, t.h
    y = max(100, H // 2)
    larg = len(texto) * 6 * 3 + 16
    x = max(0, (W - larg) // 2)
    t.rect(x, y - 12, min(larg, W), 46, (255, 165, 0))
    t.texto(x + 8, y, texto[:int((W - 16) / 18)], 3, PRETO)
    t.mostra()


def desenha_candles(t, d, prices, cfg, cache, tema):
    """Layout classico: preco grande + grafico de velas de 7 dias."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)

    usd, brl = d.get('usd'), d.get('brl')
    grande = num_cur(usd) if usd else 'SEM DADOS'
    tam = max(3, W // 105)
    while len(grande) * 6 * tam > W - 20 and tam > 2:
        tam -= 1
    t.centro(cab + 12, grande, tam, tema['preco'])
    t.centro(cab + 64, ('BRL ' + num_cur(brl)) if brl else 'BRL -', 2, BRANCO)
    selo_variacao(t, d, W - 170, cab + 58)

    gy = max(cab + 108, int(H * 0.36))
    gh = max(60, H - gy - 54)
    velas(t, prices, 8, gy + 2, W - 16, gh - 4)
    t.rect(6, gy, W - 12, 1, tema['borda'])
    rodape(t, cfg, cache, d)


def desenha_preco(t, d, prices, cfg, cache, tema):
    """Somente USD e BRL grandes, sem grafico."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)

    usd, brl = d.get('usd'), d.get('brl')
    grande = num_cur(usd) if usd else 'SEM DADOS'
    tam = max(4, W // 100)
    while len(grande) * 6 * tam > W - 20 and tam > 2:
        tam -= 1
    t.centro(cab + 40, grande, tam, tema['preco'])
    t.centro(cab + 130, ('BRL ' + num_cur(brl)) if brl else 'BRL -', 4, BRANCO)
    selo_variacao(t, d, 0, H - 130, 3, centro=True)
    rodape(t, cfg, cache, d)


def desenha_ticker(t, d, prices, cfg, cache, tema):
    """Preco gigante, selo grande e uma faixa fina de velas."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)

    usd, brl = d.get('usd'), d.get('brl')
    grande = num_cur(usd) if usd else 'SEM DADOS'
    tam = max(4, W // 95)
    while len(grande) * 6 * tam > W - 16 and tam > 2:
        tam -= 1
    t.centro(cab + 22, grande, tam, tema['preco'])
    selo_variacao(t, d, 0, cab + 96, 3, centro=True)
    t.centro(cab + 160, ('BRL ' + num_cur(brl)) if brl else 'BRL -', 3, BRANCO)

    gy = max(cab + 210, int(H * 0.58))
    gh = max(46, H - gy - 56)
    velas(t, prices, 12, gy, W - 24, gh)
    rodape(t, cfg, cache, d)


def desenha_painel_dash(t, d, prices, cfg, cache, tema):
    """Dashboard: USD e BRL lado a lado, estatisticas e grafico."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)
    usd, brl = d.get('usd'), d.get('brl')
    col = W // 2

    t.texto(16, cab + 12, 'USD', 2, CINZA)
    t.texto(col + 16, cab + 12, 'BRL', 2, CINZA)

    g1 = num_cur(usd) if usd else '-'
    tam = 4
    while len(g1) * 6 * tam > col - 32 and tam > 2:
        tam -= 1
    t.texto(16, cab + 36, g1, tam, tema['preco'])

    g2 = num_cur(brl) if brl else '-'
    tam2 = 4
    while len(g2) * 6 * tam2 > col - 32 and tam2 > 2:
        tam2 -= 1
    t.texto(col + 16, cab + 36, g2, tam2, BRANCO)
    t.rect(col - 1, cab + 12, 1, 84, CINZA2)

    selo_variacao(t, d, 0, cab + 104, 3, centro=True)

    if prices:
        lo = min(float(p[1]) for p in prices)
        hi = max(float(p[1]) for p in prices)
        t.texto(16, cab + 164, '7D MIN  ' + num_cur(lo), 2, CINZA)
        t.texto(16, cab + 190, '7D MAX  ' + num_cur(hi), 2, CINZA)

    gy = max(cab + 224, int(H * 0.62))
    gh = max(46, H - gy - 56)
    velas(t, prices, 10, gy, W - 20, gh)
    rodape(t, cfg, cache, d)


def desenha_duplo(t, d, prices, cfg, cache, tema):
    """Dois blocos grandes: USD em cima, BRL embaixo."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)
    usd, brl = d.get('usd'), d.get('brl')
    meio = cab + (H - cab - 56) // 2

    t.texto(16, cab + 10, 'USD', 3, CINZA)
    g1 = num_cur(usd) if usd else 'SEM DADOS'
    tam = 5
    while len(g1) * 6 * tam > W - 32 and tam > 2:
        tam -= 1
    t.centro(cab + 48, g1, tam, tema['preco'])
    selo_variacao(t, d, 0, cab + 106, 2, centro=True)

    t.rect(10, meio - 6, W - 20, 2, tema['borda'])

    t.texto(16, meio + 8, 'BRL', 3, CINZA)
    g2 = num_cur(brl) if brl else 'SEM DADOS'
    tam2 = 5
    while len(g2) * 6 * tam2 > W - 32 and tam2 > 2:
        tam2 -= 1
    t.centro(meio + 46, g2, tam2, BRANCO)
    rodape(t, cfg, cache, d)


def desenha_terminal(t, d, prices, cfg, cache, tema):
    """Estilo terminal: uma linha por informacao."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg, 'BTC / USDT')
    usd, brl, chg = d.get('usd'), d.get('brl'), d.get('chg')

    linhas = [('PRECO AGORA', CINZA, 2),
              ('USD  ' + (num_cur(usd) if usd else '-'), tema['preco'], 3),
              ('BRL  ' + (num_cur(brl) if brl else '-'), BRANCO, 3)]
    if chg is not None:
        s = ('+' if chg >= 0 else '-') + num_cur(abs(chg)) + '% 24H'
        linhas.append((s, VERDE if chg >= 0 else VERMELHO, 3))
    if prices:
        lo = min(float(p[1]) for p in prices)
        hi = max(float(p[1]) for p in prices)
        linhas.append(('7D MIN ' + num_cur(lo), CINZA, 2))
        linhas.append(('7D MAX ' + num_cur(hi), CINZA, 2))
    linhas.append(('ATUALIZADO ' + hora_txt(), CINZA, 2))

    y = cab + 14
    for texto, cor, esc in linhas:
        if y + 7 * esc > H - 56:
            break
        t.texto(16, y, texto, esc, cor)
        y += 7 * esc + 12
    rodape(t, cfg, cache, d)


def desenha_relogio(t, d, prices, cfg, cache, tema):
    """Relogio enorme no centro, precos abaixo."""
    W, H = t.w, t.h
    t.limpa(PRETO)
    cab = cabecalho(t, tema, cfg)
    usd, brl = d.get('usd'), d.get('brl')

    s = hora_txt()
    tam = max(4, min(9, int(cfg.get('relogio_tam', 3)) + 3))
    while len(s) * 6 * tam > W - 24 and tam > 3:
        tam -= 1
    y = cab + 20
    t.centro(y, s, tam, tema['preco'])
    y += 7 * tam + 18

    g1 = 'USD ' + (num_cur(usd) if usd else '-')
    esc = 3
    while len(g1) * 6 * esc > W - 24 and esc > 2:
        esc -= 1
    t.centro(y, g1, esc, BRANCO)
    y += 7 * esc + 16

    selo_variacao(t, d, 0, y, 2, centro=True)
    y += 24 + 14

    t.centro(y, 'BRL ' + (num_cur(brl) if brl else '-'), 2, CINZA)

    gy = max(y + 26, H - 180)
    gh = max(40, H - gy - 56)
    velas(t, prices, 16, gy, W - 32, gh)
    rodape(t, cfg, cache, d)


def desenha_painel(t, d, prices, cfg, cache, sem_input=False):
    tema = TEMAS.get(cfg.get('tema'), TEMAS['classico'])
    layout = tema.get('layout', 'candles')
    if layout == 'preco':
        return desenha_preco(t, d, prices, cfg, cache, tema)
    if layout == 'ticker':
        return desenha_ticker(t, d, prices, cfg, cache, tema)
    if layout == 'painel':
        return desenha_painel_dash(t, d, prices, cfg, cache, tema)
    if layout == 'duplo':
        return desenha_duplo(t, d, prices, cfg, cache, tema)
    if layout == 'terminal':
        return desenha_terminal(t, d, prices, cfg, cache, tema)
    if layout == 'relogio':
        return desenha_relogio(t, d, prices, cfg, cache, tema)
    return desenha_candles(t, d, prices, cfg, cache, tema)


# ------------------------------------------------------------ visualizador de logs
def tela_logs(t):
    """Le os logs na propria tela, sem tirar o cartao."""
    linhas = []
    for nome in ('tela_debug.txt', 'entrada_debug.txt', 'erro_tela.txt'):
        caminho = os.path.join(APP, nome)
        try:
            if os.path.exists(caminho):
                txt = open(caminho, errors='replace').read().splitlines()
                if txt:
                    linhas.append('--- ' + nome + ' ---')
                    linhas.extend(txt[-60:])
        except Exception:
            pass
    if not linhas:
        linhas = ['(sem logs ainda)']

    W, H = t.w, t.h
    top = 0
    while True:
        t.limpa(PRETO)
        cab = max(40, H // 10)
        t.rect(0, 0, W, cab, (255, 165, 0))
        t.texto(12, 12, 'LOGS - DEBUG', 4, PRETO)
        maxlin = max(8, (H - cab - 30) // 16)
        top = max(0, min(top, max(0, len(linhas) - maxlin)))
        for i, linha in enumerate(linhas[top:top + maxlin]):
            t.texto(6, cab + 8 + i * 16, str(linha)[:50], 2, BRANCO)
        t.centro(H - 22, 'SETAS ROLAM  B VOLTA', 2, CINZA)
        t.mostra()

        k = le_tecla()
        loga_tecla(k)
        if k == 'back':
            return
        if k in ('up', 'left'):
            top = max(0, top - 4)
        elif k in ('down', 'right'):
            top = min(max(0, len(linhas) - maxlin), top + 4)


# ------------------------------------------------------------ principal
def main():
    # _ENTRADA e' global: sem isso a atribuicao abaixo criava uma variavel
    # LOCAL e le_tecla() continuava vendo None -> nenhum botao funcionava.
    global _ENTRADA

    try:
        open(DEBUG, 'w').close()
    except Exception:
        pass
    cfg = carrega_cfg()
    try:
        t = Tela()
    except Exception as e:
        open(os.path.join(APP, 'erro_tela.txt'), 'w').write(str(e))
        return 2

    old = None
    can_raw = False
    try:
        import termios
        import tty
        old = termios.tcgetattr(0)
        tty.setcbreak(0)
        can_raw = True
    except Exception:
        pass

    # limpa logs de execucoes anteriores
    for nome in ('entrada_debug.txt', 'erro_tela.txt'):
        try:
            open(os.path.join(APP, nome), 'w').close()
        except Exception:
            pass

    # leitor dos botoes fisicos do console (unica fonte de entrada)
    try:
        from entrada import Entrada
        _ENTRADA = Entrada()
        for n in _ENTRADA.nomes:
            depurar('input: ' + n)
    except Exception as e:
        depurar('entrada indisponivel: %s' % e)
        _ENTRADA = None

    # se nenhum controle foi encontrado, nao deixa o app preso sem saida:
    # avisa na tela e volta para o menu
    if _ENTRADA is None or not _ENTRADA.nomes:
        depurar('NENHUM dispositivo de entrada encontrado')
        t.limpa(PRETO)
        t.centro(180, 'SEM CONTROLE', 4, (255, 80, 80))
        t.centro(240, 'NENHUM DISPOSITIVO DE ENTRADA', 2, BRANCO)
        t.centro(280, 'VOLTANDO AO MENU...', 2, CINZA)
        t.mostra()
        time.sleep(3)
        if can_raw and old is not None:
            try:
                import termios
                termios.tcsetattr(0, termios.TCSADRAIN, old)
            except Exception:
                pass
        try:
            _ENTRADA.fecha()
        except Exception:
            pass
        t.fecha()
        return 0

    # ---------------------------------------------------------------
    # Os dados sao baixados em uma thread separada. Antes, quando a
    # internet estava fora, o app ficava 25 s travado esperando o
    # CoinGecko e nenhum botao respondia.
    # ---------------------------------------------------------------
    inicial = carrega_dados() or {}
    estado = {'d': inicial,
              'prices': inicial.get('prices') or [],
              'cache': True,
              'versao': 0,
              'baixando': False}
    trava = threading.Lock()

    def baixar(precisa_chart):
        d = prices = None
        cache = True
        try:
            d, prices, cache = pega_dados(precisa_chart)
        except Exception as e:
            depurar('falha ao baixar: %s' % e)
        with trava:
            if d:
                estado['d'] = d
            if prices:
                estado['prices'] = prices
            estado['cache'] = cache
            estado['versao'] += 1
            estado['baixando'] = False
        depurar('download concluido cache=%s' % cache)

    def pede_baixar(precisa_chart):
        with trava:
            if estado['baixando']:
                return
            estado['baixando'] = True
        threading.Thread(target=baixar, args=(precisa_chart,), daemon=True).start()

    def instantaneo():
        with trava:
            return (estado['d'], estado['prices'], estado['cache'],
                    estado['versao'], estado['baixando'])

    # tela de abertura (no maximo 2 s) - os botoes ja funcionam aqui
    desenha_loading(t, 0)
    pede_baixar(True)
    ini = time.time()
    while time.time() - ini < 2.0:
        desenha_loading(t, int((time.time() - ini) * 3) % 4)
        if le_tecla() == 'back':
            depurar('saida pelo botao B na abertura')
            return 0
        time.sleep(0.12)

    desenhado = -1
    toast_ate = 0.0
    ultimo_pedido = time.time()
    # O relogio e' o proprio proposito do app: ele NAO pode sair sozinho
    # depois de 15 min. Era isso que devolvia o controle ao EmulationStation
    # e disparava o screensaver de video. Para sair, use B.
    ultimo_segundo = int(time.time())
    try:
        while True:
            agora = time.time()

            # o aviso (toast) fica na tela sem travar a leitura dos botoes;
            # quando expira, o painel e' redesenhado por cima
            if toast_ate and agora >= toast_ate:
                toast_ate = 0.0
                desenhado = -1

            d, prices, cache, versao, baixando = instantaneo()

            if (not baixando) and (agora - ultimo_pedido >= cfg['intervalo']):
                ultimo_pedido = agora
                try:
                    velho = float(d.get('chart_hora', 0) or 0)
                except Exception:
                    velho = 0
                pede_baixar((agora - velho) > 300)

            # ---- relogio corre como relogio normal: REDESENHA 1x por segundo,
            #      mesmo com nenhum botao apertado. Sem isso os segundos ficavam
            #      congelados e so mudavam quando chegavam precos novos (30 s).
            segundo = int(agora)
            tick = (segundo != ultimo_segundo)
            if tick:
                ultimo_segundo = segundo

            # so redesenha se os dados mudaram OU se virou um segundo.
            # Enquanto o toast aparece, nao pisa nele (ele dura 0,8 s).
            if versao != desenhado or (tick and agora >= toast_ate):
                mudou_dados = (versao != desenhado)
                desenhado = versao
                desenha_painel(t, d, prices, cfg, cache, False)
                t.mostra()
                if mudou_dados:
                    depurar('painel redesenhado v%d usd=%s cache=%s' %
                            (versao, d.get('usd'), cache))

            k = le_tecla()
            loga_tecla(k)
            if not k:
                time.sleep(0.03)
                continue

            if k == 'back':
                depurar('saida pelo botao B')
                return 0

            if k == 'tema':
                i = ORDEM_TEMAS.index(cfg['tema']) if cfg['tema'] in ORDEM_TEMAS else 0
                cfg['tema'] = ORDEM_TEMAS[(i + 1) % len(ORDEM_TEMAS)]
                salva_cfg(cfg)
                desenha_painel(t, d, prices, cfg, cache, False)
                desenha_toast(t, 'TEMA: ' + TEMAS[cfg['tema']]['nome'])
                desenhado = versao
                toast_ate = time.time() + 0.8
                continue

            if k == 'tempo':
                i = INTERVALOS.index(cfg['intervalo']) if cfg['intervalo'] in INTERVALOS else 1
                cfg['intervalo'] = INTERVALOS[(i + 1) % len(INTERVALOS)]
                salva_cfg(cfg)
                ultimo_pedido = 0
                desenha_painel(t, d, prices, cfg, cache, False)
                desenha_toast(t, 'ATUALIZAR A CADA %ds' % cfg['intervalo'])
                desenhado = versao
                toast_ate = time.time() + 0.8
                continue

            if k == 'logs':
                tela_logs(t)
                desenhado = -1
                continue

            if k == 'relmais':
                cfg['relogio_tam'] = min(6, cfg['relogio_tam'] + 1)
                salva_cfg(cfg)
                desenha_painel(t, d, prices, cfg, cache, False)
                desenha_toast(t, 'RELOGIO %d' % cfg['relogio_tam'])
                desenhado = versao
                toast_ate = time.time() + 0.8
                continue

            if k == 'relmenos':
                cfg['relogio_tam'] = max(2, cfg['relogio_tam'] - 1)
                salva_cfg(cfg)
                desenha_painel(t, d, prices, cfg, cache, False)
                desenha_toast(t, 'RELOGIO %d' % cfg['relogio_tam'])
                desenhado = versao
                toast_ate = time.time() + 0.8
                continue

            if k == 'enter':
                ultimo_pedido = time.time()
                pede_baixar(False)
                desenha_toast(t, 'ATUALIZANDO...')
                desenhado = versao
                toast_ate = time.time() + 0.8
                continue
    finally:
        if can_raw and old is not None:
            try:
                import termios
                termios.tcsetattr(0, termios.TCSADRAIN, old)
            except Exception:
                pass
        try:
            if _ENTRADA is not None:
                _ENTRADA.fecha()
        except Exception:
            pass
        t.fecha()
        try:
            sys.stderr.write('\033c')
            sys.stderr.flush()
        except Exception:
            pass


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception:
        import traceback
        txt = traceback.format_exc()
        depurar('EXCECAO:\n' + txt)
        try:
            open(os.path.join(APP, 'erro_tela.txt'), 'w').write(txt)
        except Exception:
            pass
        sys.exit(2)
