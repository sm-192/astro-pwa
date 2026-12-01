# Indicador de satélites

O SVG fornecido pelo usuário aparece na faixa inferior, imediatamente antes da
bateria. A contagem é **em uso / visíveis**, por exemplo `8/12`. Não representa
conexões de rede: são satélites usados na solução e relatados na visão do céu.

- Verde: TPV recente informa posição 2D ou 3D.
- Laranja: contagem disponível, sem posição recente válida.
- Cinza e `—/—`: leitura não autorizada, gpsd indisponível, dados vencidos ou
  múltiplos receptores sem seleção. Zero só aparece quando efetivamente informado.
- Tocar no ícone explica o estado e a contagem. Não configura nem conecta hardware.

## Fonte e isolamento

`GET /pwa/bridge/gps` usa `integration/gps_status.py`, com uma única assinatura
JSON WATCH no gpsd já existente em `127.0.0.1:2947`. Não abre UART, altera baud,
envia DEVICE, inicia/reinicia gpsd ou interfere no INDI. O endpoint de contagem
continua sem coordenadas. `GET /pwa/bridge/gps/observer` fornece posição/horário
validados à própria PWA, pelo acesso LAN/privado existente. Valores ficam apenas
em RAM e no navegador; não são gravados no Git, arquivos, logs ou armazenamento
do navegador. Não expor essa rota publicamente; não há nova autenticação nela.

SKY fornece satélites e o indicador `used`; gnssid/svid (ou PRN legado) evitam
duplicar bandas do mesmo satélite. Se não houver lista, nSat/uSat podem fornecer
contagens. SKY somente com DOP não renova nem apaga a contagem anterior; lista
explicitamente vazia continua significando zero. TPV fornece mode, sem usar
status de posição simulada. Dados vencem
em 15 segundos, inclusive o fix, e somem ao perder conexão. Mais de um receptor
recente produz estado indisponível em vez de somar equipamentos diferentes.

Protocolo: [documentação oficial gpsd JSON](https://gpsd.gitlab.io/gpsd/gpsd_json.html).
Mode é estado informado, sem certificado de precisão. O observador do Stellarium
agora recebe a posição. KStars/Ekos, INDI, relógio do sistema e montagem não são
sincronizados/acionados automaticamente.

## Autorização concedida e validação real — 29/11/2026

O usuário confirmou aquisição GPS e autorizou testes/implementação. Criado neste
Pi o marcador privado `~/astro-pwa/run/gps-monitor.enabled`; é persistente e não
versionado. Sem ele, a rota retorna `awaiting-authorization` sem abrir socket.
Outro Pi precisa de autorização própria. Remover o arquivo interrompe a assinatura em até
cerca de dois segundos, limpa o estado e bloqueia novas leituras.

O arquivo é uma trava operacional local, não autenticação de usuários. Não há
botão HTTP para habilitá-lo e não deve ser criado por testes.
Ao habilitar, a contagem começa quando uma página visível consulta a rota.
Atualização visual a cada cinco segundos, sem consultas do navegador em segundo
plano. Sem dados válidos, nunca mostrar números fictícios.

## Posição, altitude e tempo

- Fix2D fornece latitude/longitude. Altitude de relatórios 2D não é tratada como
  medida válida. A projeção usa referência0m enquanto a interface informa altitude
  indisponível; isso não é leitura nem é levado aos botões de controle.
- Fix3D usa altMSL no planetário e altHAE (elipsoidal) nos formulários, quando
  finitas/recentes. Não confundir esses referenciais de altitude.
- UTC GNSS exige três épocas 3D distintas consecutivas/consistentes e informação
  válida de segundos intercalares. Até lá, hora do Pi, explicitamente identificada.
  Não alterar relógios/sincronização do SO. Perda de fix/dados vencidos limpa o
  contexto vivo; a projeção pode manter a última localização visual, sem fix ativo.
- Montagem e polar sincronizam os campos automaticamente ao receber fix3D recente
  com altitude elipsoidal, sem botão de cópia. Não submetem formulários, armam
  dispositivos, capturam ou iniciam GoTo/PAH. Durante movimento/operação, o local
  da montagem fica fixado; o assistente polar fixa o local ao preparar a medição,
  preservando-o nas três imagens. Um novo preparo usa o GPS atual. Perda de fix
  limpa campos derivados de GPS quando o formulário ainda está ocioso; não apaga
  medições preparadas. Sem GPS, entrada manual continua disponível. As guardas de
  KStars/local/horário/limites continuam ativas; sincronização KStars ainda separada.
- Giroscópio continua relativo: GPS não calibra bússola nem apontamento absoluto.

Real no Pi: fix evoluiu2D→3D,5satélites usados e16–19visíveis durante amostras.
Endpoint/planetário móvel emulado confirmaram posição/altura/UTC GNSS aplicados
ao motor Stellarium sem imprimir coordenadas. Preenchimento dos dois formulários
passou com todos os POSTs bloqueados; nenhum comando foi emitido. Não substitui
validação de precisão astronômica, do Redmi físico, de motores ou alinhamento.

## Verificação

`tests/verify-gps-status.py` testa autorização, contagens, duplicação de bandas,
expiração, desconexão e privacidade com transporte falso. `verify-gps-ui.cjs`
testa os estados DOM sem rede. `verify-readonly-api.py` usa monitor substituído,
HTTP loopback isolado e valida origem, caminho e ausência de comandos POST.
Esses testes são fixtures; a aquisição física e o caminho visual real também
foram verificados nesta sessão, sem desligar/reconfigurar gpsd/UART ou a antena.

Correção do esclarecimento anterior: o usuário informou **GPIO14/15**, equivalentes
aos pinos físicos **8/10**. A sugestão anterior de corrigir pinos físicos 14/15
foi baseada numa informação posteriormente corrigida; não prescrever troca de
fiação sem conferir TX/RX cruzados e GND. Comunicação real agora confirmada.


## Sincronizacao nativa automatica GPS - 01/12/2026
Usuario confirmou incluir KStars/Ekos. integration/gps_kstars.py acompanha GPS autorizado na ponte existente, independentemente do navegador. Requer fix3D recente, altitude MSL valida e UTC GNSS confiavel. Resolve somente KStars ja aberto, sem iniciar Ekos/drivers. Usa setGPSLocation, confirma leitura e converte UTC pelo fuso retornado antes de setLocalTime; relogio astronomico em velocidade1 e ativo. Nao modifica relogio do SO. Sincronizacao adiada enquanto Ekos/INDI da sessao estiver conectado, controles armados, captura/live/movimento ou polar preparado; nenhum reset automatico. Reaplica no novo processo, mudanca de local/altitude significativa ou apos15min ociosos; evita jitter. API GET so consulta estado, sem executar setters; worker iniciado apenas no main. Status sanitizado em kstarsSync no GPS, sem coordenadas/logs na ponte. KStars pode registrar localizacao em logs privados nativos; nunca exportar esses logs/configuracoes para Git. Backup verificado backups/gps-kstars-20261201-085509. Testes fixtures sem hardware incluem guardas/fuso/meia-noite/reinicio/throttle. Validacao fisica GPS atual registrada ao final da entrega.

Conclusao01/12: fonte e worker publicados, ponte propria recarregada apos conferir controles desarmados/ociosos e ausencia de LiveView/captura/polar/alinhamento. Testes GPS, observador, DOM, guardas nativas, API e assets passaram. GPS real no momento retornou no-data/waiting-gps; portanto sincronizacao nativa com fix real ainda NAO validada. Nenhuma coordenada ficticia foi aplicada no KStars e nenhum equipamento acionado. Atualizar /pwa/?v=gps-kstars-20261201. Sem pacote/rede/Caddy/UART/gpsd/clockSO alterados. A autorizacao expressa para KStars substitui a restricao da fase29/11; notas historicas de pergunta pendente referem-se ao estado anterior.


## Etapa1 GPS - 01/12/2026: sessao conectada ociosa
Esta etapa substitui a exigencia anterior de desconectar Ekos/desarmar controles. O worker verifica Ekos/INDI estaveis (0/0 ou2/2), modulos existentes Scheduler/Capture/Focus/Align/Guide, slew/flip e propriedades INDI de exposicao, streaming, movimentos, foco e rotacao. Tracking ou operacao pendente/pausada impedem atualizar; estado desconhecido falha fechado. Nenhum setter INDI foi adicionado. Guardas PWA preservam captura/LiveView/movimento e local de polar preparado. Controles apenas habilitados nao bloqueiam. Leitura GPS falha sem matar worker; perda de fix invalida sucesso anterior e readquisicao sincroniza novamente; mudanca manual de local KStars e detectada. Lat/lon+MSL e UTCGNSS atualizam apenas relogio astronomico; SO/UART/gpsd/rede preservados.
Backup verificadoPi backups/gps-stage1-20261201-090810. Fixtures sem hardware exercitam sessao conectada ociosa, todosmodulosocupados, pausa, tracking, INDI Busy, falha/reconexaoGPS, fuso, jitter e restart. GPSreal fix3D4/16 e UTCGNSS; leitura nativa confirmou localizacao igualGPS. Ekos real estava desconectado: caminho conectado validado emfixtures, sem iniciar drivers apenas para teste. Recuperacao de sinal testada emfixtures, sem desligar receptor emcampo. URL /pwa/?v=gps-stage1-20261201. Nenhum motor, captura ou comandodeequipamento acionado.

Validacao final real01/12: fix3D5/17, UTCGNSS confiavel, estado synchronized, local nativo igualGPS. Horario astronomico conferido independentemente via getObjectPositionInfo(Sirius), coordenadas horizontais/equatoriais e tempo sideral Astropy offline: discrepancia equivalente0.71s (sem registrar coordenadas). Servico da ponte ativo; testes GPS/nativeguard/API/assets/DOM passaram. Ekos conectado ocioso exercitado emfixtures, nao com drivers reais nesta sessao.


## Relogio do sistema primario GPS - 01/12/2026
Usuario autorizou OSporGPS e NTPsomenteconferencia, sem dependencia de internet. Chrony4.6.1 ja instalado/ativo tinhaSHM0, masNTPera selecionado. BackupverificadoPi gps-system-clock-20261201-092653 inclui configoriginal ePIDs. Receita deploy/chrony-gps.conf instalada em /etc/chrony/chrony.conf: SHM0GPS unica fonteajustavel, poolNTPnoselect, fontesDHCP/externas excluidas, rtcsync e makestepinicial preservados. Nao instala pacotesnem alteraUART/gpsd/Caddy/rede. Somentechrony reiniciado paraaplicar. Offsetserial+0.122592 medidonestePi/M8NantesporNTP; nao ecalibracaouniversal. PPS0atualptp0naoeGPS; PPSnaohabilitado.
Validacao: #*GPS e ReferenceIDGPS/stratum1/LeapNormal, NTPSynchronizedyes. InternetNTPtestadaapenascomparacao (N emselectdata), diferencasobservadas~0.9-5ms, semprometerprecisaoabsoluta (entradaNMEAsemPPS, incertezaestimada~0.3s). Teste chronyc offline deixou0fontesonline/4offline; GPScontinuouselecionado eamostrasnovas, comprovandoindependenciadeNTP semderrubarSSH. ConsultasNTPretomadasonline/burstparacomparacao. PIDsKStars/PWA/gpsd/Caddypreservados. FinalGPS3D4/17, UTCgpsd, KStarssynchronized. Semcaptura/motor.
NoGPSsemfix: holdoverdoChrony/RTC, NTPnaoassume. Readquisicao retoma fonteGPS. PoliticabootpersistenteporChronyenabled e gpsd.socketenabled; naofoireiniciadoPi, arranquefisicoaindaaguardatesteemcampo. SemalterarGPSparainduzirperdaduranteestaetapa. OclockLinux/KStars/planetario agora temGPScomofonteprimaria; mododatavisualcontinuaisolado. Ver docs/GPS-HORA-SISTEMA.md. Estaautorizacaosubstitui notas anteriores proibindoOSclock/adiandointegracao.
