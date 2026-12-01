# Hora do sistema por GPS, sem dependencia de internet

Autorizado pelo usuario em 01/12/2026. O Chrony ja instalado passa a usar
exclusivamente o GPS como fonte selecionavel. Servidores NTP continuam sendo
consultados quando acessiveis, com `noselect`: somente comparacao, nunca ajuste.
Nao ha fontes dinamicas DHCP nem diretorios de fontes externas neste perfil.

## Caminho dos dados

M8N UART -> gpsd existente -> SHM unidade 0 -> Chrony -> relogio Linux/RTC.
PWA/Stellarium e KStars recebem tambem posicao e UTC do gpsd pelas guardas
existentes. Planejamento de data/hora do ceu continua exclusivamente visual.

Receita instalada: [chrony-gps.conf](../deploy/chrony-gps.conf), aplicada em
`/etc/chrony/chrony.conf`. Nao executa install.sh nem altera UART, rede ou gpsd.
Nao inicia outro daemon de hora. Chrony existente continua habilitado no boot.

O `offset 0.122592` e uma compensacao medida para ESTE conjunto M8N/UART/gpsd,
comparando suas amostras com o relogio inicialmente disciplinado por NTP.
Nao copiar essa calibracao cegamente para outro receptor/baud/protocolo.
Sem PPS fisico, e sincronizacao serial de precisao limitada; nao prometer
precisao de microssegundos. O `/dev/pps0` desta instalacao identifica `ptp0`,
nao o pulso do M8N, e nao foi usado.

## Falta de internet ou de GPS

- Internet indisponivel: SHM local continua alimentando o relogio.
- GPS sem hora valida: Chrony mantem o relogio por sua estimativa de deriva;
  nao troca para NTP nem inventa sincronismo com `local`. A precisao degrada
  durante a ausencia do sinal. Ao receber amostras validas, volta ao GPS.
- Boot: aguardar fix/hora GNSS. `makestep 1 3` permite corrigir diferencas grandes
  somente nas primeiras tres atualizacoes do Chrony; nao chamar makestep
  manualmente durante capturas. RTC e deriva ajudam no periodo inicial.
- NTP nao e consultado pelo navegador nem requerido para catalogos/operacao.

## Conferencia sem coordenadas

```sh
chronyc -n sources
chronyc tracking
sudo chronyc -n selectdata
timedatectl show -p NTPSynchronized
```

Esperado: `#* GPS` nas fontes e Reference ID `GPS` no tracking. Em selectdata,
fontes da internet tem opcao `N` (noselect). `NTPSynchronized=yes` e um estado
generico do kernel: pode indicar sincronismo GPS, apesar do nome NTP.

Teste de independencia sem derrubar SSH/Wi-Fi: `sudo chronyc offline` suspende
as consultas de rede, preservando a refclock local; conferir novas amostras GPS
e depois `sudo chronyc online` retoma apenas as comparacoes. Nao modificar
interfaces/rotas para esse teste. Nao desligar o receptor durante operacoes.

Backup original verificado em
`~/astro-pwa/backups/gps-system-clock-20261201-092653/chrony.conf.before`.
Rollback administrativo, somente ocioso: restaurar esse arquivo em
`/etc/chrony/chrony.conf` e reiniciar apenas `chrony.service`.

Referencias: [Chrony 4.6](https://chrony-project.org/doc/4.6/chrony.conf.html),
[gpsd Time Service HOWTO](https://gpsd.gitlab.io/gpsd/gpsd-time-service-howto.html).

## PPS opcional na GPIO18

Preparado em 01/12/2026 por autorizacao expressa, mesmo sem o fio conectado.
GPIO18 e o **pino fisico 12**. Conectar apenas um sinal PPS de 3,3 V, com GND
comum, preferencialmente com o conjunto desligado. Entrada configurada para
borda de subida e pull-down interno. Nao usar sinal de 5 V. Nenhum pulso de teste
foi gerado, e a saida echo permanece desativada.

- Overlay Pi5 `dtoverlay=pps-rp1,pin=18,pull-down=on` acrescentado em `[all]`
  no boot e aplicado tambem em runtime: entrada ja ativa, sem precisar reiniciar.
- Chrony recebe a fonte PPS com `lock GPS` e `prefer`. A UART continua fornecendo
  data/segundo; o PPS fornece a borda precisa. Sem GPS serial valido, pulsos
  isolados nao bastam para estabelecer a hora absoluta.
- Sem fio/pulsos, Chrony usa a fonte serial normalmente. Quando pulsos validos
  chegam, o Chrony passa a considera-los apos acumular/validar amostras. Se
  desaparecerem, a fonte serial continua disponivel. NTP segue `noselect`.
- Numeracao `/dev/ppsN` nao e fixa: o gerador confere o dispositivo platform
  `pps-gpio`, o GPIO18 no Device Tree e o nome correspondente da classe PPS.
  O PTP em `pps0` nunca e escolhido por suposicao de numero.
- Drop-in `chrony-pps.conf` instalado em
  `/etc/systemd/system/chrony.service.d/astroberry-pps.conf`; helper
  `gps-pps-config.py` em `/usr/local/lib/astroberry/`. Antes de cada inicio do
  Chrony, gera `/run/chrony/astroberry-pps/pps.conf`. Dispositivo ausente ou
  ambiguo gera arquivo sem refclock PPS, preservando o GPS serial. A espera
  pelo udev e limitada; PPS nao e dependencia obrigatoria do boot.

Fontes para reproduzir estao em `deploy/`: helper, drop-in, fragmento de boot e
config Chrony. Nenhuma alteracao em gpsd/UART/rede ou equipamentos. Backup
anterior: `backups/pps-gpio18-20261201-101006`.

Validacao real SEM fio: GPIO18 input/pull-down/low, dispositivo `pps1`
identificado como `pps@12.-1`, contador assert zero, Chrony ativo com `#* GPS`
e `#? PPS`. Isso valida a preparacao e o fallback, **nao a recepcao de um PPS
fisico nem sua precisao**. Fixtures verificaram ausencia, ambiguidade,
renumeracao e exclusao PTP. Recepcao, polaridade e precisao aguardam o fio
e um sinal eletricamente confirmado; nao simular sucesso com pulsos artificiais.


## Validacao de reinicializacao - 01/12/2026
Reboot solicitado pelo usuario, executado apos confirmar camera/montagem desarmadas e ausencia de captura, Live View, alinhamento, polar e sessao Ekos ativa. Identificador de boot mudou, comprovando reinicio real. SSH LAN e PWA HTTP200 retornaram; Chrony, gpsd, Caddy, KStars e ponte PWA iniciaram automaticamente, sem reinicio manual de unidades.
GPS inicialmente buscou sinal e o sistema corretamente aguardou GNSS, embora NTP estivesse acessivel. Em aproximadamente tres minutos de uptime, GPS voltou ao fix3D com4 satelites usados, UTCgpsd e KStars synchronized; Chrony mostrou #*GPS, ReferenceIDGPS, stratum1, LeapNormal e NTPSynchronizedyes. Localizacao do KStars conferiu com GPS; verificacao independente do horario astronomico por tempo sideral indicou diferenca equivalente0.43s. NTP permaneceu noselect e serviu apenas de comparacao (~49-66ms de diferenca nesta partida, compativel com limitacao serial semPPS; nao prometer estabilidade submilissegundo entre boots).
Backup dos documentos antes de registrar: backups/gps-reboot-validation-20261201-094805. Nenhum ajuste de codigo/configuracao foi necessario; sem comandos de captura/motores. Validacao fisica do caminho Ekos conectado e ocioso continua separada.
