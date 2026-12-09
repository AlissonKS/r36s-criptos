# Criptos — painel de cotações para R36S

<p align="center">
  <img src="docs/r36s-foto.jpg" width="380" alt="R36S rodando o Criptos, tema painel">
</p>

Port para **R36S / dArkOSRE** que transforma o console num painel de preços de
cripto: desenha direto no framebuffer (`/dev/fb0`), sem X, sem EmulationStation
no meio e sem `gptokeyb`. Tem 11 temas, gráfico de velas de 7 dias, relógio
grande e cache offline.

Não minera nada e não usa chave de API: só lê preços públicos do
[CoinGecko](https://www.coingecko.com/).

## Telas

A foto acima é um **R36S-V12 rodando o tema `painel`**, sem nada ligado no PC.

As imagens abaixo são **640×480**, geradas pelo próprio app (mesmo código que
desenha no `/dev/fb0`), com os dados reais do aparelho — sem mockup e sem
emulador.

| tema | tema |
|---|---|
| `classico`<br><img src="docs/screenshots/01_classico.png" width="300"> | `verde`<br><img src="docs/screenshots/02_verde.png" width="300"> |
| `azul`<br><img src="docs/screenshots/03_azul.png" width="300"> | `vermelho`<br><img src="docs/screenshots/04_vermelho.png" width="300"> |
| `branco`<br><img src="docs/screenshots/05_branco.png" width="300"> | `preco`<br><img src="docs/screenshots/06_preco.png" width="300"> |
| `ticker`<br><img src="docs/screenshots/07_ticker.png" width="300"> | `painel`<br><img src="docs/screenshots/08_painel.png" width="300"> |
| `duplo`<br><img src="docs/screenshots/09_duplo.png" width="300"> | `terminal`<br><img src="docs/screenshots/10_terminal.png" width="300"> |
| `relogio`<br><img src="docs/screenshots/11_relogio.png" width="300"> | |

## Requisitos

- R36S com **dArkOSRE** (testado em R36S-V12, kernel 4.4.189)
- Python 3 no sistema (o dArkOSRE já traz)
- Framebuffer de 640×480 (`/dev/fb0`) — se não existir, cai para o modo texto
- **Internet** para atualizar os preços — veja [Internet (dongle ou celular)](#internet-dongle-ou-celular)

Sem internet o app abre normal e mostra o último valor salvo, com o aviso
`CACHE` no rodapé.

## Internet (dongle ou celular)

Internet é necessária **só para buscar preços novos**. Sem conexão o app abre
normal, o relógio continua correndo e os preços ficam parados no último valor
salvo (com `CACHE` no rodapé).

Existem dois caminhos: **dongle WiFi USB** (WiFi de casa) ou **internet do
celular por cabo USB** (tethering, sem dongle). Os dois ocupam a **única porta
USB-C** do R36S — com dongle ou celular conectado não dá para carregar ao mesmo
tempo, a menos que use um hub USB-C com alimentação.

### Opção 1 — dongle WiFi USB

O que você precisa:

1. **Adaptador OTG USB-C → USB-A fêmea** (o R36S só tem USB-C).
2. **Dongle WiFi USB 2.4 GHz** com um chipset que o kernel 4.4 reconheça
   (tabela abaixo).
3. Sua rede de casa em **2.4 GHz**. Esses chipsets antigos normalmente não
   enxergam 5 GHz.

Chipsets, do mais seguro para o menos:

| chipset | driver no kernel 4.4 | chance | observação |
|---|---|---|---|
| **RTL8188CUS** | `rtl8192cu` | alta | o mais comum e barato; 2.4 GHz, 150 Mbps |
| **RTL8192CU** | `rtl8192cu` | alta | mesmo driver do anterior |
| **RT5370** | `rt2800usb` | alta | Ralink/MediaTek; muito usado em dongles pequenos |
| **RT3070** | `rt2800usb` | alta | mais potente, às vezes com antena |
| MT7601U | `mt7601u` | média | funciona em alguns dongles; depende do firmware |
| RTL8188EU | `rtl8188eu` (staging) | baixa/média | driver varia muito entre kernels |

**Evite:** RTL8811AU, RTL8821AU, RTL8812AU, RTL8814AU, RTL8852 e qualquer
dongle “AC”, “WiFi 5”, “WiFi 6” ou “AX”. São chipsets novos, que pedem
driver/firmware fora da árvore do kernel 4.4 — na prática não sobem.

Dica: prefira dongle **sem LED exagerado e sem hub**, de 2.4 GHz, e compre de
vendedor que aceite devolução. Vale perguntar no grupo do R36S qual modelo
exato alguém já usou — “funciona no Linux” no anúncio não garante o kernel 4.4.

Como conectar:

1. Espete o adaptador OTG e o dongle na porta USB-C.
2. No EmulationStation, abra o menu de rede e escolha sua WiFi (o nome muda
   conforme o build: *Network Settings*, *WiFi*, *Configurações de Rede*).
3. Digite a senha e confirme.
4. Abra o **Criptos** e aperte **A**.

Se o dongle não for reconhecido (com acesso a terminal):

```sh
dmesg | tail -30        # deve aparecer "new full-speed USB device"
ip link                 # deve listar "wlan0"
lsmod | grep -E 'rtl|rt2|mt76'
```

Sem `wlan0` = driver/firmware não carregou: chipset incompatível.

### Opção 2 — internet do celular por USB (sem dongle)

Testado no R36S com Android (moto g56 5G): o aparelho recebe IP pela interface
`usb0` e navega normalmente. **Não precisa de dongle.**

1. Use um cabo **de dados** (cabo só de carga não cria rede).
2. No celular: **Configurações → Rede e internet → Hotspot e compartilhamento
   → Compartilhamento via USB** (o nome muda por fabricante: “Tethering USB”,
   “Ancoragem USB”).
3. O R36S cria a interface `usb0` e passa a usar a conexão do celular. O
   celular pode estar na WiFi de casa ou nos dados móveis — o R36S usa o que o
   celular tiver.
4. Abra o **Criptos** e aperte **A**. Se o `CACHE` sumir e o preço mudar, está
   funcionando.

Se o celular diz “compartilhamento ativo” mas o app continua em `CACHE`:

```sh
ip addr show usb0
```

- **`usb0` não aparece** → o kernel não carregou `rndis_host`/`cdc_ether`
  (cabo, celular ou modo USB errado). Troque o cabo e reative o
  compartilhamento.
- **`usb0` aparece sem IP** → peça endereço ao celular:

```sh
sudo ip link set usb0 up
sudo dhcpcd usb0          # alternativa: sudo udhcpc -i usb0
```

Confira a saída da internet:

```sh
ping -c 2 8.8.8.8
```

Se você já estiver como root, rode sem o `sudo`.

> **iPhone:** não testado. O compartilhamento por USB do iOS depende do driver
> `ipheth`, que não está confirmado no kernel do dArkOSRE.
>
> **Hotspot WiFi do celular:** também funciona, mas aí você precisa do dongle
> da Opção 1 — o R36S não tem WiFi interno.

### Como saber se está online, sem terminal

- Aperte **A** no app: se o rodapé perde o `CACHE` e o preço muda, está online.
- Se o `CACHE` só aumenta, ou não há conexão ou a CoinGecko recusou o pedido
  (`429`, limite de ~5 req/min por IP).

## Compatibilidade

Feito e testado para **R36S com dArkOSRE**. O código lê a resolução real do
framebuffer, mas o layout foi desenhado para **640×480**, e o leitor de botões
só aceita controles cujo nome de dispositivo contenha `GO-Super` ou
`odroidgo3`. Em outro handheld o app mostra `SEM CONTROLE` e volta ao menu.
Portar para outro aparelho exige mexer em dois pontos: a lista de nomes em
`entrada.py` e as posições fixas em `tela.py`.

## Instalação

1. Copie o launcher para a raiz dos ports:

   ```
   ports/Criptos.sh   ->  /roms/ports/Criptos.sh
   ```

2. Copie a pasta do app:

   ```
   ports/criptos/     ->  /roms/ports/criptos/
   ```

   No cartão SD pelo PC, isso é `EASYROMS:\ports\`.

3. No console: **Ports → Criptos**. Se o menu não atualizar, reinicie o
   EmulationStation (Start → Quit → Restart).

Para desinstalar, apague `/roms/ports/Criptos.sh` e `/roms/ports/criptos/`.

Opcional — o port de captura de telas (veja [Capturas](#capturas)):

```
ports/Capturas.sh   ->  /roms/ports/Capturas.sh
ports/capturas/     ->  /roms/ports/capturas/
```

## Controles

| botão | ação |
|---|---|
| **A** | atualiza os preços agora |
| **B** | sai do app |
| **X** | aumenta o relógio |
| **Y** | diminui o relógio |
| **L1 / R1** | troca o tema (11 temas) |
| **L2 / R2** | troca o intervalo de atualização (5 a 300 s) |
| **START** | mostra os logs na tela |
| **D-pad / analógico** | rola os logs |

O app **não sai sozinho**. Para voltar ao menu, use **B** — foi feito para
ficar ligado como relógio/painel.

## Temas

`classico`, `verde`, `azul`, `vermelho`, `branco` (velas com cores diferentes),
`preco` (só o preço), `ticker` (estilo letreiro), `painel` (dashboard),
`duplo` (preço + gráfico), `terminal` (verde fosforado) e `relogio`
(relógio enorme com segundos correndo e preços abaixo).

Veja como cada um fica na [galeria de telas](#telas) no topo do README. Para
gerar as imagens de novo no seu aparelho, rode **Ports → Capturas** (veja
[Capturas](#capturas)).

## config.txt

Fica em `/roms/ports/criptos/config.txt` e pode ser editado no PC:

| chave | padrão | o que faz |
|---|---|---|
| `intervalo` | `30` | segundos entre atualizações (5, 10, 30, 60, 120 ou 300) |
| `tema` | `classico` | tema inicial |
| `relogio_tam` | `3` | tamanho do relógio (2 a 6) |
| `anti_saver` | `1` | o launcher lê esta chave: `0` desliga o bloqueio do screensaver |

O app regrava o `config.txt` quando você troca tema/intervalo/tamanho. Se
editar `anti_saver=0`, saiba que ele pode ser removido na próxima troca de
tema — nesse caso volte a adicionar a linha.

## Arquivos gerados em execução

| arquivo | conteúdo |
|---|---|
| `dados.json` | último preço + série de 7 dias (cache offline) |
| `grafico.json` | série do gráfico separada |
| `historico.csv` | histórico de preços (modo texto) |
| `log.txt` / `log.txt.old` | log de cada execução |
| `tela_debug.txt` | depuração do framebuffer, botões e HTTP |
| `entrada_debug.txt` | ações aceitas do controle |

Nada disso vai para o Git (veja `.gitignore`).

## Modo texto (fallback)

Se o framebuffer não abrir, o launcher roda `cripto.py`, uma interface de
`dialog` com **todos** os itens de `moedas.txt` (12 moedas por padrão), alertas
de preço de `alertas.txt` e gráfico ASCII de 7 dias por moeda. É também o modo
usado em qualquer console sem `/dev/fb0`.

> **Importante:** a tela gráfica mostra **Bitcoin** (preço, variação 24 h e
> velas de 7 dias). A lista de `moedas.txt`, os `alertas.txt` e o
> `historico.csv` valem para o **modo texto**. Multi-moeda na tela gráfica
> ainda não está implementado.

## Capturas

As imagens da [galeria](#telas) foram geradas no aparelho por um port auxiliar
que vem junto com o projeto: **Ports → Capturas**. Ele desenha cada tema com o
mesmo código do app e salva um PNG por tema.

- Resultado: `/roms/ports/capturas/prints/` (no PC: `F:\ports\capturas\prints\`)
- Log: `/roms/ports/capturas/log.txt`
- Leva uns **5 segundos**; a tela mostra o progresso e volta ao menu sozinha.
- Não precisa de internet: usa o `dados.json` que o Criptos já gravou. Se não
  houver dados, usa uma série de exemplo (preço de mentira, só para ilustrar).

O port fica em `ports/Capturas.sh` + `ports/capturas/captura.py` e depende do
Criptos instalado em `/roms/ports/criptos/`.

## Limitações conhecidas

- **Só Bitcoin na tela gráfica** (ver acima).
- **Limite da API pública do CoinGecko**: sem chave, são **~5 requisições por
  minuto por IP** (o número varia com a carga do servidor e é compartilhado
  entre todos que usam o mesmo IP). Com intervalo de 5 s são 12/min — o `429`
  é certo. Com 30 s são ~2/min, que é o seguro. A API keyless não tem SLA e
  não é indicada para polling frequente: quando estoura, o app mostra `CACHE`
  e só tenta de novo no próximo intervalo (não há backoff exponencial).
- **TLS sem validação de certificado** (`ssl._create_unverified_context`): o
  rootfs do dArkOSRE não tem a cadeia de CAs completa. A conexão é HTTPS, mas
  sem verificar o certificado.
- **Debug sempre ligado**: `tela_debug.txt` recebe uma linha por tecla e por
  erro HTTP, o que gera escrita no cartão SD.
- **RTC do aparelho**: se o console ligar sem rede, o relógio pode começar em
  2018; o tema `relogio` mostra a hora do sistema, então sincronize a hora
  (ou conecte a internet) antes de usar.
- Testado apenas em **R36S-V12 com dArkOSRE**. Outros clones/CFWs podem ter
  framebuffer ou mapeamento de botões diferente.
- O `A` também executa a ação "enter" — em telas de log, isso não faz nada.

## Problemas comuns

| sintoma | onde olhar |
|---|---|
| volta para o menu na hora | `ports/criptos/log.txt` (código de saída) |
| tela preta, mas o app roda | `ports/criptos/erro_tela.txt` |
| botões errados / um botão fecha o app | `ports/criptos/entrada_debug.txt` |
| preço não atualiza | `ports/criptos/tela_debug.txt` (linhas `http erro`) |
| imagem torta, cortada ou com cor errada | tela de outra resolução/layout: veja a 1ª linha do `tela_debug.txt` (`fb LxA bpp=… ro/go/bo`) |
| hora errada | RTC do aparelho (ver limitações) |

## Créditos

- **Data provided by [CoinGecko](https://www.coingecko.com)**
- Fonte 5×7 desenhada à mão, sem dependência externa
- Comunidade dArkOSRE / PortMaster pelas convenções de ports
- `entrada.py` (evdev com fallback para `js*`) e `keepalive.py`
  (anti-screensaver via `/dev/uinput`) nasceram no port `splash r36s`

## Dados de terceiros e termos de uso

O **código** deste repositório é MIT. Os **dados de preço não são do projeto**:
pertencem à CoinGecko e são usados sob os
[CoinGecko API Terms of Service](https://www.coingecko.com/en/api_terms).

- Atribuição exigida pelos termos: *“Data provided by CoinGecko”*, visível
  junto dos dados. Hoje ela aparece aqui no README; na tela do app ainda não
  (item previsto para a próxima versão).
- Este projeto **não tem vínculo, patrocínio ou endosso** da CoinGecko.
- Uso da API pública **sem chave**: nada de API key no repositório. Se você
  gerar uma chave demo, guarde-a no seu `config.txt` local — chave publicada
  em repositório é bloqueada.
- Não há revenda nem redistribuição do acesso à API.
- Os preços são informativos e podem atrasar ou falhar. **Não é conselho de
  investimento.**
- Cache local: `dados.json` / `grafico.json` são atualizados a cada consulta.
  O `historico.csv` cresce indefinidamente — os termos pedem cache renovado em
  até 24 h e não incentivam armazenar dados; se for publicar, considere apagar
  esse arquivo ou limitar o tamanho (a próxima versão deve torná-lo opcional).

## Licença

MIT — veja [LICENSE](LICENSE).

---

## English (short)

**Criptos** is a crypto price panel for the **R36S** running dArkOSRE. It
renders straight to `/dev/fb0` (no X, no gptokeyb) with 11 themes, a 7-day
candlestick chart, a big clock and offline cache.

Install: copy `ports/Criptos.sh` to `/roms/ports/` and `ports/criptos/` to
`/roms/ports/criptos/`. Launch from **Ports → Criptos**.

Controls: **A** refresh, **B** quit, **X/Y** clock size, **L1/R1** theme,
**L2/R2** refresh interval, **START** logs, **D-pad** scrolls logs.

Internet (needed only to refresh prices) via **USB WiFi dongle** — 2.4 GHz
chipsets the 4.4 kernel knows: RTL8188CUS / RTL8192CU (`rtl8192cu`), RT5370 /
RT3070 (`rt2800usb`) — or via **USB tethering from an Android phone**
(`usb0`, no dongle needed). Step-by-step in the Portuguese section above.

The graphical screen shows **Bitcoin only**; `moedas.txt`, `alertas.txt` and
`historico.csv` apply to the text fallback mode. The public CoinGecko API is
rate limited (~5 req/min per IP, shared); keep `intervalo` at 30 s or more.

MIT licensed. Code is MIT; price data belongs to CoinGecko and is used under
their API Terms. No affiliation or endorsement. Not investment advice.
