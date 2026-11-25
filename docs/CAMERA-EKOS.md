# Câmera real pelo Ekos — primeira etapa, 24/11/2026

O usuário autorizou iniciar o controle real pela câmera, deixando a montagem
para depois. Esta autorização substitui a restrição histórica de captura
exclusivamente simulada **somente para a câmera**. Nenhum teste físico foi
executado nesta entrega; a câmera não estava disponível no Ekos.

## Como usar

1. Conecte a câmera ao Pi e use um perfil de câmera no Ekos/INDI
   local, porta 7624. Ela deve estar conectada e selecionada como câmera
   principal do Capture. O agendador deve estar ocioso. A PWA ainda não cria
   nem inicia perfis/drivers do Ekos; não inicia outros equipamentos.
   Se houver montagem conectada, habilite-a primeiro em **Montagem real · Ekos**.
   A câmera aceita essa montagem explicitamente reconhecida e coordena as
   operações. Um perfil somente câmera continua funcionando.
2. Na PWA, abra Câmera > Usar câmera real · Ekos > Atualizar estado.
3. Confira o dispositivo e toque Habilitar esta câmera. Esta ação não captura.
4. Configure exposição, quantidade, tipo de frame, alvo, formato e opções
   realmente informadas pelo driver. Toque Capturar e salvar no Pi, ou use o
   disparador circular. Esses botões passam a acionar a câmera real.
5. Pausar aguarda o frame atual terminar, conforme o Ekos. Retomar prossegue
   a continuação pausada pelo toggleSequence nativo, somente quando Paused;
   Interromper captura chama abort com o trem retornado por start, nunca
   abort vazio (que abortaria todas as câmeras). O controle de pausa da simulação,
   que congela o tempo no meio da exposição, continua separado.

A indicação CÂMERA EKOS · OUTROS SIM permanece visível. Montagem, GoTo,
rotador, foco e bateria seguem simulados/indisponíveis. A home agora é o
planetário. Live View usa streaming nativo quando disponível; arquivos podem
ser baixados pelo botão Arquivos. Preview FITS/RAW, histograma e auto-stretch
agora estão implementados; ver [câmera e alinhamento polar](ALINHAMENTO-POLAR.md)
e [planetário, Live View e arquivos](PLANETARIO-LIVE-ARQUIVOS.md).

## Drivers e capacidades

Não existe dependência de Canon ou de um modelo específico. A ponte usa a
câmera principal escolhida no Capture do Ekos. Limites de exposição, tipos
de frame, lista de ISO, modo do sensor e codificação são lidos das definições
INDI locais. Câmeras dedicadas sem ISO não recebem uma lista fictícia de ISO.
FITS e formato nativo só aparecem se informados pelo driver. Nativo preserva
a extensão gerada pelo equipamento; não significa converter qualquer câmera
para RAW ou JPEG. Ganho/offset agora são opcionais quando o driver informa
propriedades graváveis reconhecidas; campos vazios preservam o driver e
valores escolhidos entram na ESQ da exposição. Binning não é configurável
na interface; a fila nativa usa o padrão 1×1. ROI não é alterada.

Não prometer compatibilidade física validada com todas as câmeras. O código
usa propriedades padronizadas e recusa capacidades/contratos ausentes. O
driver específico, os limites mínimos de exposição da DSLR e os formatos
precisam ser conferidos em equipamento real. Outros dispositivos independentes
continuam recusados; a exceção é a montagem explicitamente habilitada na PWA.
Movimento ou estado incerto da montagem bloqueia novos disparos. Ver
[montagem, GoTo e polar](INTEGRACAO-MONTAGEM-GOTO-POLAR.md).

## Nomes e pastas

Destino privado no Pi, não publicado pelo Caddy:

```text
~/Astroberry-Capturas/m42_24112026/light/20261124-010203-<id>/
  light-m42-24112026-0001.fits
  light-m42-24112026-0002.fits
  sequence.esq
  session.json
```

Cada alvo/data cria a raiz `alvo_ddmmaaaa`, com tipos e lotes dentro dela.
Os diretórios da organização anterior são preservados. O nome do arquivo é
`tipo-alvo-ddmmaaaa-número.extensão`. A extensão real é definida
pelo Ekos/driver. Data e fuso vêm do **Pi**, no início do lote, e ficam fixos
até o lote terminar, inclusive se atravessar meia-noite. Data por frame em
lotes que atravessam a meia-noite é um refinamento futuro. Sem alvo, usa
`sem-alvo`. O alvo selecionado no planetário preenche o campo ao entrar no
modo real; pode ser editado sem executar GoTo. Espaços, acentos e separadores
são normalizados em um nome seguro, sem permitir caminhos arbitrários.

Separar pastas por tipo é opcional. Cada lote recebe diretório exclusivo;
a numeração nativa `%s4` impede colisões dentro da sequência. Não renomeia
nem apaga arquivos antigos. A PWA mostra o padrão e o progresso informado
pelo Ekos, não afirma que verificou a integridade de cada arquivo físico.
Os arquivos ESQ/JSON só são criados quando iniciar uma captura real.

O botão Light/Dark/Flat/Bias ao lado do disparador e o seletor no painel
alteram apenas a configuração. Não capturam, não acionam tampa/servo,
iluminação, montagem ou outros motores. Calibração nesta fase é manual.

## Contrato e isolamento

`integration/camera_control.py` faz chamadas D-Bus com destino único do
KStars e uma lista fixa de métodos Capture. Não há RPC genérico ou shell.
Introspecção confere as assinaturas antes de habilitar comandos. O formato
ESQ 2.6 foi conferido na fonte oficial da geração 3.8, commit
`596aa14152a329996c49765baf941ea70cee4157`. O módulo ausente não é iniciado
automaticamente para inspecionar ou testar.

A fila mínima desabilita refoco/guiagem/dithering, sem scripts, rotação,
filtro, temperatura ou ações de calibração. Upload Client salva no Pi por
meio do próprio Ekos. Uma fila externa existente é recusada e preservada.
Proprietário D-Bus, câmera, quantidade, exposição, tipo e padrão de nome
são verificados antes de continuar a fila da PWA. Não editar simultaneamente
a fila no Ekos. O seletor de câmera/perfil completo na própria PWA ainda é
uma etapa futura.

Rotas somente sob `/pwa/bridge/camera` na ponte já existente, bind
127.0.0.1:8767. GET é leitura. POST aceita apenas arm/release/start/pause/
resume/abort, mesma origem, token CSRF da instância e JSON limitado.
Não há CORS nem autenticação adicional de usuários: o acesso continua
confiando na rede local/AP existente. Não expor a ponte à internet.
IDs de requisição e uma trava serial impedem duplicação de comandos recentes;
respostas incertas não são repetidas automaticamente. Comandos pendentes
bloqueiam novo início até confirmação do estado observado. Reiniciar a ponte
perde a propriedade da fila em memória; uma captura que permaneça no Ekos
exige conferência/interrupção por lá antes de habilitar novamente a PWA.
Não reiniciar a ponte durante captura real.

A unidade de usuário mantém o nome histórico
`astro-pwa-readonly-api.service`, mas agora tem comandos de câmera; health
declara isso. O coletor de telemetria continua estritamente somente leitura.
Caddy, serviços originais, firewall, rede e drivers foram preservados. Não
executar install.sh nem registrar automaticamente o service worker.

## Validação

`verify-camera-control.py` usa D-Bus e definições falsas, sem hardware:
capacidades, os quatro tipos, nomes, filas, concorrência, resposta incerta,
pausa/retomada/abort e preservação de arquivos. `verify-readonly-api.py`
exercita HTTP somente em loopback com comandos substituídos por fixtures.
Testes de telemetria, catálogo, sequência simulada e assets permanecem.
No navegador, o Pi real respondeu Ekos não pronto e bloqueou o disparador.
Comandos de teste no navegador foram inteiramente interceptados, incluindo
50% no anel, contador 1/3, câmera dedicada sem ISO e retorno à simulação.

Pendente: primeira exposição curta e streaming com a câmera presente,
conferência do arquivo/nome/extensão no Pi e teste físico no Redmi. Depois,
validar preview FITS/RAW e configurar perfis pela PWA, antes da integração da
montagem. O assistente polar de três soluções e rotação manual de AR está
documentado em [ALINHAMENTO-POLAR.md](ALINHAMENTO-POLAR.md), ainda sem
validação física ou movimentos automáticos.

Referências: [Capture D-Bus](https://api.kde.org/legacy/kstars/html/group__CaptureDBusInterface.html),
[salvamento e tipos](https://kstars-docs.kde.org/en/user_manual/ekos-capture.html),
[fonte ESQ 3.8](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/ekos/capture/sequencequeue.cpp).
