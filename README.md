# SC Verse Guide

App de apoio para jogadores de **Star Citizen**, em português: guias da comunidade e um painel ao vivo do jogo, no PC e no celular.

## ⬇️ Baixar

**[Baixar o instalador (SCVerseGuide-Setup.exe)](https://github.com/xXLordAleXx/sc-verse-guide/releases/latest)**

Abra o link, clique em **SCVerseGuide-Setup.exe** (em *Assets*), dê dois cliques no arquivo baixado e clique em **Instalar**. Não precisa ter Python nem ser administrador.

**Não baixe o "Source code (zip)":** ele é só para desenvolvedores e precisa do Python.

> O Windows pode mostrar "O Windows protegeu o computador", porque o instalador não é assinado. Clique em **Mais informações** e depois em **Executar assim mesmo**.

Depois de instalar, abra o **SC Verse Guide** pelo menu Iniciar. Na primeira vez ele configura o jogo sozinho; o passo a passo completo está no `LEIA-ME.txt`, que abre no fim da instalação.

## Ligar a telemetria do jogo (aba Ao vivo)

Desde o Star Citizen 5.0 a telemetria é opcional e vem desligada. Sem ela os guias funcionam, mas a aba **Ao vivo** não mostra os dados da nave e do personagem.

**Como verificar:** entre no universo com o SC Verse Guide aberto e olhe o indicador no topo do app. **"ao vivo"** quer dizer que está tudo certo; **"jogo desconectado"** quer dizer que falta ligar.

**Como ligar:**

1. No jogo, abra **Options (Opções) > Comms, FOIP, VR & Head Tracking**.
2. Coloque **Game Telemetry** em **Yes (Sim)**. Vale na hora.
3. Coloque também **Game Telemetry Actions** em **Yes (Sim)**, para os botões de comando do app.
4. Se a aba Ao vivo pedir a **senha da telemetria**, copie a **Game Telemetry Passphrase** nesse mesmo menu, cole no campo do app e clique em **Salvar**. Se um dia você clicar em **Regenerate** no jogo, cole a senha nova.

Ainda desconectado? Feche o jogo e o RSI Launcher (ícone perto do relógio > Quit) e abra de novo.

## O que tem

- **Guias:** notícias (atualizadas pela internet), naves (186, por categoria, com história, melhor uso e fits), mineração, salvage, combate, transporte, missões e blueprints (lê do Game.log quais você já tem).
- **Onde comprar/alugar:** toque no nome de um item ou nave para ver lojas e preços, as mais perto primeiro.
- **Ao vivo** (com o jogo aberto): sua nave e seu personagem, botões de comando com a explicação do que cada um faz (em ícones com o nome embaixo: segure o dedo para ver a explicação), mapa 3D de Stanton, Pyro e Nyx (o que há em cada lugar, tamanho dos hangares, o que ele compra e vende, pontos de salto criados por você e aviso da hora de sair do salto), consulta de jogadores na página pública da RSI e o Scanner (lê da tela, ao mesmo tempo, o número do scanner de mineração e nomes de jogadores).
- **Party no Ao vivo:** o líder aparece no topo de todas as abas, e o Painel tem uma tabela com quem está com você e quem entrou ou saiu. O jogo não manda a lista completa: quem já estava na party antes de você só aparece quando o jogo cita o nome.
- **Ferimentos e dano crítico:** a pé, o Painel e o MFD mostram o seu corpo em holograma, com o nível da vida. Se você se ferir, ele marca o local e a gravidade de cada ferimento, e o Painel diz qual cama médica trata. Se a vida cair rápido, o app avisa na tela, com bipe e com voz (dá para desligar em Personagem > Aviso de vida caindo). Quando a vida volta ao total, o ferimento leve some e os outros ficam como "aliviado", porque o jogo só dá por tratados na cama médica. Nem sempre o jogo avisa que há sangramento: o app também deduz pela queda contínua da vida.
- **Mais dados do jogo no Painel:** naves destruídas, crimes, prêmios, fila do hangar, prazo e dono do contrato, ping, FPS e desempenho do servidor.
- **Modo MFD** (Ao vivo > MFD): telas de cabine em tela cheia, com páginas de voo, escudo, energia, armas, quantum e alertas, que mudam sozinhas conforme a situação. Os botões da borda mandam comandos ao jogo.
- **Minério falado:** com o Scanner ligado, o app diz o nome do minério identificado ("Quantânio", "Gelo") junto com o texto na tela. Fala toda vez que identifica; com a mira parada no mesmo minério, fala uma vez só.
- **Comandos de voz** em português (Ao vivo > Voz): segure uma tecla e fale, ou diga uma palavra antes ("copiloto, trem de pouso"). Cada modo liga e desliga, e a aba traz a lista do que dá para falar. Vale também o nome de cada botão da aba Ações; os perigosos, como ejetar, só agem se ditos duas vezes. Testar microfones mostra de qual deles chega som, e o app avisa quando o microfone está mudo. O microfone vem desligado; a voz é entendida no seu PC, sem gravar nem enviar o áudio.
- **Configurações:** uma aba com tudo que se liga e desliga: cada som e voz (ou todos de uma vez), a voz que fala os avisos (seis opções em português, do computador de nave ao piloto no rádio, ou a do Windows), os textos na tela do jogo, o que o Scanner lê e o tema.
- Funciona no celular e no tablet na mesma rede Wi-Fi. O botão **Tela cheia**, no topo, esconde a barra do navegador, as guias e as margens; o botão **Menu** traz as guias de volta.

## É seguro para a conta?

O app usa só a telemetria oficial do próprio jogo, o arquivo Game.log e prints de um pedaço da tela lidos pelo OCR que já vem no Windows. **Não lê a memória do jogo, não mexe na rede, não injeta nada e não interage com o Easy Anti-Cheat.**

## Novo no Star Citizen?

Crie a conta com o código de indicação **STAR-WG2Y-KGMD** e ganhe 50.000 UEC de bônus ao comprar um pacote do jogo.

## Créditos e fontes

- Dados da comunidade: Star Citizen Wiki, SCMINER, SCMDB, Erkul, SPViewer, UEX Corp e notas oficiais da RSI. Conteúdo para o patch indicado no app; tudo é sugestão da comunidade.
- Leitor de assinatura inspirado no [OCRX](https://github.com/PetitCastor/ocrx-plugins), de PetitCastor (licença MIT).
- Ícones da aba Ações: [Tabler Icons](https://tabler.io/icons), de Paweł Kuna (licença MIT).
- Vozes dos avisos: geradas por computador com [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (licença Apache 2.0) e [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) (licença OpenRAIL-M), com efeitos próprios. Nenhuma imita ator ou personagem.
- Reconhecimento de voz: [Vosk](https://alphacephei.com/vosk/) e modelo vosk-model-small-pt-0.3 (licença Apache 2.0).

Projeto de fã, sem vínculo com a Cloud Imperium Games. Star Citizen® e Roberts Space Industries® são marcas da Cloud Imperium Rights LLC.

Para desenvolvedores: veja [LEIAME.md](LEIAME.md).
