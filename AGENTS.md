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
- Interface isolada em `/pwa/`, sem rotas globais `/api` ou `/ws`, recursos externos,
  registro automático de service worker ou acesso público automático.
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
