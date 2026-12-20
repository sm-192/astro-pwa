# Astroberry PWA — instruções do repositório

- Responder em português brasileiro. Consultar `ESPECIFICACAO.md` e os registros
  mais recentes de `CONTEXTO.md` antes de alterar o projeto.
- **Todos os commits e pushes devem ser feitos na branch `desenvolvimento`**, seja
  código, documentação, testes, assets ou receitas de mudanças aplicadas no Pi.
  Não criar branches de tarefa nem fazer commits em `master`/`main`. Esta regra
  substitui o fluxo histórico em branches `feature/*` e `fix/*`.
- Antes de commitar, conferir branch, status e diff. Ativar as proteções locais
  versionadas conforme `docs/REPOSITORIO.md`.
- Mudanças funcionais no Pi precisam de fonte ou receita sanitizada no repositório.
  Utilitários pessoais de desenvolvimento ficam fora dele; versionar somente
  componentes e receitas pertencentes ao Astroberry.
  Não considerar um clone instalável só porque o código foi publicado: registrar
  dependências, configuração, dados externos e validações pendentes.
- Nunca versionar credenciais, chaves Bluetooth/SSH/Tailscale, Wi-Fi, bancos de
  perfis pessoais, coordenadas, capturas, backups ou marcadores de autorização.
- Acessar o Pi somente por `ssh Astroberry`; conferir hostname e usuário antes
  de operar. Backups datados/verificados somente no Pi antes de editar arquivos.
- Preservar alterações existentes e arquivos não rastreados. Não recriar cópias
  volumosas de catálogos ou backups no Windows.
- Não executar `install.sh`/`uninstall.sh`, instalar pacotes, alterar rede/Caddy ou
  reiniciar serviços originais sem autorização específica. Testes de hardware
  requerem autorização da etapa; não executar regressões físicas automaticamente.
- GPS real autorizado em29/11/2026, após confirmação de fix pelo usuário. Marcador
  local `run/gps-monitor.enabled` habilita leitura contínua gpsd e não vai ao Git.
  Contagem e posição/UTC reais validados no planetário; GPS3D sincroniza os
  formulários ociosos automaticamente, sem ações físicas, preservando o local
  de operações/medições iniciadas. Não alterar UART/gpsd/relógio/KStars nem acionar
  outros equipamentos por inferência. GPIO14/15 equivalem aos físicos8/10.
  Nunca versionar/exibir em logs coordenadas reais ou relatórios brutos do GPS.
- Nunca reiniciar a ponte própria durante captura, Live View ou movimento. Ações
  físicas dependem de habilitação explícita, capacidades e guardas existentes.
- Exceção de interface autorizada em 20/12/2026: motores usam conexão pronta,
  ajuste e execução direta, sem caixas de motor livre, ARM ou botão Habilitar.
  Não recriar essas etapas na PWA. Abrir painéis/conectar não inicia movimento;
  limites, propriedade da conexão, intertravamentos e paradas continuam ativos.
  Definir zero conserva a confirmação da mudança de referência. Esta exceção
  não autoriza o agente a fazer testes físicos sem confirmação de cada movimento.
- Interface isolada em `/pwa/`, sem rotas globais `/api` ou `/ws`, recursos externos,
  registro automático de service worker ou acesso público automático.
- Administração INDI: conferir existência, tipo FIFO e proprietário do canal
  antes de trocar drivers. Se `/tmp/indiFIFO` estiver removido, não escrever pelo
  descritor antigo em `/proc/.../fd`: isso já encerrou o servidor em duas sessões.
  Consultar `docs/ROTADOR-VALIDACAO-20261220.md` e coordenar recuperação ociosa.
- Tailscale autorizado e instalado no Pi/Windows em29/11/2026. Ambos autenticados;
  **SSH direto é prioritário quando Pi e computador estão na mesma rede.** Alias
  `Astroberry` usa LAN por padrão. Tailscale somente para uma ação solicitada pelo
  usuário quando o Pi estiver fora dessa rede; não usar como fallback de simples
  falha do SSH local sem confirmar o contexto de rede, nem iniciar tarefas por
  estar disponível. A rota privada fica em `Astroberry-Tailscale`; ferramentas
  continuam usando alias `Astroberry` com HostName explícito somente nesse caso.
  Preservar DNS/rotas locais, SSH nativo e chave conhecida. Não publicar via Funnel,
  anunciar exit node/sub-redes ou versionar estado/chaves/links de login. SSH/PWA
  pela internet móvel validados no hotspot Redmi em29/11, com dados móveis
  confirmados pelo usuário. Perfil Redmi salvo/autoconnect, prioridade abaixo
  da Martins; AP original preservado. Não trocar Wi-Fi sem coordenar com usuário.
  Usuário decidiu manter a suspensão atual do Windows; não alterar energia.

- Excecao expressa confirmada pelo usuario: sincronizar automaticamente localizacao
  e horario astronomico do KStars/Ekos a partir de GPS3D+UTC GNSS confiavel.
  Permite Ekos conectado e controles habilitados quando ociosos; requer ausencia de operacao ou
  medicao polar preparada. Esta autorizacao substitui a restricao acima para
  KStars apenas; nao permite alterar relogio do SO, UART/gpsd ou acionar hardware.

- Autorizacao expressa01/12: relogio do SO deve usar GPS como unica fonte de ajuste.
  Chrony existente configurado por deploy/chrony-gps.conf, NTP somente noselect
  para comparacao. Esta excecao substitui a proibicao anterior apenas para
  sincronizacao do SO. Nao ativar PPS sem sinal fisico verificado; pps0 atual ePTP.
  Preservar gpsd/UART/rede. Backup/validacao antes de alterar Chrony.

- PPS GPIO18 opcional autorizado01/12 mesmo sem fio: overlay pps-rp1/input/pulldown,
  Chrony lockGPS/preferPPS, fallbackserial. Helper identifica DeviceTree/GPIO18
  sem assumir ppsN; ausencia gera config vazia. Esta autorizacao substitui a
  restricao anterior de preparar PPS apenas apos fio. Nao gerar pulsos nem
  afirmar validacao fisica/precisao enquanto o sinal nao estiver conectado.

- Etapa2 em09/12: shared profile OnStep/GPSD pode ser ANEXADO sem connectDevices,
  camera opcional, sem troca de perfil ativo nem conexao global. Ler
  docs/ETAPA2-ONSTEP-HALL.md. TrackingON preexistente foi desligado; nao iniciar
  tracking/motores para testar. HomingHall nao confirmado: GO/SET nao sao prova
  de busca/posicao referenciada. Home somente capabilitiesreadonly; semcomandos.
  GPS3D/KStars agora validado com Ekos conectado ocioso, incluindo Focus
  multitrain e Mount sem flip property. Motores/sensores/reconexaoBT fisica pendentes.

- Power Control V0.4 implementado10/12: ler docs/POWER-CONTROL.md. Placa AUSENTE.
  Servico astro-power independente, atual SIMULATION/real_shutdownfalse, MCU
  simulado desconectado. Nao habilitar hardware/corte nem testar desligamento
  real sem autorizacao expressa. GPS2D=0x11/3D=0x12; leitura5/write1 semregistrador.
  I2C centralizado no daemon; hook final exclusivo poweroff assume lock depois
  dele, nunca rebate reboot. Timer30s nao garante termino; GPIO handshake apenas
  proposto. Backend continua ponte8767/RESTisolada, nao WS/FastAPI legado.
  Instalacao isolada deploy/install-power.sh; nao executar instaladorgeral.
  Power component/service/bridge updates authorized; firmware/rede originais
  preservados. Padrao visual escuro preservado, nenhum tema vermelho novo.

## Desligamento real pela PWA - 10/12/2026
Autorizado pelo usuario: botao Desligar no dock esquerdo abre o painel de energia; exige digitar DESLIGAR e confirmar. Nesta instalacao mode=real, real_shutdown=true, board_enabled=false: encerra realmente o Linux pelo mesmo fluxo de bloqueio/preparacao/sync/systemd, sem acessar I2C ou autorizar rele. Ausencia de placa nao impede poweroff; bateria permanece desconhecida. Depois de encerrar o Linux, a fonte continua ligada: confirmar fisicamente antes de desconectar. Nao executar poweroff como teste nesta entrega. Defaults para novas instalacoes continuam simulacao/real_shutdownfalse. Config board_enabled booleana separa placa e desligamento Linux; hook final exige placa habilitada para qualquer corte. Testes com callbacks mock verificam fluxo real, inibicao, idempotencia, ausencia total de I2C/corte; UI verifica botao visivel e operacao sem placa. Backup Pi backups/pwa-real-poweroff-20261010-050202 (RTC antigo; sessao10/12).

10/12/2026 - Confirmacao simplificada autorizada: removido campo de digitacao DESLIGAR da interface. Botao Desligar sistema solicita apenas confirmacao em janela; cancelar nao envia requisicao. Confirmacao interna do protocolo/CSRF/idempotencia preservadas. Substitui a exigencia anterior de digitacao na UI. Nenhum poweroff executado no desenvolvimento.

10/12/2026 - Confirmacao visual de desligamento: dialog modal nativo da pagina, centralizado/top layer, fundo preto translucido, Cancelar e Desligar; sem confirm() do navegador e sem digitacao. Dock Desligar abre diretamente o modal; painel Energia mantem acesso. Consulta GET camera recente antes de habilitar confirmacao, avisa exposicaoBusy/sequenciaRunning/Paused/PausePending/Waiting/Suspended; falha de leitura explicitada sem afirmar ociosidade. Escape/Cancelar nao enviam POST; CSRF/protocolo/idempotencia preservados. Testes usam callbacks/HTTP mock, nunca poweroff real.

## Placa Power Control real conectada - 14/12/2026
Usuario autorizou integracao I2C real, testes apenas de indicadores (sem motores/GoTo/tracking reais), PPS conectado e shutdown automatico imediato se bateria atingir limite. Firmware local confirmado e copiado integralmente para firmware/power-control/src/main.cpp; projeto PlatformIO portavel e README no mesmo repositorio/branchdesenvolvimento. Fonte mantem timer30s/firmwareV0.4/protocolo; GPS_R D3/GPS_G D2 conforme correcao fisica confirmada, prevalece sobre tabela antiga do prompt. Sem upload/fuses/firmware/hardware modificado nesta etapa.
SSHdireto192.168.18.18 confirmado. I2C inicialmente desabilitado: dtparam i2c_arm=on e modulo i2c-dev aplicados, persistidos via /boot/firmware/config.txt e /etc/modules-load.d/astro-power-i2c.conf. Receita deploy/power-i2c.conf. Barramento1/0x08 respondeu5bytes estaveis [0,40,46,0,0],11816mV inicial. Daemon parado brevemente so para primeira leitura protegida pelo lock; depois unico proprietario. BackupPi verificado backups/power-live-20261214-041438 (RTC antigo semfixGPS; sessao14/12).
Configuracao instalada /etc/astro-power/config.json: mode real, real_shutdown true, board_enabled true, host_shutdown_mv9600. Protecao adicional do Pi inicia shutdown seguro na primeira leitura valida <=9600, sem esperar10s do MCU. Usa mesma inibicao/quiescencia/sync/poweroff e corte02 exclusivamente tardio. Protecao so emreal, campo opcional defaultnull; fixture testa fronteira9601/9600, inibicao, idempotencia e ausencia02precoce. MCU permanece com9600/10s como protecao independente. Sem daemon/Pi operacional, MCU apenas solicita e espera autorizacao conforme firmware existente.
Leitura1s e reconexao continua independentesPWA/SSH. Bateria real observada11.67-11.82V/carga estimada; nao multiplicar fator11 novamente, media calculada porcelula, nao autonomia. SerialI2C/clockhost monotonic protege temporizadores semGPS. CalibracaoADC fisica nao validada: comparar multimetro antesdeuso definitivo. Nenhum shutdown/corte real feito como teste; autorizacao atual permite executar se limiaratingido. Sem comandos01/02 para testar LEDs ou perdafisicainduzida.
DiagnosticoLED via IPC do daemon confirmou readback GPS0->0,2D->1,3D->2 e montagem0/1/2; somente bytes10/11/12/20/21/22 enviados. Override temporario e restauracao para dados reais; nao falsearGPS real naPWA. INDI informa TRACK_ON na controladora aposboot, sem afirmar movimento fisico; PWA/Ekos pode estar notready. NenhumcomandoINDIreal de movimento/tracking enviado. Origemautotracking preexistente continua pendente.
USB: modo restrito JAativo, DeviceTree usb_max_current_enable0/max_current3000, semoverrideboot/EEPROM. Limite compartilhado600mA preservado; nenhuma alteracaoUSB/rede/Caddy/servicosoriginais/reboot. PPS GPIO18 identificado agora como pps0/pps@12.-1; pps1 e PTP, naoGPS. GPIO18inputpulldown, contador0, ChronyGPS/PPSsemamostras. Helper jaidentifica dinamicamente; semfix/pulsos ainda nao afirmar PPSfisico/sincronismo. GPSprimario/NTPnoselect preservados.
Testes fixturesPower/API/readonlyAPI/assets/PPS passaram; firmware compila7176flash/467RAM. CLI/HTTP reais exibem telemetria semSIM, monitor ativo e threshold9600. Nao validar criteriohardwaretotal: LEDcoresvisuais/ADCcalibracao/rele/corte/rebootfisico/PPScomfix permanecem pendentes. Protecao automatica depende de leitura valida e servico vivo; falhaI2C da carga desconhecida, nao inventa zero.

14/12/2026 - GPS2D amarelo piscante/PWM solicitado: fonte Arduino no projeto VSCode e firmware/power-control/src/main.cpp atualizada, sem upload/fuses/hardware. Niveis calibraveis RED255/GREEN96, pisca500msaceso/500msapagado; D2 semPWMhardware exigeTimer2software32fases/~504Hz noscanaisD2/D3. ISRpreservaoutrosbitsPORTD/Timer0; stopGpsPwm no corte. Timer2reservado, nao combinar tone/analogWriteTimer2. Semfixvermelhopiscante/3Dverdefixo, protocoloV0.4 eenergia preservados. BackupPi gps2d-pwm-20261214-042821. Compilou7426flash/470RAM. Fixtureg++ tests/verify-power-firmware.py exercita fonteREAL comregistrosfalsos: duty32/12em32fases, 2Dblink, 3Dfixo, isolamentoPORTD, I2C5bytes, POWER/montagem, paradaPWM; Powerfixtures passaram. Cor/jitter/funcionamentofisicoPendente, MCU ainda firmwareanterior; naoafirmarPWMgravado. MonitorPi ativo, bateria11.674Vobservada; nenhum comando01/02/GoTo/tracking enviado nestaetapa. EncerrarPiantesdeupload/resetarcontrolador para preservaralimentacao.

## OnStepX Bluetooth, bancada e GPS PPS - 15/12/2026
Usuarioautorizou integracao RA/DEC ligadossomenteembancada, placaFYSETCE4/TMC2209 funciona foraPWA. NOVAREGRA: agente devepedir eaguardarconfirmacaoespecifica ANTESDECADA movimento (eixo/sentido/velocidade/duracao), avisarantes; naoagrupardiversosmovimentossobumconfirmacao. Paradascontinuamautomaticas. Naoafirmar100%operacional semrotacaofisica e montagemreal validadas.
Implementados botaoBluetooth/dock, BlueZClassicSPPscan/pair/conexao, backendrootbrokerrestritoUDSastro-mount-link.service; pontePWApermaneceNoNewPrivileges/naoroot. Reusarpareamentovalido/binding/driverOnStep e perfilEkosattachOnly. NaoalteradosCaddy/rede/servicosoriginais oufirmwareOnStep. PINtransitorio/nuncalogs/Git. Fonte/instaladorunidade versionados; semnovospacotes.
Bancada explicita RAM120s, pulsos0.4/1/2s de0.25xate48x, semHalfMax/Max; tracking10s/Parartudo. Guardasdeestado/driver/camera/gate/shutdown, paradaemprocessoseparado daPWA comreservaantesOn/ativacaocontagemdepoisaceiteINDI ecapabsoluto, STOPprioritario. Desconexao/estadodesconhecido desarma. SemGoTo/Park/Homeautomaticos, sembuscaHall. UI/codigo/rotas/testes documentados docs/MONTAGEM-BANCADA.md.
ConexaoBluetooth/driverreal eEkosattached2/2 confirmados. ErroBelowHorizon detectadoNCPcomsiteGPSsul; usuarioAUTORIZOU referenciavirtualbench: SET HOME uma vez, aposbackupprivadostate0600, resultadoSCP/rastreioOff/parado. NaovalidaHallnemposicaofisica. Pulsosanteriores eOnOff/tracking aceitos/stopconfirmado, masusuarioNAOpercebeurotacao; traceRA2s48xmostrou:Me# eQ/stopserial. TemporizacaodesdeaceiteINDI implementadadepois; novotesteunicoRAaguardaconfirmacaousuario. Nenhum movimento novo semeleconfirmar; preservarprotecoes. BackupPi backups/mount-bluetooth-20261215-042516.
GPSPWA fix3D7-8sat mostravawaitingGPS porqueTPVsemleapseconds. Agora3epocas3D+PPSUTCfresco/concordantedomesmoreceptor validaUTCsemNTP; fixturesrejeitamoutroreceiver/stale/divergencia/invalido. Realconfirmado timeSourcegpsd/timeValidationgpsd-pps-agreement eKStarssynchronized. PPSGPIO18contadorreal/Chrony#*PPS observado. RelogioGPSdiscretojuntoGPS/bateria, fusoIANAdefaultdocelular/ajustavel/persistente, seminferirfusoautomaticoporlocal. Overlayretratoanimacelularrotacionando+setas/reducedmotion; bloqueioinertpaisagempreservado.
FixturesMount/API/watchdogprocessoseparado/Power/assets/GPS/KStars/PPS eNodeGPSclock/landscape passaram. Edge900x410DPR2.75: DOM/CSS/moduloBluetooth comfixturesoffline/zeroescritasrede; GPSclockREAL+fuso eoverlayanimado/reducedmotion comtodosPOSTsbloqueados, zeroerrosJS. PareamentonovoPIN/perdareconexaofisica/motoresreais/precisaomontagem pendentes. Bateriadescarregou ePioffline duranteiteracoes, usuariotrocou(~11.9V), protecaohost9.6Vcontinuaativa; journalsnaopersistentes, naoprovarcausadoshutdownporlogs. Testeshutdown14/12corterealconfirmadoefetuado; so consolidacao agora, semnovoshutdowns.
