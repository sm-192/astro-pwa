# Astroberry Power Control V0.4

Integracao local implementada em 10/12/2026. A placa ainda nao esta conectada.
Instalacao atual: **simulation**, **real_shutdown=false**, sem acesso ao I2C,
sem alterar firmware, GPIO, rede, INDI, KStars ou configuracao do GPS.
Nao ocorreu nenhum desligamento, reboot ou corte real nesta entrega.

## Arquitetura e arquivos

O backend ativo e `integration/readonly_api.py`, servido em `/pwa/bridge/` pelo
Caddy existente. O FastAPI e WebSocket antigos sao um prototipo inativo.
Reutilizamos a ponte REST/polling, evitando iniciar outro backend ou WebSocket.
O tema escuro existente foi preservado; nao existia modo vermelho para preservar.

| Arquivos | Funcao |
|---|---|
| `integration/power/config.py` | Parametros centralizados, validacao e curva de bateria |
| `integration/power/protocol.py` | I2C bruto e simulador V0.4 |
| `integration/power/core.py` | Telemetria, recuperacao, indicadores e coordenacao |
| `integration/power/indi.py` | Leitura INDI e stops fixos exclusivos de shutdown |
| `integration/power/service.py` | Daemon independente, IPC Unix e eventos no journal |
| `integration/power/client.py` | Cliente IPC; nunca acessa I2C |
| `integration/power/late.py` | Autorizacao tardia, exclusiva do poweroff final |
| `integration/astro_power.py` | Entrada do servico e diagnostico por terminal |
| `integration/power_backend.py` | Adaptador PWA e preparacao das operacoes |
| `integration/operation_gate.py`, `readonly_api.py` | Bloqueio de novas operacoes, REST e CSRF |
| `frontend/battery-ui.js`, `index.html` | Bateria compacta existente, painel e confirmacao |
| `deploy/astro-power/*`, `deploy/install-power.sh` | Configuracao, units, polkit e hook |
| `install.sh`, `status.sh` | Instalacao isolada/idempotente e diagnostico |
| `tests/verify-power*.py`, `tests/verify-power-ui.cjs` | Testes sem placa/shutdown real |
| `tests/verify-assets.py` | Ordem de scripts e recursos locais |

`astro-power.service` roda como usuario dedicado `astro-power`, grupo
`astroberry`, acesso suplementar I2C, sem capacidades e sem backend root.
Somente esse daemon usa o I2C durante funcionamento normal, protegido por lock.
O hook tardio toma o mesmo lock apenas DEPOIS de o daemon terminar.

O socket `/run/astro-power/control.sock` aceita o usuario do aplicativo, root
e o proprio daemon; nao abre porta TCP. Configuracao root em
`/etc/astro-power/config.json`. Polkit autoriza apenas o usuario dedicado a
solicitar poweroff; nao concede gerenciamento arbitrario de units ou reboot.
O `smbus2` ja estava instalado; nenhum pacote novo foi necessario.

## Protocolo e estados reais

- Barramento configuravel, inicialmente 1, endereco 7-bit 0x08.
- Leitura: exatamente cinco bytes, sem escrita de registrador/prefixo.
- Escrita: exatamente um byte com `i2c_msg.write` / `i2c_rdwr`.
- Tensao mV = byte1 | byte2<<8, sem reaplicar o divisor resistivo.
- Alimentacao 0/1/2, GPS 0/1/2, montagem 0/1/2 conforme V0.4.
- GPS sem fix/2D/3D envia respectivamente 0x10/0x11/0x12.
- Montagem parada/tracking/GoTo envia 0x20/0x21/0x22; deslocamento tem prioridade.

No modo real, o daemon reutiliza `GPSMonitor` de `integration/gps_status.py`,
conectando-se somente ao gpsd existente, nunca a UART. Regras de dados vencidos
e validade de fix continuam as do monitor. Para a montagem, le as propriedades
do servidor INDI local diretamente, sem exigir KStars ou PWA ativos.
Nao confunde conexao com tracking. Indisponibilidade vira estado sem fix/parada.
Envia LEDs somente ao mudar estado, e reenvia apos reconectar.
O MCU controla as piscadas; o Pi nao fica alternando LEDs por software.

Leituras invalidas, NACK/ausencia, bus ausente e falhas temporarias sao isoladas
do backend. Tensao/carga deixam de ser atuais quando a comunicacao expira;
`lastValidAt` permanece como historico, nunca como leitura viva. Falhas de I2C
podem deixar os LEDs fisicos no ultimo estado ate a comunicacao voltar.

O percentual e interpolado por curva nao linear configuravel, estimado pela
tensao sob carga. Media por celula e total/3, nao tres medicoes individuais.
Nao ha medicao de corrente, carga em coulombs, carregamento ou autonomia.
A curva e uma referencia inicial, nao calibracao universal da bateria.

## Fluxo de desligamento

1. MCU estado1 (botao longo ou abaixo9.6V por10s no firmware), PWA com confirmacao,
   ou shutdown do Linux entra no mesmo mecanismo de preparacao.
2. Em real habilitado, cria imediatamente um marcador que bloqueia novas
   capturas/operacoes no backend e OperationGate. Coordenacao e idempotente.
3. Solicita a ponte local que cancele fluxos, pare Live View/captura propria e
   preserve o estado da sessao. Token privado + marcador protegem esse endpoint.
4. Mesmo com a ponte/KStars fechados, tenta parar exposicoes, streaming,
   montagem/tracking e acessorios pelos comandos INDI fixos disponiveis.
   Confere estados de parada com timeout; falhas sao registradas sem inventar sucesso.
5. Executa sync e solicita poweroff ao Linux. Systemd encerra os servicos.
6. `astro-power-shutdown.service` usa ExecStop ANTES de `astro-power.service`
   e `user@UID.service` (ordem inversa de After), preservando a janela de preparacao.
   Esse caminho tambem prepara reboot, SEM notificar01 e SEM autorizar02.
7. `/usr/lib/systemd/system-shutdown/astro-power-cut` executa no estagio final,
   apos servicos e desmontagem/remount RO. Aceita somente argumento poweroff.
   Requer modo real, habilitacao, root, confirmacao interna e PID1 ja executando
   systemd-shutdown. Uma chamada manual anterior a esse estagio nao envia02.
   Em poweroff iniciado pelo Linux, envia01 se necessario, e so entao02.

**Nunca enviamos02 ao receber a solicitacao inicial.** O hook tem timeout5s,
nao depende de PWA, rede ou journald e grava somente em `/run` nesse estagio.
Seu resultado tardio vai para console; o journal ja pode estar encerrado.
Nao existe endpoint HTTP/IPC de corte arbitrario. CLI de shutdown exige
`--confirm DESLIGAR`; testes reais de LED exigem `--confirm 'TESTAR LEDS'`.
`system-prepare` e interno/root; late-cut tambem requer estagio real final.

Reboot/halt/kexec nao enviam02. Reboot tambem nao envia01, evitando que o MCU
mantenha um pedido pendente e desligue o Pi logo apos voltar. Isso nao cancela
um timer que ja tivesse sido armado anteriormente: V0.4 nao fornece cancelamento.

### Limites reais da seguranca de corte

30 segundos fixos **nao provam** que o hardware/OS terminaram. Hooks finais rodam
em paralelo; outro hook pode levar mais30s, e I2C/armazenamento podem falhar.
O hook usa Python e smbus2 presentes no filesystem raiz deste Pi (`/usr` nao
e particao separada); em outro layout a disponibilidade tardia precisa ser validada.
Se nao conseguir confirmar o estagio/acessar I2C, nao envia corte antecipado;
o Linux pode ficar desligado com o rele ainda alimentado.

A alternativa robusta e handshake por GPIO no poweroff final do kernel, recebido
pelo ATmega, com politica de timeout de emergencia no firmware. Exige definir
GPIO livre, circuito/estado ativo e firmware. **Nao foi implementada nem alterada
a placa/firmware**, pois necessita autorizacao propria. GPIO18 ja e reservado PPS.

Falha num shutdown real deixa o marcador de inibicao, inclusive se o daemon
reiniciar. Nao reabilita capturas nem repete poweroff automaticamente. Recuperacao
administrativa exige inspecao; reboot real limpa `/run`. Nunca remover marcador
durante um desligamento em curso.

## Instalacao e operacao

Instalacao recomendada, exclusiva do componente:

```sh
bash deploy/install-power.sh
# Equivalente: bash install.sh --power-only
systemctl status astro-power.service astro-power-shutdown.service
journalctl -u astro-power.service --no-pager
python3 integration/astro_power.py status
python3 integration/astro_power.py battery
```

O instalador preserva config existente, nao reinicia servico ja ativo e nao
habilita GPIO/I2C. Reinstalacao foi testada preservando config e PID.
`install.sh --with-power-control` inclui o componente no instalador completo
LEGADO; esse instalador completo nao foi executado e nao deve ser usado como
atalho para atualizar a instalacao atual. Fonte instalada em
`/usr/local/lib/astroberry-power`; units/politica/hook em seus diretorios systemd/polkit.
Caso mude o bus no JSON, reinstale o componente para ajustar DeviceAllow;
reinicio do daemon depois de qualquer mudanca exige estado ocioso e aviso.

API atual, mesma origem/CSRF do projeto:

```text
GET  /pwa/bridge/power/status
GET  /pwa/bridge/power/battery
POST /pwa/bridge/power/shutdown  {requestId, confirm:"DESLIGAR"}
```

Nao ha `/api` global, CDN, WS adicional ou dependencia da internet. O endpoint
privado `/power/prepare` exige token que nao e entregue ao navegador.
CSRF protege origem, nao substitui autenticacao de usuarios: assim como os demais
controles reais, a PWA deve permanecer na rede privada confiavel STA/AP/Tailscale,
nunca publicada abertamente. Habilitar shutdown real exige acesso administrativo.

## Simulacao segura

```sh
python3 integration/astro_power.py simulate --connected yes --millivolts 11700 --gps-fix 3 --mount 0 --reset
python3 integration/astro_power.py simulate --gps-fix 2 --mount 1
python3 integration/astro_power.py simulate --gps-fix 3 --mount 2
python3 integration/astro_power.py simulate --failures 2
python3 integration/astro_power.py simulate --connected no
python3 integration/astro_power.py simulate --connected yes --millivolts 9500 --reset
# Apos10s, o firmware simulado solicita shutdown; Linux permanece ligado.
python3 integration/astro_power.py simulate --connected yes --power 1 --reset
# Para simular botao fisico, executar depois sem --reset:
python3 integration/astro_power.py simulate --power 1
python3 integration/astro_power.py shutdown --confirm DESLIGAR
python3 integration/astro_power.py simulate --connected no --millivolts 11700 --gps-fix 0 --mount 0 --reset
```

No modo simulado nao abre gpsd/INDI/I2C, nao cria marcador de inibicao real nem
executa sync/stops/systemctl poweroff. RawBus rejeita modo simulation e rejeita
01/02 sem real_shutdown. Trace mostra as etapas ficticias; cut simulado usa
MockBus somente. A PWA exibe SIM no indicador e SIMULACAO no painel.

## Validacao fisica pendente (placa ainda ausente)

1. Conferir firmware V0.4, tensoes3.3V, GND comum, SDA GPIO2/fisico3 e SCL
   GPIO3/fisico5. Preparar carga de teste segura para o rele.
2. Com autorizacao para alterar boot/reiniciar, habilitar `dtparam=i2c_arm=on`
   e confirmar `/dev/i2c-1`. Nada disso foi alterado agora.
3. Em manutencao ociosa, configurar `mode=real`, mantendo `real_shutdown=false`.
   Reiniciar SOMENTE astro-power apos aviso. Nao usar i2cdetect/outro processo
   concorrente; status do daemon usa exatamente o protocolo previsto.
4. Conferir tensao por multimetro e cinco bytes/status. Ajustar calibracao no
   MCU se necessario (fora desta implementacao), e curva no JSON para a bateria.
5. Confirmar LEDs: 0/2/3 nos testes a seguir mapeiam10/11/12. Montagem0/1/2
   mapeia20/21/22. Exemplo, LED2D/tracking por10s, sem mover equipamento:

   `python3 integration/astro_power.py indicators --gps-fix 2 --mount 1 --confirm 'TESTAR LEDS'`

   Depois conferir3D/GoTo e retorno aos estados reais apos10s/reconexao.
6. So com autorizacao expressa para desligamentos reais e carga de teste,
   habilitar `real_shutdown=true` e validar PWA, botao longo, bateria baixa,
   flush de arquivos, aborts/parada, hook tardio e timer30s.
7. Validar reboot separadamente: alimentacao deve permanecer e nao emitir01/02.
   Medir o instante do comando02/corte com observacao fisica ou instrumentacao;
   perda da pagina Wi-Fi nao e prova de corte nem de shutdown concluido.

## Resultados desta entrega

- Fixtures Windows/Pi: protocolo bruto exato, mapasV0.4, curva, dados vencidos,
  ausencia/falha/recuperacao, bateria baixa10s, idempotencia, confirmacoes,
  isolamento simulado, ausencia de02 cedo e reboot protegido.
- HTTP fixture: rotas isoladas, CSRF/origem, sem endpointcut, preparacao privada
  negada e bloqueio de novas operacoes durante shutdown.
- Daemon/IPC real EM SIMULACAO: estadosGPS0/2/3 e montagem0/1/2, desconexao,
  falha, recuperacao e shutdown PWA repetido sem desligar Linux.
- Ponte PWA parada por alguns segundos: daemon continuou e detectou bateria
  baixa simulada sozinho. Ponte restaurada; nenhum shutdown real ocorreu.
- Edge/CDP900x410DPR2.75: indicador compacto SIM/tensao/percentual, media e aviso
  de estimativa, confirmacao e shutdown simulado pelo backend real, sem errosJS
  nem POSTs de equipamentos. Nao substitui teste fisico no Redmi.
- Units/ordem shell/python/API/assets verificados; CanPowerOff consultado sem
  executar poweroff. Config/PID preservados em reinstalacao idempotente.
- Estado final: servico em simulacao, placa simulada desconectada, carga
  desconhecida e real_shutdown=false. I2C nao habilitado e nenhum pacote novo.

Backup verificado no Pi: `backups/power-control-20261010-042300`.
O nome usa o RTC antigo porque o Pi ainda aguardava GPS; a sessao e de10/12/2026.

Referencias: [systemd-shutdown](https://www.freedesktop.org/software/systemd/man/latest/systemd-shutdown.html),
[smbus2](https://smbus2.readthedocs.io/en/latest/).

## Desligamento real pela PWA - 10/12/2026
Autorizado pelo usuario: botao Desligar no dock esquerdo abre o painel de energia; exige digitar DESLIGAR e confirmar. Nesta instalacao mode=real, real_shutdown=true, board_enabled=false: encerra realmente o Linux pelo mesmo fluxo de bloqueio/preparacao/sync/systemd, sem acessar I2C ou autorizar rele. Ausencia de placa nao impede poweroff; bateria permanece desconhecida. Depois de encerrar o Linux, a fonte continua ligada: confirmar fisicamente antes de desconectar. Nao executar poweroff como teste nesta entrega. Defaults para novas instalacoes continuam simulacao/real_shutdownfalse. Config board_enabled booleana separa placa e desligamento Linux; hook final exige placa habilitada para qualquer corte. Testes com callbacks mock verificam fluxo real, inibicao, idempotencia, ausencia total de I2C/corte; UI verifica botao visivel e operacao sem placa. Backup Pi backups/pwa-real-poweroff-20261010-050202 (RTC antigo; sessao10/12).

10/12/2026 - Confirmacao simplificada autorizada: removido campo de digitacao DESLIGAR da interface. Botao Desligar sistema solicita apenas confirmacao em janela; cancelar nao envia requisicao. Confirmacao interna do protocolo/CSRF/idempotencia preservadas. Substitui a exigencia anterior de digitacao na UI. Nenhum poweroff executado no desenvolvimento.

10/12/2026 - Confirmacao visual de desligamento: dialog modal nativo da pagina, centralizado/top layer, fundo preto translucido, Cancelar e Desligar; sem confirm() do navegador e sem digitacao. Dock Desligar abre diretamente o modal; painel Energia mantem acesso. Consulta GET camera recente antes de habilitar confirmacao, avisa exposicaoBusy/sequenciaRunning/Paused/PausePending/Waiting/Suspended; falha de leitura explicitada sem afirmar ociosidade. Escape/Cancelar nao enviam POST; CSRF/protocolo/idempotencia preservados. Testes usam callbacks/HTTP mock, nunca poweroff real.
