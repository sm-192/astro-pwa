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
