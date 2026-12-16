# OnStepX: Bluetooth e testes de bancada

## Correção de parada e latência — 16/12/2026

Após o usuário relatar inversão inconsistente e pulso que só parou manualmente,
o transporte foi substituído por uma conexão INDI persistente, com escritas
ordenadas e cancelamento verificado imediatamente antes do envio. Consultas
de segurança direcionadas reais mediram 6–15 ms após a conexão inicial;
isso mede leitura de estado, não a latência física dos motores.

Cada parada invalida a geração de controle anterior. Comandos atrasados de uma
geração antiga são recusados. A resposta de parada também aguarda o encerramento
do worker anterior; o navegador descarta respostas antigas de leitura/comando.
O temporizador independente permanece ativo até confirmação de STOP, tenta
novamente quando faltam respostas e bloqueia novos pulsos se a parada falhar.
Callbacks de temporizadores antigos não podem afetar uma nova reserva.

As correções passaram em testes isolados, mas o problema físico de parada e a
inversão ainda precisam ser testados na nova versão, com autorização por movimento.
Nenhum novo movimento foi feito pelo agente nesta entrega. O rotacionador tem
[documentação própria](ROTACIONADOR-ONSTEP.md).

O usuário confirmou movimento físico de RA e DEC pela PWA em 16/12/2026, com motores fora da montagem. A controladora é uma FYSETC E4 com TMC2209. Inversão de sentido e velocidades maiores receberam correções posteriores: a versão atual passou nos testes isolados, mas ainda exige validação física. Não considerar a montagem 100% operacional antes de concluir os testes presenciais.

## Conectar pela PWA

Acesse `http://192.168.18.18/pwa/` e toque em **Bluetooth**, no menu lateral, para buscar, parear e conectar a controladora. O ícone **OnStepX**, na barra superior, abre Montagem; nele, **Testar motores RA/DEC e rastreio** abre os controles de teste, separados da comunicação. O rotacionador permanece em Enquadramento. O hostname `astroberry.local` está bloqueado pela proteção de rede local no navegador do usuário; a correção ficou para depois.

1. Use **Buscar ONSTEPX** e selecione a controladora.
2. Se necessário, informe o PIN e use **Parear**. O PIN é transitório e apagado do campo; não é armazenado nem registrado em logs.
3. Use **Conectar montagem**. A interface mostra separadamente os estados do Bluetooth, do driver e dos motores.

A conexão é Bluetooth clássico SPP pelo Raspberry Pi, não Web Bluetooth ou BLE no navegador. O pareamento válido existente é preservado. O endereço do equipamento e o canal não estão codificados no repositório; um novo binding consulta o SDP. Um `/dev/rfcomm0` associado a outro dispositivo é rejeitado.

Somente o driver real `indi_lx200_OnStep`, no servidor INDI existente em `127.0.0.1:7624`, abre a porta serial. A PWA não cria uma segunda conexão serial. Depois de conectar, anexa o perfil existente OnStep/GPSD ao Ekos sem `connectDevices` global ou inicialização automática de câmera, foco e rotador.

O driver pode iniciar rastreio ao conectar. A ponte solicita abort, rastreio desligado e direções desligadas, e confere a parada antes de liberar a bancada. Não há GoTo, Park ou Home automático. Não é garantido que o driver/firmware nunca produza um breve rastreio durante a conexão.

## Controles de bancada

O painel se chama **Testar motores**. Confirme **motores livres, fora da montagem**, e habilite os controles. A habilitação fica somente na memória, sem contagem regressiva, e não é restaurada após reinício ou perda de estado/conexão. Fechar, ocultar ou substituir o painel solicita parada e desabilitação.

- RA: leste e oeste. DEC: norte e sul.
- Pulsos de 0,4, 1, 2 ou 30 segundos, com parada automática.
- Todas as velocidades anunciadas pelo driver, incluindo Half-Max e Max. Max é o padrão do teste e usa a velocidade configurada para GoTo na OnStep; nenhum alvo ou GoTo é enviado por esses botões.
- Tocar no sentido oposto interrompe o pulso atual, aguarda parada confirmada e só então inicia o novo sentido. Uma parada explícita ou saída do painel cancela a intenção pendente.
- Teste de rastreio por 10 segundos.
- **Parar tudo** aborta os movimentos, desliga o rastreio e desabilita a bancada.

Captura ativa, propriedade de outro fluxo, montagem estacionada, erro da controladora, estado incompleto e desligamento do sistema bloqueiam novos movimentos. O erro da OnStep é mostrado na interface. Fechar ou ocultar a página também solicita parada.

**Regra para testes executados pelo agente:** pedir e aguardar confirmação específica antes de cada movimento, informando eixo, sentido, velocidade e duração. Avisar imediatamente antes. Uma confirmação de um pulso não autoriza uma sequência. Paradas de segurança continuam automáticas.

Os controles astronômicos existentes de GoTo, centragem e alinhamento polar mantêm suas próprias habilitações e limites. A bancada não valida sentido físico dos eixos, posição Home, sensores Hall, limites mecânicos ou precisão. Antes de instalar os motores na montagem, referenciar novamente a posição física e conferir esses itens.

## Parada independente da PWA

`astro-mount-link.service` mantém um broker local, separado da ponte HTTP. Ele executa como root com `NoNewPrivileges`, capabilities limitadas a `NET_ADMIN` e `NET_RAW`, e socket Unix `0660` acessível somente ao grupo astroberry. As solicitações também verificam o UID do processo. A ponte da PWA continua sem root e com sua proteção original.

As ações são fixas; não há execução de shell, comando arbitrário, URL remota ou porta serial livre. O helper e o broker instalados são arquivos pertencentes a root. Não foi mantida uma regra ampla de sudo para a PWA.

Antes de enviar movimento, registra-se uma reserva independente com prazo absoluto de **duração solicitada + 3 segundos**. A ponte aguarda o eco `setSwitchVector` do início pelo INDI; só então ativa a contagem do pulso, sem poder ultrapassar aquele prazo absoluto. Isso evita contar toda a duração enquanto o comando ainda está na fila do driver.

Se o cliente ou a ponte desaparecer, a reserva ainda expira e envia somente comandos de parada. Ausência de confirmação, cancelamento ou erro também solicita parada. O backend aguarda a atualização do driver antes de afirmar que os eixos estão parados. A parada tem prioridade sobre consultas HTTP. O daemon de energia continua com sua preparação e seus stops independentes.

Essas medidas não substituem uma proteção no próprio controlador. Perda de Bluetooth, INDI travado ou firmware sem resposta pode impedir a entrega do STOP. Não prometer parada mecânica garantida, nem precisão temporal do movimento equivalente à duração configurada.

## Instalação e arquivos

`bash deploy/install-mount-link.sh` instala apenas o helper, o broker e sua unidade. Requer BlueZ (`rfcomm` e `sdptool`), `python3-dbus` e `python3-gi`, já disponíveis no Pi desta instalação. Não instala pacotes nem reinicia Bluetooth, INDI, KStars ou rede.

O instalador é idempotente e inicia a nova unidade. Para atualizar um processo já ativo, reiniciar somente o broker e a ponte própria, após confirmar ausência de operações. Não executar o instalador geral legado. O serviço original `onstep-bt.service` foi preservado.

Principais arquivos:

- `integration/mount_bluetooth.py`: BlueZ, agente de pareamento e RFCOMM.
- `integration/mount_bluetooth_service.py`: IPC restrito e guarda independente dos pulsos.
- `integration/mount_link.py`: integração com o driver real e fluxo da bancada.
- `integration/readonly_api.py`: rotas isoladas, origem, CSRF e validação HTTP.
- `frontend/mount-link-ui.js`, `frontend/index.html`, `frontend/style.css`: interface.
- `deploy/astro-mount-link.service`, `deploy/install-mount-link.sh`: instalação.

Rotas: `GET /pwa/bridge/mount-link` e `POST /pwa/bridge/mount-link/{scan,pair,connect,disconnect,arm,release,jog,tracking,stop}`. Nenhuma rota global `/api` ou `/ws` foi adicionada.

## Validação realizada e pendências

A busca e o pareamento idempotente da ONSTEPX já pareada foram testados. O link RFCOMM abriu; o driver conectou, e o Ekos ficou anexado com estados 2/2. Rastreio e direções desligados foram confirmados.

Inicialmente, a OnStep reportou `Below Horizon Limit`: considerava a origem próxima ao polo norte, com o local no hemisfério sul. O usuário autorizou redefinir a referência virtual da bancada. Após salvar o estado em backup privado no Pi, foi enviado apenas **Set Home**, uma vez, sem Go Home ou busca por sensores. A referência passou ao polo sul. Isso não valida Hall nem uma posição física.

Os pulsos e o teste de rastreio tiveram ecos On/Off e parada confirmados pelo driver, porém o usuário não percebeu rotação. Um teste único de RA por 2 segundos a 48× também ficou sem rotação observada; a inspeção da serial confirmou `:Me#` e comandos de parada. A contagem após confirmação do INDI foi implementada depois desse teste. Sua eficácia física depende de novo teste autorizado.

Testes sem hardware:

- `verify-mount-link.py`: seleção de driver real, direções, armar/desarmar, duração, velocidades, horizonte, cancelamento, confirmação de início e idempotência.
- `verify-mount-link-api.py`: rotas, origem, CSRF, JSON e parada prioritária.
- `verify-mount-watchdog.py`: processo separado, cliente ausente, reserva, ativação e cancelamento, usando servidor INDI falso.
- Regressões da API existente, Power Control e assets.

O navegador Edge, em 900 × 410 e DPR 2,75, validou o DOM, CSS e módulo reais com fixtures offline: painel dentro do viewport, busca, pareamento, conexão, PIN apagado, habilitação explícita, pulso 48×/2 s, rastreio e parada. Nenhum comando desse teste de interface alcançou hardware. A validação física no Redmi permanece separada.

Ainda faltam confirmar a rotação dos dois motores, os sentidos e o rastreio; diagnosticar a integração do driver/firmware caso continuem imóveis; e validar a montagem física. Pareamento de um dispositivo novo com PIN e perda/reconexão física não foram induzidos para não destruir um vínculo válido. Não desabilitar limites para fazer um teste passar.

## GPS, PPS, relógio e orientação

Foi observado GPS 3D com 7–8 satélites usados, contador real de PPS na GPIO18 e Chrony selecionando PPS com base GPS. A PWA antes rejeitava a hora porque o TPV desta saída do gpsd não incluía `leapseconds`.

Agora, três épocas UTC 3D estáveis podem ser corroboradas por PPS UTC fresco e concordante do mesmo receptor. Outro receptor, PPS atrasado, divergente ou inválido é rejeitado. Campos de hora do sistema presentes no relatório PPS não são usados para validar GPS. O KStars passou de `waiting-gps` para `synchronized` em leitura real, sem registrar coordenadas.

O relógio discreto junto de GPS e bateria usa UTC validado do gpsd, avança por tempo monotônico e expira ao perder dados recentes. O fuso IANA padrão é o do celular e pode ser ajustado no painel GPS; ele não é inferido automaticamente da latitude. O funcionamento é offline.

Em retrato, o fundo continua escurecido e a interface bloqueada; uma animação mostra um celular girando com setas. A preferência de reduzir animações usa uma figura estática. O teste de navegador confirmou relógio real, fuso, animação, cobertura fixa da tela e alternativa sem movimento, bloqueando todos os POSTs.

A proteção de bateria em 9,6 V permanece ativa e independente. A bateria anterior descarregou durante esta etapa e foi substituída pelo usuário. Sem journal persistente, não foi possível auditar a causa exata daquela saída da rede. O teste de poweroff ocioso de 14/12 teve corte físico confirmado pelo usuário; não foi repetido nesta etapa.


16/12/2026 ? Testes longos de bancada autorizados: op??o de 30 s em RA/DEC, guardas e parada independente preservadas; velocidades at? 48?. Agente aguarda confirma??o espec?fica antes de cada eixo/sentido, sem movimentos autom?ticos. Rotacionador conectado informado pelo usu?rio; reconhecimento e integra??o f?sica ainda pendentes. Corre??o do hostname adiada a pedido; usar IP, pois navegador do usu?rio bloqueia assets por prote??o de rede local. Git do Pi apresentou 32 objetos vazios ap?s reinicializa??o; recupera??o pendente, n?o afirmar integridade do clone.

16/12/2026 ? Teste autorizado individualmente: RA leste, ?ndice7/48?, dura??o30s. Primeiro ARM bloqueado409 antes de qualquer jog; STOP confirmado, novo ARM aceito. ?nico jog30s aceito; driver indicou moving=true e erroNone, final idle/movingfalse/trackingfalse e STOPok. Observa??o f?sica do usu?rio ainda pendente; n?o inferir rota??o s? pela telemetria. Bateria11.710V durante teste. INDI LX200 OnStep exp?e ABS_ROTATOR_ANGLE/ROTATOR_ABORT_MOTION/ROTATOR_HOME/limites/backlash; nenhum comando ao rotacionador, DEC ou Home enviado.


16/12/2026 - Atualizacao dos testes de motores: usuario confirmou RA e DEC fisicamente pela PWA. Painel Testar motores, habilitacao RAM sem prazo/countdown, desabilita ao sair/perder estado/reiniciar/Parar tudo. Todas as velocidades reais incluindo Half-Max/Max, Max padrao, sem enviar alvo/GoTo. Pulsos ate30s continuam limitados e protegidos por broker independente. Inversao por clique: STOP keepEnabled booleano, parada confirmada, aguarda workerocioso antes de novo jog; STOPexplicito/saida cancela intencao pendente. RespostaHTTP aceita rapidamente, leitura de seguranca feita no worker sob gate; guardas imediatas camera/ownership preservadas. GPS somente reserva gate quando precisa APLICAR sincronismo, revalida seguranca sob gate; polling readonly sem reservar motores. Fixtures/backend/API/GPS e navegadoroffline verificaram Max, ausencia decontador e Norte->STOP->Sul; nova velocidade/inversao fisicas ainda pendentes, nenhum novo movimento executado pelo agente. BackupPi motor-controls-20261216-044655. GitPi:32objetos vazios restaurados exclusivamente da copia local integra, SHA1/zlib e fsync, originais vazios preservados em backup; fsck sem erro (blobsdangling preservados). Hostnameadiado; usarIP. Bateria11.461Vobservada, protecao9.6Vativa.


16/12/2026 - Usuario confirmou corrigidos disparos indevidos e mensagens de parada/inversao; ainda relata atraso fisico e exige resposta imediata. Rotacionador informado conectado na porta errada; teste fisico adiado pelo usuario. Preservar paradas/epochs. Diagnostico passivo strace somenteRAM, sem movimento: 17consultas de estado por rodada, cerca0.568-0.985s por rodada com polling1000ms; esperas totais4.841/5s, maiorwait0.066s. Indica gargalo no fluxo sincrono do driver/Bluetooth; latencia fisica ainda NAO medida. Nenhuma alteracao do driver original, baudrate, polling, firmware ou instalacao de pacotes. HeadersINDI/cmake ausentes noPi.
Otimizacoes seguras: TCP_NODELAY no canal proprio; nao reenviar TELESCOPE_SLEW_RATE quando velocidade selecionada ja e a desejada. Instrumentacao retornada em latencyMs mede safetyRead/speedReady/watchdogReady/sentToIndi/indiAcknowledged em milissegundos cumulativos, sem dados sensiveis. FixturesMount/channel/rotator/API passaram. BackupPi motor-latency-20261216-054155. Usuario foi consultado para UNICO teste RA leste Max30s; SEM resposta ate agora, nenhum novo movimento feito. Nao declarar resposta instantanea resolvida; medir driver e movimento aposconfirmacao. Bateria~11.06V, protecao9.6Vpreservada.
