# Montagem via Bluetooth

Requisito informado pelo usuário em 23/11/2026: a montagem OnStepX se conecta
por Bluetooth. O usuário está longe dos equipamentos; pareamento e testes
presenciais ficam para uma etapa posterior.

## Estrutura prevista

O celular continua conectado à PWA pela rede STA/AP do Pi. A ligação com
a montagem será responsabilidade do **Pi e do driver INDI usado pelo Ekos**.
A PWA consulta/controla o Ekos por uma integração própria; não usa Bluetooth
do navegador nem abre outra ligação concorrente diretamente à montagem.

Antes de configurar, confirmar no equipamento se o transporte é Bluetooth
clássico serial ou BLE. Não inferir pelo nome OnStepX. Se houver serial
clássico compatível, verificar o endpoint serial e sua configuração no driver.
Se for BLE, confirmar serviços/protocolo e compatibilidade real antes de
escolher uma ponte. Não inventar MAC, canal, PIN, porta serial ou baud rate.
O rotador deve ser associado ao driver/dispositivo efetivamente disponível,
sem presumir que requer outra conexão Bluetooth.

## Implementado agora

Em **Ajustes → Equipamentos**, o perfil ganhou:

- Transporte da montagem: não definido, Bluetooth, USB/serial ou rede.
- Para Bluetooth: tipo a confirmar, clássico/serial ou BLE.

O perfil de exemplo novo registra Bluetooth com tipo a confirmar. Perfis
antigos sem esses campos continuam válidos e são apresentados como
transporte não definido, sem sobrescrever o armazenamento automaticamente.
O usuário pode selecionar Bluetooth e salvar o perfil existente. Os campos
são incluídos na exportação/importação JSON; editar não pareia nem conecta.

Nenhuma varredura, pareamento, mudança no adaptador, criação de rfcomm,
configuração do driver ou comando físico foi executado. Não armazenamos PIN
ou endereço de equipamento nesta primeira preparação. Os controles da PWA
continuam exclusivamente simulados.

## Validação futura presencial

Identificar o controlador e o modo Bluetooth; verificar o pareamento com o
Pi e a conexão única pelo driver; confirmar estados e comportamento após
perda/reconexão. Só então testar comandos físicos graduais com o usuário
presente, sem captura ou movimento automático ao reconectar.

Referência de implementação OnStepX, sujeita à configuração do controlador:
[plugins oficiais OnStepX](https://github.com/hjd1964/OnStepX-Plugins/blob/main/README.md).


## OnStep Bluetooth e perfil nativo - 27/11/2026
- Usuario autorizou conexao/testes da controladora sem motores e, separadamente, reiniciar somente kstars-ekos.service e criar perfil nativo. Sessao grafica reiniciada para recuperar autorizacao Xvfb desaparecida; servidor INDI PID1488 e driver OnStep PID1496 preservados. Nenhum GoTo, park/home/sync, foco ou rotador executado.
- ONSTEPX confirmado Classic SPP canal1 em /dev/rfcomm0. Pareamento antigo falhava PIN/Key Missing e Authentication Failed; copia privada verificada antes de refazer somente esse pareamento. Firmware real On-Step10.29f. Tracking ligou ao conectar e foi imediatamente desligado; verificacao final TRACK_ON Off e quatro direcoes Off.
- Perfil nativo PWA OnStep GPS criado pelo editor KStars, remoto localhost:7624, Auto Connect/Port Selector/Web Manager desligados. GPSD e LX200 OnStep declarados. Ekos exige driver CCD para iniciar: Canon DSLR incluido apenas como declaracao, camera fisica ausente/desconectada. Perfis antigos preservados, sem escrita SQL. Primary seleciona montagem real. Interface mostra foco/rotador --, mas banco ainda registra OnStep nesses campos: revisar persistencia antes de qualquer uso desses acessorios; nenhum comando enviado.
- GET publicado /pwa/bridge/mount confirmou ready=true, armed=false, idle, tracking=false, connectedCameras=0. Limites nativos ainda desabilitados, GoTo bloqueado. Isto valida transporte/telemetria, nao motores, apontamento, alinhamento ou precisao. Nao armar automaticamente. Iniciador PWA ainda restringe perfil remoto a camera-only: adaptar selecao/conexao individual de Mount/GPSD sem connectDevices global antes de prometer inicio completo pela PWA.
- GPS M8N confirmado pelo usuario nos pinos FISICOS14/15: ligacao incorreta para UART. Corrigir DESLIGADO conforme rotulos do modulo: TX GPS -> fisico10/GPIO15 RX; RX GPS -> fisico8/GPIO14 TX; GND -> GND (fisico14). Alimentacao conforme placa, logica UART3.3V. Aguardar confirmacao fisica. GPSd ativo /dev/ttyAMA0 -n, sem TPV/NMEA/fix; nenhum baud/config/servico GPS alterado. GPIO14/15 ja mapeados TXD0/RXD0; /dev/serial0 aponta outra UART no Pi5, nao substituir cegamente.
- Backup privado perfis/config/pareamento: backups/onstep-connection-20261127-032024. Contem chaves Bluetooth e banco/config privados: NUNCA exibir, versionar ou enviar ao GitHub. Backup de notas verificado backups/onstep-progress-20261127-034920. Nenhuma instalacao/pacote/Caddy/rede/firewall/install.sh/SW alterado. Status.sh legado consulta porta8765 parada, mas PWA real permanece no Caddy /pwa/ e ponte8767; WebManager ainda rotula perfil Simulators, sem ser prova de drivers simulados: device real confirmado pelo executavel/firmware.
- Proximo: corrigir fisicamente GPS e validar NMEA/fix; adaptar inicializacao individual do perfil na PWA; validar montagem/motores somente em nova etapa presencial. Camera nao conectada nesta etapa. Nao executar teste de captura automaticamente.


## Atualizacao09/12/2026
Transporte ClassicSPP ja conectado foi validado novamente, sem outro pareamento. PWA agora anexa perfil local OnStep/GPSD e sessao existente sem conectar dispositivos globalmente. Montagem real idle/desarmada/trackingoff. GPS3D sincronizou KStars com Ekos conectado. TrackingON observado antes da anexacao foi desligado e requer revisao antes de motores. HomingHall ainda sem busca habilitada: driver anunciaGo/Set, referencia desconhecida. Detalhes/testes/pendencias em [ETAPA2-ONSTEP-HALL.md](ETAPA2-ONSTEP-HALL.md).

## OnStepX Bluetooth, bancada e GPS PPS - 15/12/2026
Usuarioautorizou integracao RA/DEC ligadossomenteembancada, placaFYSETCE4/TMC2209 funciona foraPWA. NOVAREGRA: agente devepedir eaguardarconfirmacaoespecifica ANTESDECADA movimento (eixo/sentido/velocidade/duracao), avisarantes; naoagrupardiversosmovimentossobumconfirmacao. Paradascontinuamautomaticas. Naoafirmar100%operacional semrotacaofisica e montagemreal validadas.
Implementados botaoBluetooth/dock, BlueZClassicSPPscan/pair/conexao, backendrootbrokerrestritoUDSastro-mount-link.service; pontePWApermaneceNoNewPrivileges/naoroot. Reusarpareamentovalido/binding/driverOnStep e perfilEkosattachOnly. NaoalteradosCaddy/rede/servicosoriginais oufirmwareOnStep. PINtransitorio/nuncalogs/Git. Fonte/instaladorunidade versionados; semnovospacotes.
Bancada explicita RAM120s, pulsos0.4/1/2s de0.25xate48x, semHalfMax/Max; tracking10s/Parartudo. Guardasdeestado/driver/camera/gate/shutdown, paradaemprocessoseparado daPWA comreservaantesOn/ativacaocontagemdepoisaceiteINDI ecapabsoluto, STOPprioritario. Desconexao/estadodesconhecido desarma. SemGoTo/Park/Homeautomaticos, sembuscaHall. UI/codigo/rotas/testes documentados docs/MONTAGEM-BANCADA.md.
ConexaoBluetooth/driverreal eEkosattached2/2 confirmados. ErroBelowHorizon detectadoNCPcomsiteGPSsul; usuarioAUTORIZOU referenciavirtualbench: SET HOME uma vez, aposbackupprivadostate0600, resultadoSCP/rastreioOff/parado. NaovalidaHallnemposicaofisica. Pulsosanteriores eOnOff/tracking aceitos/stopconfirmado, masusuarioNAOpercebeurotacao; traceRA2s48xmostrou:Me# eQ/stopserial. TemporizacaodesdeaceiteINDI implementadadepois; novotesteunicoRAaguardaconfirmacaousuario. Nenhum movimento novo semeleconfirmar; preservarprotecoes. BackupPi backups/mount-bluetooth-20261215-042516.
GPSPWA fix3D7-8sat mostravawaitingGPS porqueTPVsemleapseconds. Agora3epocas3D+PPSUTCfresco/concordantedomesmoreceptor validaUTCsemNTP; fixturesrejeitamoutroreceiver/stale/divergencia/invalido. Realconfirmado timeSourcegpsd/timeValidationgpsd-pps-agreement eKStarssynchronized. PPSGPIO18contadorreal/Chrony#*PPS observado. RelogioGPSdiscretojuntoGPS/bateria, fusoIANAdefaultdocelular/ajustavel/persistente, seminferirfusoautomaticoporlocal. Overlayretratoanimacelularrotacionando+setas/reducedmotion; bloqueioinertpaisagempreservado.
FixturesMount/API/watchdogprocessoseparado/Power/assets/GPS/KStars/PPS eNodeGPSclock/landscape passaram. Edge900x410DPR2.75: DOM/CSS/moduloBluetooth comfixturesoffline/zeroescritasrede; GPSclockREAL+fuso eoverlayanimado/reducedmotion comtodosPOSTsbloqueados, zeroerrosJS. PareamentonovoPIN/perdareconexaofisica/motoresreais/precisaomontagem pendentes. Bateriadescarregou ePioffline duranteiteracoes, usuariotrocou(~11.9V), protecaohost9.6Vcontinuaativa; journalsnaopersistentes, naoprovarcausadoshutdownporlogs. Testeshutdown14/12corterealconfirmadoefetuado; so consolidacao agora, semnovoshutdowns.
