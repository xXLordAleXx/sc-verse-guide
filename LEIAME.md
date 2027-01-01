# SC Verse Guide — guias de Star Citizen + painel ao vivo do jogo

O SC Verse Guide junta num app só os guias da comunidade (notícias, naves, mineração, salvage,
combate, transporte e missões) e o painel ao vivo da antiga **Ponte SC**, que continua sendo
o motor que conversa com o jogo (pacote `ponte_sc`).

## Estrutura

- `ponte_sc/` motor: telemetria gRPC, leitor do Game.log, servidor web local (porta 8765).
- `ponte_sc/web/index.html`, `app.js`, `estilo.css`: o app SC Verse Guide (abas).
- `ponte_sc/web/ao-vivo.html`: painel ao vivo (Painel, Scanner, Ações, Mapa, Jogadores, Minérios, Refino, Dados brutos), mostrado na aba "Ao vivo".
- `ponte_sc/web/mapa3d/`: mapa 3D da aba Mapa (three.js local). `dados.js` sai de `docs/mapa3d/montar.py`, refeito a cada patch do jogo; preços vêm de `comercio.py` (UEX).
- `ponte_sc/party.py`: party montada com os avisos de duas linhas do Game.log (entrou, saiu, líder). Líder no cabeçalho e tabela no Painel do `ao-vivo.html`, e linha de baixo do MFD.
- `ponte_sc/saida_quantum.py`: aviso da hora de sair do salto. Só avisa: não aperta nada no jogo.
- `ponte_sc/avisos.py`: avisos do Game.log por assunto, ferimentos por parte do corpo e naves destruídas. O que já foi tratado fica em `ferimentos.json`. As imagens em `web/corpo/` são renderizações do modelo humano do MakeHuman (makehumancommunity.org), uma por parte do corpo, usadas como máscara da cor.
- `ponte_sc/vigia.py`: avisa quando a vida cai rápido e passa ao Game.log o destino do quantum e a morte. Só avisa: não aperta nada no jogo.
- `ponte_sc/web/dados/*.json`: conteúdo dos guias. **Para atualizar um patch, edite só esses arquivos**
  (não precisa gerar o .exe de novo se rodar pelo `iniciar.bat`).

## Painel ao vivo (motor Ponte SC)

Mostra o estado da sua nave e do personagem no PC ou no celular, e envia comandos ao jogo
(trem de pouso, VTOL, energia, modos, emotes…) por botões na tela, no Ulanzi D200 ou em qualquer
stream deck. **Sem conta, sem organização, sem servidor externo**: tudo fica no seu PC e na sua rede.

## Versão executável (para compartilhar)

Dê dois cliques em **`gerar_exe.bat`** (uma vez). Ele cria um ambiente limpo, gera
`SCVerseGuide.exe` e `PonteSC-acao.exe` e abre a pasta `distribuir\` com os arquivos prontos para
enviar a outras pessoas, que não precisam ter Python. Instruções para elas: `LEIA-ME-EXE.txt`.
No GitHub, `.github/workflows/build.yml` gera os .exe a cada push e publica o instalador em Releases com a versão de `instalador/SCVerseGuide.iss` (mude `AppVersao` para lançar uma versão nova).

## Como funciona

O próprio Star Citizen traz um servidor de telemetria (gRPC) que escuta só no próprio PC.
Desde o 5.0 essa API é oficial (SDK da CIG): porta `127.0.0.1:2942`, liga em
**Opções > Comms, FOIP, VR & Head Tracking > Game Telemetry** e toda chamada leva uma senha
(**Game Telemetry Passphrase**). A Ponte SC:

1. liga esse servidor (algumas linhas no `user.cfg` + uma variável de ambiente);
2. lê as definições da API de dentro do `StarCitizen.exe` instalado (continua funcionando após patches);
3. recebe o fluxo de dados (~17 quadros/s) e mostra num painel web local;
4. envia ações oficiais do jogo (`TriggerGameAction`). Não lê memória, não injeta nada e não mexe no Easy Anti-Cheat.

## Instalação (Windows 10/11)

1. Tenha o Python 3.11 ou mais novo (3.14 serve). Os `.bat` acham o Python sozinhos, seja pelo comando `py`, por `python` ou pelas pastas padrão de instalação.
2. Descompacte esta pasta em um lugar fixo, ex.: `C:\PonteSC`.
3. Dê dois cliques em **`configurar.bat`**. Ele:
   - acrescenta ao `user.cfg` de cada canal (LIVE, PTU…) as linhas abaixo, guardando um backup `user.cfg.bak-ponte`;
   - grava `GRPC_CLIENT_SERVER_ENABLED=true` para o seu usuário (só o 4.x precisava).
   ```
   grpc.client.server.enabled = 1
   server.game.telemetry.enabled = 1
   server.game.telemetry.trigger.actions.enabled = 1
   server.game.telemetry.passphrase = scverse-<aleatória>
   ```
   A senha é gerada uma vez e o app usa a mesma. Se você trocar a senha no menu do jogo
   (Regenerate), cole a nova no app: a aba **Ao vivo** mostra um campo quando o jogo recusa a senha.
   Se o jogo estiver em `C:\Program Files`, pode ser preciso rodar como Administrador
   (botão direito → Executar como administrador) só nesta etapa.
4. **Feche o RSI Launcher por completo** (ícone na bandeja → Quit) e abra o jogo de novo.

Se o jogo não for encontrado sozinho, abra um terminal na pasta e rode
(troque `py` por `python` se for o seu caso):
```
py -m ponte_sc --exe "D:\Jogos\StarCitizen\LIVE\Bin64\StarCitizen.exe" configurar
```

## Uso

Dê dois cliques em **`iniciar.bat`**. O terminal mostra dois links:

- **PC:** `http://127.0.0.1:8765/?t=...`
- **Celular** (mesmo Wi-Fi): `http://192.168.x.x:8765/?t=...` → no iPhone, Safari → Compartilhar →
  *Adicionar à Tela de Início* para usar como app em tela cheia.
  No Android o Chrome só abre sem a barra pela tela inicial em https, e o app é http: use o botão **Tela cheia**
  (`web/telacheia.js`). Ele fica lembrado no aparelho, e o primeiro toque depois de abrir volta à tela cheia.

O `?t=...` é a sua senha local (fica em `%LOCALAPPDATA%\PonteSC\config.json`). Sem ela ninguém na rede
consegue ver nem mandar comandos. Na primeira vez o Firewall do Windows pergunta: permita só em **rede privada**.
Para não abrir na rede: `python -m ponte_sc --so-local`.

Abas do painel:
- **Painel:** velocidade, altitude, G, trem/VTOL, casco, escudos, energia por sistema, alertas do cockpit,
  armas, saúde/oxigênio/fome/sede, aUEC, eventos.
  Os indicadores que têm comando no jogo (`ACAO_IFCS`, `ACAO_ENERGIA`, `ACAO_ARMA` em `web/ao-vivo.html`) são botões; desligar o reator pede dois toques.
- **MFD:** telas de cabine (`web/mfd.js`, `web/mfd.css`). A página muda sozinha pela telemetria (combate, quantum, pouso), mas isso só troca
  o desenho: nenhum comando sai sem um toque, porque a CIG proíbe automatizar o jogo.
- **Ações:** botões para tudo que a versão do jogo aceita. Ejetar, saída de emergência e autodestruição
  exigem **dois toques** em até 3 s.
- **Voz:** comandos de voz (`ponte_sc/comandos_voz.py`). As frases ficam em `web/dados/comandos-voz.json`, por idioma; toda palavra
  precisa existir no vocabulário do modelo, senão a frase é ignorada. O nome de cada botão de
  `web/acoes_ptbr.json` entra sozinho como comando; `botoes` troca a frase de um botão ("" tira) e `sons` diz como o modelo ouve as siglas
  ("vtol" vira "vetor"). Os `perigosas` só agem ditos duas vezes. Uma fala = uma ação, nunca repetição nem gatilho pela telemetria.
- **Dados brutos:** o quadro completo em JSON, útil para descobrir campos novos após um patch.

## Ulanzi D200 / stream deck

As ações são enviadas pela API oficial, então **não dependem de atalhos de teclado** nem de NumLock.

Opção A (sem janela piscando): no Ulanzi Studio, use a ação *Abrir*/*Open* com
- programa: `C:\...\pythonw.exe`
- argumentos: `-m ponte_sc acao v_toggle_landing_system`
- pasta de trabalho: a pasta da Ponte SC

Opção B: rode `atalhos.bat`. Ele cria a pasta `atalhos_ulanzi\` com um `.bat` por ação, separados em
Voo, Energia, Modos, Nave, Emotes. É só apontar cada tecla para o `.bat` correspondente.
(Autodestruição e ejetar não geram atalho de propósito.)

Funciona com ou sem o painel aberto. Sem o painel, o comando fala direto com o jogo.

## Comandos

| Comando | O que faz |
|---|---|
| `python -m ponte_sc configurar` | Liga a telemetria (user.cfg + variável) |
| `python -m ponte_sc` | Inicia o painel |
| `python -m ponte_sc acao NOME` | Envia uma ação (`--segurar 800` só para `v_invoke_ping`; `--confirmar` para ejetar/autodestruição) |
| `python -m ponte_sc atalhos` | Gera os .bat para o stream deck |
| `python -m ponte_sc protos telemetria.protoset` | Exporta as definições para usar com `grpcurl` |

Opções globais vêm **antes** do comando: `--exe`, `--canal PTU`, `--porta 8765`, `--so-local`, `--sem-navegador`.

## Porta do jogo

Na versão 4.10 o jogo pode ignorar `grpc.client.server.port` e abrir o servidor em outra porta
(ex.: 2942). A Ponte SC lê a porta real no `Game.log` a cada reconexão. Para forçar uma porta:
`py -m ponte_sc --porta-jogo 2942`.

## Limitações (do próprio jogo)

- Não há posição/localização no universo, outros jogadores, alvos, portas e fusíveis.
- Dados da nave só chegam sentado num assento; a pé, só seus sinais vitais.
- Ações de nave exigem assento com controle da nave; ações de jogador exigem estar a pé
  (senão a resposta é *indisponível nesta posição*).
- Portas/travas responderam `FAILED` nos testes da comunidade.
- A CIG pode mudar ou desligar esse recurso em qualquer patch.

## Desfazer

Apague as linhas acima do `user.cfg` (ou restaure `user.cfg.bak-ponte`) e rode
`reg delete HKCU\Environment /v GRPC_CLIENT_SERVER_ENABLED /f`.
