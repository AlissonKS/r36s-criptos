#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Captura de telas do Criptos, geradas no proprio aparelho.

Nao depende de internet: usa o dados.json que o Criptos ja gravou. Para cada
tema do Criptos, chama o MESMO desenho do app (tela.py), mostra na tela e salva
um PNG em /roms/ports/capturas/prints/.

Uso no aparelho: Ports -> Capturas.
"""

import os
import sys
import time
import zlib
import struct

APP = os.path.dirname(os.path.abspath(__file__))
PORTS = os.path.dirname(APP)
CRIPTOS = os.path.join(PORTS, 'criptos')
SAIDA = os.path.join(APP, 'prints')
LOG = os.path.join(APP, 'log.txt')

# Se o RTC do aparelho estiver em 2018 (sem rede), as capturas usariam uma
# hora absurda. Nesse caso usamos uma hora fixa so para as imagens.
HORA_FIXA = '21:47:05'
ANO_MINIMO = 2024


def log(msg):
    try:
        with open(LOG, 'a') as f:
            f.write(time.strftime('%H:%M:%S ') + str(msg) + '\n')
    except Exception:
        pass


# --------------------------------------------------------------- PNG (stdlib)
def _chunk(tipo, dados):
    return (struct.pack('>I', len(dados)) + tipo + dados +
            struct.pack('>I', zlib.crc32(tipo + dados) & 0xFFFFFFFF))


def rgb_plano(t):
    """Buffer da Tela -> bytes RGB (R,G,B,R,G,B...) sem alpha.

    O caminho comum (BGRA do R36S) usa fatiamento com passo, que roda no C:
    sem isso sao 307.200 voltas de Python por imagem.
    """
    w, h, n = t.w, t.h, t.bytes
    buf = t.buf
    ro, go, bo = t.ro, t.go, t.bo
    total = w * h

    if n == 4 and (ro, go, bo) == (16, 8, 0):
        out = bytearray(total * 3)
        out[0::3] = buf[2::4]      # R
        out[1::3] = buf[1::4]      # G
        out[2::3] = buf[0::4]      # B
        return out

    if n == 4 and (ro, go, bo) == (0, 8, 16):
        out = bytearray(total * 3)
        out[0::3] = buf[0::4]
        out[1::3] = buf[1::4]
        out[2::3] = buf[2::4]
        return out

    # qualquer outro formato: volta para o caminho lento, mas generico
    out = bytearray(total * 3)
    j = 0
    if n == 4:
        for i in range(0, total * 4, 4):
            v = (buf[i] | (buf[i + 1] << 8) |
                 (buf[i + 2] << 16) | (buf[i + 3] << 24))
            out[j] = (v >> ro) & 0xFF
            out[j + 1] = (v >> go) & 0xFF
            out[j + 2] = (v >> bo) & 0xFF
            j += 3
    elif n == 2:
        for i in range(0, total * 2, 2):
            v = buf[i] | (buf[i + 1] << 8)
            out[j] = (((v >> ro) & 0x1F) * 255) // 31
            out[j + 1] = (((v >> go) & 0x3F) * 255) // 63
            out[j + 2] = (((v >> bo) & 0x1F) * 255) // 31
            j += 3
    else:
        raise ValueError('bpp sem suporte: %d' % t.bpp)
    return out


def salva_png(caminho, t):
    rgb = rgb_plano(t)
    w, h = t.w, t.h
    passo = w * 3
    # PNG: cada linha comeca com o byte de filtro 0
    raw = bytearray((passo + 1) * h)
    for y in range(h):
        d = y * (passo + 1)
        s = y * passo
        raw[d + 1:d + 1 + passo] = rgb[s:s + passo]
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    tmp = caminho + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(_chunk(b'IHDR', ihdr))
        f.write(_chunk(b'IDAT', zlib.compress(bytes(raw), 6)))
        f.write(_chunk(b'IEND', b''))
    os.replace(tmp, caminho)
    return os.path.getsize(caminho)


# ------------------------------------------------------------------ capturas
def serie_exemplo(n=168, base=60000.0):
    """7 dias de velas de exemplo, usados so quando nao ha dados.json."""
    import math
    agora = time.time()
    out = []
    for i in range(n):
        v = base * (1 + 0.06 * math.sin(i / 9.0) + 0.02 * math.sin(i / 2.3))
        out.append([int((agora - (n - i) * 3600) * 1000), round(v, 2)])
    return out


def dados_exemplo():
    return {'usd': 61234.56, 'brl': 330987.65, 'chg': 1.87, 'hora': time.time()}


def capturar(t, tela, cfg, d, prices, pasta=None):
    pasta = pasta or SAIDA
    try:
        os.makedirs(pasta, exist_ok=True)
    except Exception as e:
        log('nao criei %s: %s' % (pasta, e))
    feitos = []
    for i, tema in enumerate(tela.ORDEM_TEMAS, 1):
        cfg['tema'] = tema
        t0 = time.time()
        try:
            tela.desenha_painel(t, d, prices, cfg, False, False)
            t.mostra()
            nome = '%02d_%s.png' % (i, tema)
            caminho = os.path.join(pasta, nome)
            tam = salva_png(caminho, t)
            log('salvo %s (%d bytes, %.2fs)' % (nome, tam, time.time() - t0))
            feitos.append(nome)
        except Exception as e:
            log('ERRO no tema %s: %s' % (tema, e))
        time.sleep(0.25)
    return feitos


def tela_status(t, feitos):
    t.limpa((0, 0, 0))
    t.centro(96, 'CAPTURAS SALVAS', 3, (255, 215, 30))
    t.centro(156, '%d imagens em /roms/ports/capturas/prints' % len(feitos),
             2, (235, 235, 235))
    for i, nome in enumerate(feitos[-6:]):
        t.centro(214 + i * 30, nome, 2, (140, 140, 140))
    t.centro(430, 'VOLTANDO AO MENU...', 2, (110, 110, 110))
    t.mostra()


def main():
    try:
        open(LOG, 'w').close()
    except Exception:
        pass

    sys.path.insert(0, CRIPTOS)
    try:
        import tela
    except Exception as e:
        log('sem tela.py em %s: %s' % (CRIPTOS, e))
        return 1

    t = tela.Tela()
    cfg = tela.carrega_cfg()
    d = tela.carrega_dados() or {}
    prices = d.get('prices') or []

    if not d.get('usd'):
        log('dados.json ausente/incompleto: usando valores de exemplo')
        d = dados_exemplo()
    if not prices:
        log('sem serie de 7 dias: usando serie de exemplo')
        prices = serie_exemplo()

    if time.localtime().tm_year < ANO_MINIMO:
        tela.hora_txt = lambda: HORA_FIXA
        log('RTC em %d: hora fixa %s nas capturas' %
            (time.localtime().tm_year, HORA_FIXA))

    cfg['relogio_tam'] = 4
    log('inicio: fb %dx%d bpp=%d' % (t.w, t.h, t.bpp))

    feitos = capturar(t, tela, cfg, d, prices)
    log('total: %d imagens' % len(feitos))

    tela_status(t, feitos)
    time.sleep(5)
    t.fecha()
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        import traceback
        log('EXCECAO:\n' + traceback.format_exc())
        sys.exit(2)
