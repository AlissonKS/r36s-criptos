#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Criptos - acompanhador de precos para R36S / dArkOSRE.
Sem mineracao: apenas le precos publicos (CoinGecko) e mostra no console.

Dados: /roms/ports/criptos/
  moedas.txt    lista de moedas (editavel no PC)
  alertas.txt   limites de preco em BRL (editavel no PC)
  config.txt    intervalo do ticker
  historico.csv registro de precos
  ultimo.json   ultima leitura com sucesso (cache)
"""

import os
import re
import csv
import ssl
import sys
import json
import time
import select
import urllib.parse
import urllib.request
import subprocess

APP = os.path.dirname(os.path.abspath(__file__))
MOEDAS = os.path.join(APP, 'moedas.txt')
ALERTAS = os.path.join(APP, 'alertas.txt')
CONFIG = os.path.join(APP, 'config.txt')
HIST = os.path.join(APP, 'historico.csv')
CACHE = os.path.join(APP, 'ultimo.json')

DEFAULT_COINS = """bitcoin|BTC|Bitcoin
ethereum|ETH|Ethereum
solana|SOL|Solana
dogecoin|DOGE|Dogecoin
cardano|ADA|Cardano
"""

UA = {'User-Agent': 'Mozilla/5.0 (Linux; R36S) Criptos/1.0',
      'Accept': 'application/json'}

W = 76
H = 22


# ------------------------------------------------------------------ utilidades
def term_size():
    for fd in (0, 1, 2):
        try:
            s = os.get_terminal_size(fd)
            if s.columns > 40 and s.lines > 14:
                return min(s.columns, 100), min(s.lines, 45)
        except Exception:
            pass
    return 80, 30


def dlg(*args):
    try:
        p = subprocess.Popen(['dialog'] + [str(a) for a in args], stdout=subprocess.PIPE)
        out = p.communicate()[0]
        return p.returncode, out.decode('utf-8', 'replace').strip()
    except Exception:
        return 127, ''


def msg(text, title='Criptos', timeout=None):
    c, l = term_size()
    args = ['--title', title]
    if timeout:
        args += ['--timeout', str(timeout)]
    args += ['--msgbox', text, str(min(l - 3, 20)), str(c - 4)]
    dlg(*args)


def inputbox(prompt, title='Criptos'):
    c, l = term_size()
    rc, out = dlg('--title', title, '--inputbox', prompt, '10', str(c - 6))
    return out.strip() if rc == 0 else ''


def plain(s):
    """ASCII puro para o console 640x480."""
    s = str(s)
    s = s.replace('', 'A').replace('', 'E').replace('', 'I').replace('', 'O').replace('', 'U')
    s = s.replace('', 'a').replace('', 'e').replace('', 'i').replace('', 'o').replace('', 'u')
    s = s.replace('', 'A').replace('', 'a').replace('', 'C').replace('', 'c')
    return s.encode('ascii', 'ignore').decode('ascii')


def num(v, prefix=''):
    try:
        v = float(v)
    except Exception:
        return '-'
    neg = v < 0
    v = abs(v)
    inteiro, centavos = ('%0.2f' % v).split('.')
    grupos = []
    while inteiro:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    s = '.'.join(grupos) + ',' + centavos
    return prefix + (' -' if neg else ' ') + s


def pct(v):
    try:
        v = float(v)
    except Exception:
        return ''
    return ('+' if v >= 0 else '-') + num(abs(v)).strip() + '%'


def http_json(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    ctx = None
    try:
        ctx = ssl._create_unverified_context()
    except Exception:
        pass
    try:
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return json.loads(r.read(3000000).decode('utf-8', 'replace'))
    except Exception:
        return None


# --------------------------------------------------------------------- dados
def load_coins():
    if not os.path.exists(MOEDAS):
        try:
            open(MOEDAS, 'w').write(DEFAULT_COINS)
        except Exception:
            pass
    coins = []
    try:
        for line in open(MOEDAS, errors='replace'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            p = line.split('|')
            if len(p) < 2:
                continue
            coins.append((p[0].strip(), p[1].strip().upper(),
                          p[2].strip() if len(p) > 2 else p[1].strip()))
    except Exception:
        pass
    if not coins:
        for line in DEFAULT_COINS.splitlines():
            p = line.split('|')
            coins.append((p[0], p[1], p[2]))
    return coins


def load_alerts():
    out = []
    if not os.path.exists(ALERTAS):
        return out
    try:
        for line in open(ALERTAS, errors='replace'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            p = (line.split('|') + ['', ''])[:3]
            def val(x):
                try:
                    return float(x)
                except Exception:
                    return None
            out.append((p[0].strip(), val(p[1]), val(p[2])))
    except Exception:
        pass
    return out


def load_config():
    cfg = {'intervalo': 10, 'moeda': 'brl'}
    try:
        for line in open(CONFIG, errors='replace'):
            if '=' in line:
                k, v = line.strip().split('=', 1)
                cfg[k.strip()] = v.strip()
    except Exception:
        pass
    try:
        cfg['intervalo'] = max(3, min(int(cfg['intervalo']), 300))
    except Exception:
        cfg['intervalo'] = 10
    return cfg


def fetch_prices(coins):
    ids = ','.join(c[0] for c in coins)
    url = ('https://api.coingecko.com/api/v3/simple/price?ids=' + urllib.parse.quote(ids) +
           '&vs_currencies=usd,brl&include_24hr_change=true')
    data = http_json(url)
    if not isinstance(data, dict) or not data:
        return None, 'sem resposta da CoinGecko'
    out = {}
    for cid, sym, name in coins:
        d = data.get(cid)
        if not isinstance(d, dict):
            continue
        out[cid] = {'usd': d.get('usd'), 'brl': d.get('brl'),
                    'chg': d.get('usd_24h_change')}
    if not out:
        return None, 'nenhuma moeda encontrada'
    return out, None


def save_cache(prices):
    try:
        with open(CACHE, 'w') as f:
            json.dump({'time': time.time(), 'prices': prices}, f)
    except Exception:
        pass


def load_cache():
    try:
        d = json.load(open(CACHE))
        return d.get('prices', {})
    except Exception:
        return {}


def save_history(prices, coins):
    try:
        new = not os.path.exists(HIST) or os.path.getsize(HIST) == 0
        with open(HIST, 'a') as f:
            if new:
                f.write('data;symbol;usd;brl\n')
            t = time.strftime('%Y-%m-%d %H:%M:%S')
            for cid, sym, name in coins:
                p = prices.get(cid)
                if p:
                    f.write('%s;%s;%s;%s\n' % (t, sym, p.get('usd', ''), p.get('brl', '')))
    except Exception:
        pass


# --------------------------------------------------------------------- telas
def linha(cid, sym, name, p):
    if not p:
        return '%-6s  (sem dados)' % sym
    brl = num(p.get('brl'), 'R$')
    usd = num(p.get('usd'), '$')
    ch = p.get('chg')
    s = '%-6s %s %s' % (sym, usd.ljust(17), brl.ljust(19))
    if ch is not None:
        s += ' %s' % pct(ch)
    return s


def make_menu(prices, coins, hora, cache):
    c, l = term_size()
    head = 'Precos: %s   %s' % (hora, '(cache)' if cache else '')
    args = ['--title', 'Criptos - precos', '--cancel-button', 'Sair', '--menu',
            head, str(l - 3), str(c - 4), str(l - 9)]
    tags = {}
    for cid, sym, name in coins:
        args += [cid, linha(cid, sym, name, prices.get(cid))]
        tags[cid] = (sym, name)
    args += ['ticker', 'MODO TICKER (atualiza sozinho)']
    args += ['atualizar', 'Atualizar precos agora']
    args += ['alertas', 'Ver alertas configurados']
    args += ['grafico', 'Grafico de 7 dias de uma moeda']
    return args, tags


def detail_screen(cid, sym, name, p, chart):
    c, l = term_size()
    txt = []
    txt.append('MOEDA: %s (%s)' % (name, sym))
    txt.append('=' * 56)
    txt.append('')
    if p:
        txt.append('  USD : %s' % num(p.get('usd'), '$'))
        txt.append('  BRL : %s' % num(p.get('brl'), 'R$'))
        txt.append('  24h : %s' % pct(p.get('chg')))
    else:
        txt.append('  (sem dados)')
    txt.append('')
    if chart:
        vals = [float(x[1]) for x in chart if isinstance(x, list) and len(x) > 1]
        if vals:
            lo, hi = min(vals), max(vals)
            txt.append('Grafico 7 dias (USD)  min %s  max %s' % (num(lo, '$'), num(hi, '$')))
            txt.append('')
            width = min(68, c - 10)
            pts = [vals[int(i * (len(vals) - 1) / (width - 1))] for i in range(width)]
            rows = 8
            grid = [[' '] * width for _ in range(rows)]
            for i, v in enumerate(pts):
                r = int((hi - v) / max(hi - lo, 0.000001) * (rows - 1))
                grid[max(0, min(rows - 1, r))][i] = '*'
            for row in grid:
                txt.append('  ' + ''.join(row).rstrip())
            txt.append('')
            txt.append('  inicio: %s   agora: %s' % (num(vals[0], '$'), num(vals[-1], '$')))
        else:
            txt.append('(sem dados de grafico)')
    else:
        txt.append('(use a opcao Grafico de 7 dias no menu)')
    txt.append('')
    txt.append('Historico salvo em: /roms/ports/criptos/historico.csv')

    tmp = os.path.join(APP, '.detalhe')
    try:
        open(tmp, 'w').write('\n'.join(plain(x) for x in txt))
        dlg('--title', '%s - detalhes' % sym, '--textbox', tmp, str(l - 3), str(c - 4))
    except Exception:
        msg('Nao foi possivel abrir os detalhes.')
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass


def alerts_screen(prices, coins):
    alerts = load_alerts()
    names = {c[0]: c[1] for c in coins}
    txt = ['ALERTAS DE PRECO (BRL)', '=' * 50, '']
    if not alerts:
        txt.append('  Nenhum alerta configurado.')
    for cid, above, below in alerts:
        p = prices.get(cid)
        atual = num(p.get('brl'), 'R$') if p else '(sem preco)'
        txt.append('  %-8s agora %s' % (names.get(cid, cid), atual))
        if above:
            txt.append('     avisar se subir acima de %s' % num(above, 'R$'))
        if below:
            txt.append('     avisar se cair abaixo de %s' % num(below, 'R$'))
        txt.append('')
    txt.append('Edite alertas.txt no PC para mudar os limites.')
    msg('\n'.join(plain(x) for x in txt))


def check_alerts(prices, fired):
    for cid, above, below in load_alerts():
        p = prices.get(cid)
        if not p or not p.get('brl'):
            continue
        v = float(p['brl'])
        if above and v >= float(above) and cid not in fired:
            fired.add(cid)
            msg('%s chegou a %s\n\nLimite: acima de %s' %
                (cid.upper(), num(v, 'R$'), num(above, 'R$')), 'ALERTA', timeout=15)
        if below and v <= float(below) and cid + '_low' not in fired:
            fired.add(cid + '_low')
            msg('%s caiu para %s\n\nLimite: abaixo de %s' %
                (cid.upper(), num(v, 'R$'), num(below, 'R$')), 'ALERTA', timeout=15)


def ticker_screen(prices, coins, cfg, hora):
    """Painel estilo dispositivo de precos: atualiza sozinho, qualquer tecla sai."""
    intervalo = cfg['intervalo']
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

    fim = time.time() + 300
    try:
        while time.time() < fim:
            linhas = []
            linhas.append('=' * 62)
            linhas.append('           CRIPTOS - PRECOS AO VIVO')
            linhas.append('           Atualizado: %s' % hora)
            linhas.append('=' * 62)
            linhas.append('')
            for cid, sym, name in coins:
                linhas.append('  ' + linha(cid, sym, name, prices.get(cid)))
            linhas.append('')
            linhas.append('-' * 62)
            linhas.append('  Atualiza automaticamente a cada %ds' % intervalo)
            linhas.append('  Aperte qualquer botao para voltar ao menu')
            sys.stderr.write('\033c' + '\n'.join(plain(x) for x in linhas) + '\n')
            sys.stderr.flush()

            # espera: qualquer tecla encerra, senao atualiza os precos
            t0 = time.time()
            while time.time() - t0 < intervalo:
                ready = False
                if can_raw:
                    try:
                        ready = bool(select.select([0], [], [], 0.4)[0])
                    except Exception:
                        ready = False
                if ready:
                    try:
                        sys.stdin.read(1)
                    except Exception:
                        pass
                    return
                if not can_raw:
                    time.sleep(0.4)

            novos, erro = fetch_prices(coins)
            if novos:
                prices = novos
                hora = time.strftime('%H:%M:%S')
                save_cache(prices)
                save_history(prices, coins)
    finally:
        if can_raw and old is not None:
            try:
                import termios
                termios.tcsetattr(0, termios.TCSADRAIN, old)
            except Exception:
                pass


# ---------------------------------------------------------------------- main
def main():
    coins = load_coins()
    cfg = load_config()
    prices = load_cache()
    hora = time.strftime('%H:%M:%S')
    cache = True
    fired = set()

    # primeira leitura
    novos, erro = fetch_prices(coins)
    if novos:
        prices, cache, hora = novos, False, hora
        save_cache(prices)
        save_history(prices, coins)
    elif not prices:
        msg('Nao foi possivel obter os precos.\n\n%s\n\nVerifique a internet (WiFi/tethering Bluetooth) e tente de novo.' %
            plain(erro or 'erro desconhecido'), timeout=25)
        return 1

    check_alerts(prices, fired)

    while True:
        c, l = term_size()
        args, tags = make_menu(prices, coins, hora, cache)
        rc, choice = dlg(*args)
        if rc != 0 or not choice:
            break

        if choice == 'atualizar':
            novos, erro = fetch_prices(coins)
            if novos:
                prices, cache, hora = novos, False, time.strftime('%H:%M:%S')
                save_cache(prices)
                save_history(prices, coins)
                check_alerts(prices, fired)
                msg('Precos atualizados as %s' % hora, timeout=4)
            else:
                msg('Falha ao atualizar: %s\n\nMostrando o ultimo preco salvo.' % plain(erro or 'erro'))
        elif choice == 'ticker':
            ticker_screen(prices, coins, cfg, hora)
        elif choice == 'alertas':
            alerts_screen(prices, coins)
        elif choice == 'grafico':
            items = []
            for cid, sym, name in coins:
                items += [cid, '%s - %s' % (sym, name)]
            rc2, cid = dlg('--title', 'Grafico 7 dias', '--menu',
                          'Escolha a moeda:', str(l - 3), str(c - 4),
                          str(l - 9), *items)
            if rc2 == 0 and cid:
                sym = tags.get(cid, (cid, cid))[0]
                name = tags.get(cid, (cid, cid))[1]
                url = ('https://api.coingecko.com/api/v3/coins/' + cid +
                       '/market_chart?vs_currency=usd&days=7')
                data = http_json(url, timeout=30)
                chart = data.get('prices') if isinstance(data, dict) else None
                detail_screen(cid, sym, name, prices.get(cid), chart)
        elif choice in tags:
            sym, name = tags[choice]
            detail_screen(choice, sym, name, prices.get(choice), None)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
