# Home Stellarium, Live View e arquivos - 24/11/2026

- Usuario pediu concluir esta mesma etapa. Home passou a ser Stellarium nativo, em viewport completo, com controles superiores translucidos sobrepostos. JPG fica apenas como Demo local explicita; iniciar captura nao troca mais o ceu pelo JPG.
- Corrigida camada de eventos do rotador: abrir painel preserva pan/pinca do ceu. Girar campo ativa somente o retangulo, tambem por toque na borda; fora dele ceu navegavel. Foco/camera/arquivos sao paineis flutuantes sem bloquear area externa. Rotacao desejada -90..+90 e planejamento/mosaico preservados. Novo home-ui.js e CSS de sobreposicao, sem alterar motor Stellarium/catalogos.
- Live View implementado sob camera-only: capacidade CCD_VIDEO_STREAM gravavel e assinatura toggleVideo verificadas, receptor CCD1 de INDI local7624, JPEG/RAW8 cinza-RGB/zlib para JPEG limitado1600x1200/~5fps, sem gravar video. Sem imagem confirmada mostra aguardando/erro, nunca JPG demo/FITS de exposicao como falso video. RAW16/demosaico nao implementados; depender do suporte real do driver. Pillow ja instalado, nada instalado.
- Streaming/exposicao mutuamente exclusivos; parar/voltar ao planetario/ocultar pagina interrompe stream de propriedade da PWA. Watchdog15s sem consultas de frame. Nao parar camera diferente se proprietario/camera mudar; conferir pelo Ekos. Nao reiniciar ponte em captura ou streaming. Perfis/drivers ainda precisam estar conectados no Ekos; montagem/foco/rotador seguem MockBridge.
- Novas pastas alvo_ddmmaaaa na raiz ~/Astroberry-Capturas, tipos e lotes exclusivos dentro. Exemplo m42_24112026/light/<lote>/light-m42-24112026-0001.fits. Data/fuso do Pi no inicio do lote, sem mover ou apagar organizacao anterior.
- Botao Arquivos na barra superior usa simbolo i-ftp do documento do usuario. Navegacao readonly e download individual/Range ou ZIP de pasta/selecionados por HTTP na ponte existente, sem daemon FTP/porta/firewall novos. ZIP64 streaming sem copia temporaria/recompressao; slots separados de comandos, limite20mil entradas. Somente raiz capturas; descritores O_NOFOLLOW bloqueiam symlinks/travessia/arquivos especiais. Lote ativo da PWA excluido do download. Sem upload/exclusao/acesso geral ao SO.
- Obturador anterior restaurado (viewBox60 aro27, miolo CSS), com progresso/play/pausa preservados. Documento local Icones Astroberry.md atualizado somente no obturador/espacos vazios, copia Git docs/ICONES-REFERENCIA.md inclui FTP e obturador antigo. Demais icones fornecidos preservados.
- Backup datado/verificado Pi: backups/home-live-files-20261124-041154, incluindo documentos/estado/icone local antes de alterar. Sem novos backups Windows, Caddy, servicos originais, rede, pareamento Bluetooth, novos pacotes ou install.sh. Somente ponte do proprio projeto recarregada com Ekos inativo e nenhuma camera armada; SW nao registrado e APIs fora de sua allowlist.
- Testes passaram: sintaxe JS/Python; geometria/gestos, sequencia/anel, mosaico, ekos-ui; fixtures camera-control, live-and-files (socket falso, codecs, exclusao mutua, arquivos, ZIP/Range/symlinks); HTTP bridge, telemetria e catalogo. Assets/publicacao36assets passaram. Browser900x410 DPR2.75: home nativa, touch pan/pinca com rotador/foco abertos, escala da pagina1 e angulo preservado; obturador antigo e pasta acessivel. Fixture camera/live no browser interceptou TODOS comandos, exibiu JPEG48x32 de teste, impediu disparo durante video e voltou ao ceu. Nenhuma captura ou stream fisicos executados. Teste Redmi/camera presentes ainda pendente.
- Docs: PLANETARIO-LIVE-ARQUIVOS.md e CAMERA-EKOS.md atualizados. Link http://192.168.18.18/pwa/?v=home-live-files . Proximo: teste presencial da camera (conexao no Ekos, exposicao curta e nome/pasta, stream nativo), validar Redmi; preview FITS/RAW real e criacao de perfis na PWA continuam etapas futuras.

---

# Camera real: primeira integracao - 24/11/2026

- Usuario autorizou iniciar controle real pela CAMERA, montagem fica para depois. Esta entrega substitui a restricao historica exclusivamente MockBridge somente no modo Camera Ekos escolhido explicitamente; GoTo/montagem/foco/rotador permanecem simulados.
- Nova camera_control.py e camera-ui.js, com rotas fixas /pwa/bridge/camera na ponte existente. Mesmo loopback8767/Caddy inalterado. Unidade historica astro-pwa-readonly-api.service agora tem comandos de camera; health declara ['camera']. Coletor de telemetria permanece readonly.
- Usa camera principal ja conectada no Capture/Ekos e INDI local7624; API nativa e capacidades do driver, sem codigo especifico Canon. ISO ausente fica oculto em cameras dedicadas; formatos somente informados pelo driver. Ainda nao cria/inicia perfis/drivers do Ekos, nao conecta automaticamente hardware e nao promete todos os controles/todas as cameras validados.
- Habilitar camera nao captura. Disparador inicia fila ESQ nativa, pausa apos frame, retoma continuacao nativa somente quando Paused e aborta somente o trem optico retornado por start (nunca abort vazio, que afetaria todas as cameras). Anel/contador usam progresso informado, sem timer ficticio. Toggle Light/Dark/Flat/Bias na lateral e no painel somente configura tipo, sem servo/tampas/iluminacao.
- Requer perfil somente camera, outros dispositivos desconectados e scheduler ocioso nesta etapa. Recusa fila externa existente e verifica propriedade/camera/parametros antes de continuar. ESQ sem scripts, filtros, rotacao, temperatura ou acoes automaticas de calibracao; refoco/guiagem/dithering desabilitados. Nao editar a fila simultaneamente pelo Ekos.
- Salvamento privado pelo Ekos em ~/Astroberry-Capturas/data/alvo/[tipo]/lote-exclusivo/. Nome tipo-alvo-ddmmaaaa-0001.extensao real; exemplo light-m42-24112026-0001.fits. Pastas por tipo opcionais, alvo editavel preenchido pela sessao, nomes normalizados e sem sobreposicao de arquivos anteriores. Data/fuso do Pi no INICIO DO LOTE, fixa ao atravessar meia-noite; data individual por frame ainda e refinamento futuro. ESQ/session.json so criados em inicio real.
- Modo real nao persistido no navegador. Ponte guarda fila/propriedade em memoria e nao deve ser reiniciada durante captura fisica; apos reinicio, conferir fila pelo Ekos. Requisicoes com mesma origem, CSRF, JSON limitado, allowlist, trava serial, IDs recentes idempotentes e resposta incerta sem repeticao automatica. Controle continua confiando na rede local/AP; nao ha nova autenticacao.
- Foto ao fundo segue DEMONSTRACAO. Preview de arquivos, download e Live View reais nao implementados nesta etapa. Modo Camera Ekos/Outros SIM explicito. Simulacao anterior preservada como alternativa.
- Backup Pi datado/verificado: backups/camera-real-20261124-034021, incluindo fontes afetadas e registros Windows. Nenhum backup novo Windows. Caddy, servicos originais, rede, Bluetooth, INDI e equipamentos nao alterados/iniciados; somente ponte do proprio projeto recarregada com Ekos inativo e nenhuma camera armada. Sem install.sh ou SW.
- Testes: verify-camera-control.py (somente bus/definicoes falsos), verify-readonly-api.py (HTTP loopback com comando mockado), verify-ekos-readonly, verify-kstars-catalog, assets/publicacao33assets, JS syntax, geometria/gestos/MockCapture/mosaico/ekos-ui passaram. Navegador CDP900x410DPR2.75: estado REAL Ekos inativo bloqueou disparador sem POST; suite verify-real-camera-browser.cjs intercepta TODOS comandos e validou arm/start/pause/resume/abort, camera dedicada sem ISO, configuracao sem disparo, anel50porcento/contador1de3 e retorno a simulacao. Nao confundir fixtures com teste fisico.
- Proximo passo: com camera presente e perfil somente camera conectado no Ekos, validar primeira exposicao curta por acao explicita do usuario e conferir arquivo, nome/extensao, pausa e interrupcao no Pi/Redmi. Camera fisica NAO testada; nao executamos capturas para validar esta entrega. Depois, preview/Live View e configuracao de perfis na PWA; montagem fica para etapa futura.
- Ler docs/CAMERA-EKOS.md. Link: http://192.168.18.18/pwa/?v=camera-real .

---

# Icones fornecidos pelo usuario aplicados - 24/11/2026

- Usuario forneceu arquivo local Icones Astroberry.md e escolheu explicitamente histograma de LINHAS, nao barras. Fonte preservada em docs/ICONES-REFERENCIA.md, com os22 simbolos SVG originais; arquivo local do usuario intacto.
- Sprite inline atualizado e referencias associadas aos botoes: Wi-Fi, camera, OnStepX, foco, rotador, planetario, opcoes, histograma, Plate Solve, reticulo, coordenadas, enquadramento, mosaico, desktop, ajustes, tela cheia, recolher, parametros, exposicao e download. Reticulo/foco agora usam simbolos distintos; configuracao da camera usa parametros. Busca, marca Astroberry, bateria e aviso de orientacao preservados por nao terem substitutos no conjunto.
- Traco1.75 e currentColor, com tamanhos responsivos existentes e rotulos acessiveis preservados. Histograma-barras fica somente como alternativa no sprite e nao e usado na interface.
- Obturador usa geometria inline do arquivo (viewBox24, anel9 e miolo5.5), preservando classes/variavel --exposure-percent da sequencia simulada. Sem animacao CSS independente: pausa/retomada continuam respeitando o modelo. Estado inicial sem ponto verde; botoes de pausa/retomada preservados.
- Backup datado/verificado somente no Pi: backups/icons-20261124-032005. Alterados somente frontend/index.html/style.css, fonte de referencia e registros. Nenhum backend, servico, rede, driver, hardware, captura real ou SW alterado.
- verify-assets e verify-published-static passaram (32 assets). Inspecao Edge/CDP em900x410 eDPR2.75 validou geometria de19 icones visiveis, histogramalinha/reticulo/parametros, progresso/pausa/retomada MockBridge, ausencia de assets externos e errosJS. Ajuste final confirmou anel invisivel em0 e visivel com progresso. Screenshot E:/Astroberry-QA/icons-20261124.png; teste fisico no Redmi ainda pendente.
- Link para revisar: http://192.168.18.18/pwa/?v=icons . Implementacoes Ekos/KStars e restricoes fisicas anteriores permanecem vigentes.

---

# Leitura da fila Capture preparada - 23/11/2026

- Continuidade autorizada pelo usuario apos marco ea2d648 de telemetria ampliada e catalogo offline. Agora ha leitura condicionada da fila Capture: somente Ekos/INDI em Success, modulo Capture disponivel e camera conectada On. Nenhum start/pause/abort, carregamento de fila ou captura executado.
- Snapshot capture separado dos controles ficticios: estado/quantidade de trabalhos, ID ativo e total/concluido, duracao/restante da exposicao e percentual calculado apenas de dados validos. IDs fora de faixa nunca consultados; mudanca de ID/quantidade durante leitura invalida o resumo. Dados ausentes/inconsistentes nao sao convertidos em zeros ou progresso inventado.
- Painel Conexao ganhou grupo Fila no Ekos - somente leitura. Sem camera mostra aguardando. Nao altera anel de captura, contador da imagem, exposicao, perfil ou estado de GoTo da simulacao. Mensagem do perfil passou a dizer explicitamente que e simulado e nao enviou comandos, sem afirmar que equipamentos reais globais estao desconectados.
- Testes puros de getters/validacao/captura e fixtures no navegador passaram: 3/10 e60porcento, ausencia de camera, fila alterada, IDs invalidos, percentuais/tempos impossiveis rejeitados, simulacao preservada. Regressao do painel real confirmou estado inativo/aguardando nesta instalacao. Equipamentos fisicos nao presentes; getters indexados reais ainda exigem verificacao presencial.
- Backup somente no Pi: backups/ekos-capture-readonly-20261124-024859 (UTC), incluindo estado/instrucoes Windows antes deste registro. Servicos do proprio projeto reiniciados para carregar codigo; Caddy/servicos originais, rede, Bluetooth e equipamentos nao alterados neste segundo marco. Dois servicos readonly enabled/active.
- Acesso /pwa/?v=ekos-capture . Proxima sessao: observer GPSd com fix/tempo validos e privacidade, associacao explicita de dispositivos reais aos perfis e revisao do protocolo de comandos. Bluetooth ainda tipo a confirmar, sem pareamento. Captura/LiveView/foco/rotador/GoTo fisicos somente com usuario presente e etapa especifica; controles atuais continuamMockBridge. Nao executar install.sh, iniciar drivers automaticamente nem registrar SW.

---

# Integracao ampliada Ekos/KStars e catalogo offline - 23/11/2026

- Usuario autorizou prosseguir com todas as ligacoes necessarias e pediu salvar o trabalho proximo ao limite da sessao. Equipamentos nao presentes: continuamos sem conectar drivers, iniciar Ekos/INDI, parear Bluetooth, capturar ou mover qualquer motor.
- Coletor agora consulta versao KStars, nomes de perfis Ekos, estado/perfil do agendador e ate8 dispositivos com propriedades padronizadas permitidas: conexao, RA/DEC EOD, tracking/park, sensor/pixels/bits, exposicao informada, foco absoluto e angulo do rotador. Nao confundir perfil do agendador com perfil ativo do Ekos. Sem propriedades arbitrarias, logs, credenciais, seriais, portas ou BLOBs no snapshot.
- Consultas respeitam orcamento total8s e sinalizam parcial. Posicoes/exposicao somente com CONNECTION.CONNECT On; driver desconectado/estado desconhecido nao fornece posicao como atual. Valores nao finitos ou fora de faixa ficam indisponiveis. Detalhes recolhiveis preservam abertura entre polls; nenhum estado observado sobrescreve os controles simulados.
- Quando dimensoes completas do sensor forem informadas, o usuario pode abrir rascunho local de novo perfil. Conversao px*um/1000 para mm, com validacao; tipo de camera, focal e equipamentos exigem revisao. Nada e salvo, ativado ou escrito no Ekos automaticamente. Fixtures no navegador provaram preservacao do perfil original e nomes tratados como texto, sem hardware.
- Nova ponte readonly_api.py/kstars_catalog.py, servico de USUARIO astro-pwa-readonly-api.service enabled/active, bind somente127.0.0.1:8767. Caddy encaminha exclusivamente /pwa/bridge/*; GET health e catalog?q=...; metodos de escrita405 e rotas desconhecidas404. Sem RPC generico, shell ou parametros de metodo D-Bus. Limites de query/concorrencia/origem; erros sanitizados. Coletor de telemetria continua em sua propria unidade enabled/active.
- Catalogo usa getObjectDataXML(nome,false,false): sem internet/resolucao online e sem gravar objetos resolvidos. Normaliza M42->M 42 e NGC/IC; lookup exato, sugestoes parciais continuam locais/Stellarium. ParsingXML limitado, sem DTD/entidades, coordenadas J2000 explicitas (AR graus->horas), source/frame preservados no alvo e exibidos. Campo EOD nao substitui J2000.
- Busca do planetario consulta KStars com debounce/cancelamento e marca resultados. Fallback local preservado se ponte/KStars indisponivel. Selecionar/inspecionar nao executa GoTo; toda captura/GoTo/rotacao continua MockBridge. Renderizacao Stellarium mantida.
- Publicacao Caddy: candidato completo e config real validados antes da recarga graciosa; PID preservado, Caddyfile principal byte a byte intacto. /, /api/server/status e /pwa/200. Sem alterar rede, firewall, hotspot, instalacao PWA ou SW; install.sh nao executado. Fragmento fonte em deploy/caddy-pwa.conf. Nenhuma porta nova aberta na LAN.
- Backups somente no Pi: backups/ekos-expanded-20261124-021839 e backups/kstars-catalog-20261124-023025 (UTC). Incluem fontes anteriores, configs Caddy e modelo de alvo antes de preservar epoca; instrucoes/estado Windows atuais copiados ao primeiro antes deste registro. Sem backups novos Windows, catalogos volumosos continuam no Pi.
- Testes puros passaram: getters/owner unico, ausencia/desconexao/timeout, campos sensiveis excluidos, dados finitos, J2000/EOD e flags offline, queries/XML invalidos, schema, rascunhos sem efeitos. HTTP fixture somente no Pi confirmou405/404/400/403/429/503 sanitizado. Edge/CDP confirmou painel real, M42/Sirius no catalogo KStars real, origem/epoca na selecao, fallback local503, rascunho de camera com fixture isolada e ausencia de GoTo/recursos externos. Assets/publicacao passaram (32 assets). Teste fisico no Redmi e equipamentos ainda pendente.
- Documentos: docs/EKOS-SOMENTE-LEITURA.md e docs/KSTARS-CATALOGO-OFFLINE.md. Acesso /pwa/?v=kstars-catalog . Proximas etapas: observador GPSd com validacao de fix/tempo, associacao explicita de dispositivos/perfis reais, e somente presencialmente habilitar/testar comandos reais graduais (Bluetooth, captura, LiveView, foco/rotador/GoTo). Nao interpretar esta entrega como comandos fisicos implementados.

---

# Coletor automatico e montagem Bluetooth - 23/11/2026

- Usuario autorizou seguir com inicializacao automatica e informou que a montagem conecta por Bluetooth. Nao esta perto dos equipamentos; nao fazer varredura, pareamento, conexao do driver, movimento ou captura para esta etapa.
- Coletor migrado do processo manual para unidade de USUARIO astro-pwa-telemetry.service, instalada em ~/.config/systemd/user/ e habilitada no default.target. Fonte em deploy/astro-pwa-telemetry.service; barramento %t/bus explicito, Restart=on-failure. Linger=yes ja existente foi preservado. Nao altera servicos originais do Astroberry e nao inicia KStars/Ekos/INDI.
- Unidade validada por systemd-analyze --user verify; ativa/enabled e snapshot fresco. Teste de falha SIGKILL somente do proprio coletor comprovou recuperacao automatica e atualizacao da telemetria. Caddy e cinco servicos originais mantiveram estado/PID. Nenhum reboot do Pi nesta etapa: boot real ainda requer observacao futura, configuracao persistente esta habilitada.
- Perfis ganharam mountConnection.transport (unspecified/bluetooth/usb/network) e bluetoothMode (unconfirmed/classic-serial/ble). Novo perfil padrao indica Bluetooth com tipo a confirmar. Legados sem campos continuam validos e nao sao sobrescritos automaticamente; usuario pode selecionar Bluetooth e salvar seu perfil existente. Exportacao/importacao preservam os novos campos.
- Arquitetura prevista: celular pela rede -> PWA -> Ekos/INDI no Pi -> transporte Bluetooth da montagem. Nao usar Bluetooth do navegador ou conexao concorrente direta. Confirmar Classic serial vs BLE e compatibilidade do controlador presencialmente; sem presumir MAC, PIN, canal, porta/baud ou conexao separada do rotador. Ver docs/MONTAGEM-BLUETOOTH.md.
- Modelos de perfis/JSON/legados e assets/publicacao passaram. Edge/CDP movel confirmou Bluetooth/tipo pendente, salvar/recarregar, troca USB, preservacao exata do armazenamento legado e controles simulados. Regressao do painel Ekos passou com unidade automatica, atualizacao e polling encerrado ao fechar. Equipamentos fisicos nao testados.
- Backup somente no Pi: backups/autostart-bluetooth-20261124-020801 (UTC), com arquivos anteriores, estado da unidade ausente e PIDs/estados dos servicos originais. Instrucoes/estado locais preservados no mesmo backup antes de atualizar. Sem novos backups Windows.
- Interface: /pwa/?v=mount-bluetooth . Ajustes > Equipamentos para registrar o transporte; Conexao para leitura do Pi. Os comandos fisicos permanecem MockBridge. Nao instalar/registrar SW nem executar install.sh.

---

# Primeira integracao Ekos: telemetria somente leitura - 23/11/2026

- Usuario autorizou continuar a integracao e informou que esta longe dos equipamentos; nao e necessario conecta-los para esta etapa. Nenhuma captura, movimento, conexao de driver ou inicializacao do Ekos foi executada.
- Painel Conexao da barra superior agora mostra estados observados no KStars pelo D-Bus. SIMULACAO permanece visivel; captura/GoTo/foco/rotacao da PWA continuam MockBridge, separados da telemetria.
- Coletor integration/ekos_readonly.py usa getters fixos, NameHasOwner/GetNameOwner e destino unico do barramento para evitar auto-start do KStars. Publica atomicamente somente frontend/telemetry/ekos.json sob /pwa/. Sem servidor novo, porta, API de comandos, dependencia instalada ou alteracao de Caddy/servicos/rede.
- Snapshot contem apenas estados, disponibilidade e nomes limitados de dispositivos; nao publica logs, credenciais, seriais, imagens ou caminhos de captura. Dados de runtime e PID/lock ignorados no Git. Nomes sao exibidos como texto; rejeita schema invalido, leituras antigas (>30s) e relogio futuro divergente. GET somente da mesma origem; atualizacao periodica apenas com painel aberto, cancelamento e controle de concorrencia.
- Observacao atual: KStars 3.8.2 disponivel; Ekos/INDI pelo Ekos Inativo (0), nenhum dispositivo informado; modulos indisponiveis. Nao confundir perfil Simulators do INDI Web Manager com dispositivos fisicos conectados ao Ekos.
- Coletor iniciado como processo isolado do projeto, PID2734 nesta sessao. Ainda NAO inicia automaticamente apos reboot. A leitura fica explicitamente desatualizada/indisponivel se ele parar; proxima etapa preparar inicializacao automatica com barramento do usuario, preservando servicos originais. Detalhes em docs/EKOS-SOMENTE-LEITURA.md.
- Backup datado/verificado somente no Pi: backups/ekos-readonly-20261124-015607 (UTC); backups anteriores da preparacao em backups/ekos-readonly-20261121-024731 e -024751 preservados. Instrucoes/estado Windows atuais copiados ao primeiro backup antes de atualizar os registros, sem criar backups Windows.
- Testes puros passaram: KStars ausente/encerrado, owner unico, timeout, comandos desconhecidos, modulos ausentes, allowlist e dados invalidos/antigos. Edge/CDP movel900x410 confirmou painel, atualizacao real do snapshot, duas atualizacoes concorrentes, polling encerrado ao fechar, nenhum GoTo e recursos somente locais. verify-assets e verify-published-static passaram (31 assets, Gaia por amostra e rotas originais preservadas).
- Verificacao HTTP: file_server responde com o mesmo tipo de snapshot estatico tambem a POST/PUT/DELETE; nao interpreta comandos nem modifica dados. Nao afirmar rejeicao405. Controle real futuro exige backend proprio revisado, sem converter esse arquivo em RPC arbitrario.
- Acesso: http://192.168.18.18/pwa/?v=ekos-readonly ; tocar no icone de Conexao/Wi-Fi. Teste fisico no Redmi/equipamentos ainda pendente; nao e necessario hardware para validar ausencia/disponibilidade nesta etapa.

---

# Backups Windows removidos com preservacao no Pi - 20/11/2026

- Usuario autorizou explicitamente apagar tambem os backups Windows e depender do Pi/GitHub. Esta orientacao substitui a preservacao de backups Windows das etapas anteriores.
- 48 conjuntos, 6842 arquivos, 224.02 MiB removidos do Windows apos verificacao SHA-256 do arquivo e de cada conteudo no Pi. Historicos preservados em ~/astro-pwa/backups/windows-20261120/backups-windows.tar.gz, com manifesto e VERIFICADO.json, acesso privado. Arquivo temporario de transferencia Windows tambem removido.
- Codigo/clone local e documentos ativos preservados; GitHub guarda codigo versionado. Dados volumosos e historicos nao versionados ficam no Pi. Nenhuma alteracao de frontend, servicos, rede ou hardware nesta etapa.
- Daqui em diante, fazer backups datados/verificados somente no Pi antes de editar. Nao recriar backups, catalogos completos ou previa servida no Windows sem nova orientacao. Manter codigo e progresso no GitHub.

---

# DSS regional e limpeza Windows concluidos - 20/11/2026

- Usuario autorizou retomar implementacoes e apagar arquivos Windows desnecessarios para liberar espaco.
- Publicadas 8162 texturas DSS originais adicionais, niveis 4-7, 550.74 MiB, em 13 regioes. Escala nominal maxima ~3.2 arcsec/pixel, contra ~52 da base geral nivel3, preservada fora dessas areas. Ver docs/DSS-REGIONAL-OFFLINE.md para cobertura, limitacoes e reproducao.
- Dados detalhados somente no Pi, em frontend/vendor/stellarium/skydata/surveys/dss/. regions.json versiona metadados/hashes; tiles novos e REGIONS-READY ignorados pelo Git. Staging preservado em ~/astro-dss-build-20261120. Sem dependencias instaladas ou recompilacao do motor.
- Gerador verifica selecao conservadora HEALPix, ancestrais, RIFF/WebP e SHA-256. Publicacao verifica tudo, recusa sobrescrever tiles diferentes, preserva nivel3 e ativa hips_order7 por ultimo. Backups verificados: backups/dss-regional-20261121-015720 e backups/dss-publication-20261121-020619 (relogio UTC do Pi).
- Testes puros de geometria/cobertura e verify-assets/verify-published-static passaram. Edge/CDP movel 900x410, DPR2.75 e FOV0.75 graus recebeu texturas ordem7 de M42, IC4604 e M31; sem recursos externos, erros JS ou GoTo. Capturas inspecionadas em E:/Astroberry-QA/DSS-20261120. Referencias anteriores em FOV4 graus; nao sao comparacao pixel a pixel no mesmo zoom. Fluidez/gestos no Redmi fisico ainda pendentes.
- Busca por toque novamente verificada em 900x410 e 720x410. Equipamentos continuam exclusivamente MockBridge, sem backend/captura/INDI/KStars/Ekos reais; sem Caddy, rede, servicos ou SW alterados. AP fisico ainda precisa teste manual sem desconectar a sessao STA em uso.
- Limpeza Windows: 3.192 GiB de SDKs reproduziveis/perfis QA encerrados +2.145 GiB de cache Gaia duplicado/tiles filtrados parciais; total ~5.34 GiB liberados, C com cerca de5.7 GiB livres na verificacao. 17988 arquivos de origem conferidos por hash com cache integral no Pi, zero divergencias. Amostras filtradas tinham compressao diferente, mas registros descomprimidos identicos; derivados reproduziveis removidos apos verificacao da origem. Nenhum arquivo do Pi foi apagado.
- Codigo, .git, fontes/receitas do Stellarium, propriedades, documentos, backups, testes e resultados preservados. Detalhes da limpeza em astroberry-pwa/limpeza-ferramentas-20261120.json, limpeza-catalogos-verificacao-20261120.json e limpeza-catalogos-removidos-20261120.json no Windows. Nao recriar catalogos/servidor Windows automaticamente.
- Link atual: http://192.168.18.18/pwa/?v=dss-regional . Aproxime os alvos das regioes incluidas para carregar detalhes; fora delas usa base geral. Melhorias futuras: avaliar qualidade no Redmi, ampliar regioes conforme necessidade e validar operacao exclusivamente pelo AP.

---

# Proxima iteracao: melhorar imagens de nebulosas - 18/11/2026

- Usuario considera a resolucao das nebulosas ainda muito ruim; priorizar melhoria visivel dos detalhes fotograficos do planetario na proxima sessao.
- Ampliar dados/tiles fotograficos locais de maior resolucao (DSS/levantamento compativel), distinguindo resolucao de texturas, densidade do canvas e catalogos estelares. Catalogos adicionais sozinhos nao melhoram fotografias.
- Dados volumosos somente no Pi, uso integralmente offline via STA/AP, carregamento progressivo e desempenho adequado ao Redmi. Validar comparacao visual no celular e armazenamento antes de ampliar cobertura.
- Registro apenas: nenhuma imagem baixada, nenhum frontend, servico ou equipamento alterado nesta etapa.

---

# Busca do planetario corrigida - 18/11/2026

- Falha reproduzida diretamente na PWA do Pi: resultados existiam, mas overflow-x:auto da barra recortava a lista no eixo vertical, impedindo visualizacao/toque.
- Resultados movidos para fora da faixa rolavel interna, mantendo rolagem horizontal dos controles e lista sobreposta com rolagem propria. CSS versionado para atualizar cache.
- Backup Pi verificado: backups/busca-objetos-20261119-024851. Backup local: backups/busca-20261118-234852.
- verify-assets passou; novo verify-search-browser.cjs reproduziu falha anterior e passou apos correcao em Edge/CDP touch, 900x410 e 720x410, densidade 2.75. M42, NGC7000, Sirius, busca sem resultados e limpeza verificados; inspecao nao altera sessao/apontamento. Validacao fisica no Redmi ainda pendente.
- Frontend atualizado diretamente no Pi, sem recarga de servicos, alteracao de catalogos, backend, rede ou hardware. Continua MockBridge e sem registro de SW. Acessar /pwa/?v=busca.

---

# Publicacao no Pi autorizada e ativa - 18/11/2026

- Usuario autorizou concentrar a PWA no Pi: acesso direto em /pwa/ pelo Caddy, HTTP/HTTPS existentes, sem dependencia do Windows.
- STA: http://192.168.18.18/pwa/ . Hostname preferido: http://astroberry.local/pwa/ . Em AP, usar o hostname ou o gateway/IP do Pi nessa rede com /pwa/. Nao assumir IP do AP sem confirmar.
- Perfil Hotspot original: AP, autoconnect yes, prioridade -900, IPv4 shared. Rota validada com Host do AP, escuta em todas as interfaces; hotspot fisico ainda nao ativado/testado nesta sessao para preservar a conexao STA.
- Backup verificado backups/publicacao-pi-20261119-021956; drop-in /etc/caddy/astro-pwa.conf substituido por deploy/caddy-pwa.conf estatica. Main Caddyfiles originais preservados. Recarga graciosa com PID inalterado.
- Corrigidas rotas globais indevidas do drop-in legado: /api/* desviava ao backend parado e retornava502. INDI original agora retorna200; raiz Manager e websockify preservados. Sem backend PWA, servicos de equipamentos ou rede alterados.
- Gaia G<=16 completo e imagens locais servidos diretamente pelo Pi. Somente MockBridge; sem captura ou movimentos reais. Sem install.sh, instalacao PWA ou registro automatico de SW.
- Usuario usa perfil padrao: sem dados de perfil para migrar. Servidor Windows temporario encerrado e arquivos preservados. Manter o mesmo hostname/protocolo evita separar localStorage entre STA/AP.
- HTTPS confiavel no Redmi ainda necessario para sensores/instalacao; GPSd e integracao real continuam futuras. Detalhes em deploy/README.md.

---

# Gaia G<=16 concluido no Pi - 18/11/2026

- Pacote completo: 84675941 estrelas, 44780 tiles, 1536.65 MiB, niveis 3 a 8. READY e manifesto SHA-256 verificados no staging e no destino.
- Local: frontend/vendor/stellarium/skydata/gaia16/. Dados volumosos somente no Pi, conforme pedido. Windows continua na base ate magnitude 12; nao copiar o pacote completo para o Windows.
- Codigo, metadados, manifesto e testes no Git; tiles e READY ignorados de proposito. Reproducao manual com tools/build-gaia16.py; uso do mapa nao consulta internet.
- Edge/CDP selecionou estrela Gaia real G=15.9375; eventos sinteticos de sensores e regressoes de navegacao/mosaico/GoTo mock passaram. Catalogo nao implementa guiagem real.
- DSS permanece nivel 3 (~52 arcsec/pixel). Mais detalhes exigem tiles fotograficos superiores; niveis 6-7 fornecem escala nominal ~6.4-3.2 arcsec/pixel. Nenhuma textura nova nesta etapa.
- Sem publicacao /pwa/ no Pi, sem SW registrado, instalacao, backend, Caddy, servicos, rede ou hardware alterados. Validacao fisica no Redmi e HTTPS/gpsd continuam futuros.

---

# Gaia G<=16 em preparacao no Pi - 18/11/2026

- Usuario pediu catalogo ate magnitude 16 e esclareceu manter o catalogo completo somente no Pi. Windows quase sem espaco; nao apagar backups ou arquivos existentes para liberar disco.
- Codigo inclui fonte Gaia opcional local, habilitada somente com READY.json de pacote completo; fallback explicito ate magnitude 12 se ausente. Nenhum acesso externo em runtime. Binario do motor inalterado.
- Gerador tools/build-gaia16.py recorta G<=16, preserva linhas/IDs/astrometria, percorre hierarquia e gera manifesto/hashes. Dados volumosos Norder* e READY ficam fora do Git; codigo, propriedades e manifesto sao versionados.
- Staging no Pi: ~/astro-catalog-build-20261118; geracao em processo manual, nao servico, com cache original preservado. Comando corrente: python3 -u tools/build-gaia16.py --cache cache/gaia-v1 --workers 24 --max-download-mib 8192. NAO afirmar pacote completo antes de terminar e passar tests/verify-gaia16.py.
- Cache parcial local criado nesta etapa e preservado: astroberry-pwa/catalog-cache/gaia-v1 e frontend/vendor/stellarium/skydata/gaia16/Norder*. Nao continuar baixando no Windows. Nao copiar o pacote completo para a previa Windows.
- Teste Edge/CDP passou com tiles reais do Pi lidos somente em memoria: selecionou Gaia 16428250739584, G=15.9375, mesma magnitude retornada pelo motor. Fixture regional explicita nao simula cobertura global completa; precisa verificacao integral separada. Relogio do motor congelado somente no teste de hit preciso para evitar deriva terrestre durante carregamento.
- Fallback, navegacao, mosaico, GoTo mock e sensores sinteticos passaram. Verificador do marcador rejeita pacote ausente/invalido. Teste fisico no Redmi ainda pendente.
- Resolucao DSS atual corrigida na documentacao: nivel 3 ~52 arcsec/pixel, nao 26; nivel 4 ~26, 5 ~13, 6 ~6.4, 7 ~3.2, 9 ~0.8. Nenhuma imagem DSS adicional nesta etapa. Melhoria exige tiles mais finos, preferencialmente regionais.
- Ao terminar: verificar cobertura/hashes no Pi, backup datado do repo remoto antes da sincronizacao, salvar GitHub e metadados sem levar binarios Gaia ao historico Git. Publicacao /pwa/ pelo AP ainda NAO autorizada nesta etapa; nao modificar Caddy, rede, servicos ou hardware.

---

# Iteracao de planejamento e catalogos offline - 18/11/2026

- Retomada autorizada pelo usuario. Implementado rotulo CAMPO com focal da sessao em mm; removida soma automatica da orientacao do ceu ao angulo visual do campo.
- Novo modo Posicionar para arrastar o campo; Posicionar grade para transladar e girar o mosaico completo com dois dedos. Confirmar/Cancelar explicitos, coordenadas pelo motor e regeneracao esferica dos paineis. Gestos nao acionam hardware.
- GoTo separado e exclusivamente simulado para campo livre, centro do mosaico ou painel escolhido. Operacoes pendentes bloqueiam planejamento; captura/perfil/sensores/GoTo bloqueados durante edicao aberta.
- Catalogo estelar oficial local ate magnitude 12 (niveis 0-3), substituindo a fonte renderizada ate magnitude 7; dados antigos preservados. DSS colorido local nivel 3 com cobertura do ceu, 1789 novos assets, cerca de 37,71 MiB no total. Detalhes fotograficos aparecem ao aproximar, com resolucao limitada; catalogo DSO permanece anterior.
- Creditos, properties originais, hashes/tamanhos e ferramenta manual de reproducao preservados. Nenhuma requisicao externa em runtime; motor binario inalterado.
- Detalhes, uso e plano concreto do AP em docs/PLANEJAMENTO-E-CATALOGOS.md. Publicacao em /pwa/ no Pi, HTTPS confiavel, instalacao/SW, gpsd e hardware continuam pendentes de etapas proprias. Nao executar install.sh ou alterar Caddy/rede/servicos.
- Backup local verificado: backups/planejamento-catalogos-20261118-204916. Backup remoto verificado: backups/planejamento-catalogos-20261119-000103 (nome no relogio UTC do Pi). Previa anterior: TEMP/astroberry-preview-before-planning-20261118-205852.
- Previa Windows atualizada em /pwa/, IP 192.168.18.8 porta 8766, sem backend/registro de SW. Novo servidor temporario iniciado conforme autorizacao permanente; firewall inalterado. Validacao fisica no Redmi ainda necessaria; nao confundir Edge/CDP com teste no aparelho.

---

# Proxima iteracao: rotulo do campo com distancia focal - 18/11/2026

- No enquadramento, substituir a resolucao do sensor exibida ao lado de Campo pela distancia focal da lente configurada, em milimetros (exemplo: Campo - 200 mm).
- O rotulo deve acompanhar a focal efetivamente usada na sessao, inclusive ajustes no painel de enquadramento, sem ficar preso ao valor inicial do perfil.
- Resolucao do sensor permanece nos dados/configuracao do equipamento e nos calculos pertinentes; retirar somente sua exibicao nesse rotulo.
- Pedido expressamente adiado pelo usuario: registrar agora e implementar apenas na proxima iteracao. Nenhuma alteracao de frontend nesta etapa.

---

# Pendencias futuras: AP, enquadramento mobile e planejamento por arraste - 18/11/2026

Registro de requisitos solicitado pelo usuario; nenhuma implementacao nesta etapa. Complementa a prioridade de catalogos e visual proximo do Stellarium desktop.

## Uso autonomo pelo AP do Raspberry
- Preparar e validar a disponibilizacao isolada em /pwa/ no proprio Pi, acessivel pelo celular conectado somente ao AP dele, sem Windows, roteador ou internet. Confirmar o IP real do AP; nao assumir 192.168.0.1.
- Arquivos e catalogos devem ser locais. Planejar HTTPS confiavel para sensores no celular e avaliar separadamente instalacao/service worker, sem registra-lo automaticamente.
- Publicacao e eventuais ajustes de servidor/configuracao exigem etapa propria autorizada; este registro nao altera Caddy, rede, firewall ou servicos. A previa atual continua dependente do Windows.

## Bug relatado: angulo do enquadramento no mobile
- Ao girar/navegar o fundo do planetario no celular, o retangulo gira junto e muda o angulo visual. No desktop, segundo o usuario, o campo permanece travado no angulo definido enquanto somente o fundo se move.
- Reproduzir e corrigir a diferenca: navegacao do ceu nao deve alterar o angulo definido nem a orientacao visual travada do retangulo. Alterar rotacao somente na edicao explicita; manter separados angulo desejado, orientacao/projecao do ceu e angulo informado pelo equipamento.
- Verificar a conversao entre orientacao na tela e angulo celeste para que planejamento e futuro GoTo/rotador correspondam ao enquadramento aprovado, sem saltos ou deformacoes. Testar toque, dois dedos, zoom e desktop; nao atribuir causa antes de reproduzir.

## Planejamento por posicionamento direto
- Permitir arrastar o campo individual e a grade inteira do mosaico para a regiao desejada, com modo de edicao explicito para distinguir mover o planejamento de navegar o ceu.
- Permitir girar o mosaico como conjunto rigido no plano de planejamento, preservando proporcao, tamanho angular, sobreposicao e disposicao dos quadros. Recalcular coordenadas pela geometria celeste; nao deformar quadros por transformacoes independentes ou apenas CSS.
- Converter o centro posicionado na tela para RA/DEC usando a projecao/inversa do motor e armazenar centro/orientacao do campo ou plano, inclusive posicoes de cada painel. Permitir regiao livre sem objeto catalogado, como uma constelacao inteira.
- O GoTo deve usar as coordenadas confirmadas do campo ou do painel escolhido, em vez de depender somente do nome de um objeto. No mosaico, deixar explicito se o destino e o centro do plano ou um painel; nao iniciar automaticamente uma sequencia.
- Arrastar e girar apenas planejam; nao executar GoTo, motores ou capturas durante gestos. Acao GoTo separada e explicita, exclusivamente MockBridge ate futura autorizacao de hardware.
- Esta evolucao futura substitui a exigencia anterior de campo sempre centralizado e nao arrastavel SOMENTE durante edicao do planejamento. Fora dela, preservar o comportamento central de apontamento/captura e prever recentralizacao do plano apos apontamento.
- Validar cancelamento, polos e passagem RA 0/360, zoom, rotacao global e consistencia das coordenadas/painel. Imagem demo sem WCS nao oferece posicionamento astronomico confiavel; esta capacidade se aplica ao planetario, e a imagens somente com futura calibracao apropriada.

---

# Prioridade da proxima iteracao: catalogos e visual do planetario ? 18/11/2026

- Pedido do usuario: priorizar novos catalogos e aproximar ao maximo a aparencia e a experiencia do planetario do Stellarium desktop, respeitando os recursos do motor Web e o desempenho do Redmi Note 12S.
- Ampliar catalogos estelares e de ceu profundo, nomes e informacoes dos objetos; estudar imagens locais de nebulosas e galaxias e levantamentos HiPS/DSS. Catalogos de objetos e imagens sao entregas distintas: ampliar catalogos sozinho nao acrescenta fotografias.
- Manter funcionamento integralmente offline no campo, com recursos armazenados no Pi, servidos sob /pwa/, sem depender de CDN ou internet. Planejar cobertura geral leve e detalhes progressivos por regiao conforme armazenamento, memoria e fluidez.
- Antes da implementacao, avaliar compatibilidade dos dados com a versao integrada, volume em disco, desempenho e selecao/zoom. Nao prometer equivalencia completa entre Stellarium Web e desktop.
- Este registro apenas define a prioridade futura: nenhum catalogo baixado, nenhum codigo executado ou modificado, nenhum pacote instalado. Equipamentos seguem exclusivamente MockBridge; GPSd e sensores fisicos permanecem etapas futuras.

---

# Navegação nativa, visual e sensores — 18/11/2026

- Céu usa projeção estereográfica padrão do Stellarium (projection=2). Arraste e pinça são enviados diretamente a core_on_mouse; roda/zoom usam core_on_zoom. Não recalcular RA/DEC nem forçar norte para cima a cada movimento. A PWA lê a câmera do motor para HUD, seleção e planejamento, sem recentralizá-la durante o arraste.
- Projeção/inversa das sobreposições seguem a mesma estereografia e conversões ASTROM/VIEW do motor. Campo permanece no centro, conserva proporção e tamanho angular; sua apresentação acompanha a orientação celeste atual. Ângulo desejado do rotador permanece separado do ângulo visual e do informado simulado. Contador acompanha o campo. Ajuste de mosaico considera os cantos projetados.
- Nomes, seleção e ponteiro são desenhados pelo Stellarium. Visual permite linhas, nomes, figuras/limites de constelações, Via Láctea, grade, atmosfera, horizonte e pontos cardeais. Paisagem leve guereins copiada do exemplo oficial já preservado nas fontes correspondentes; nada depende da internet. Interface externa Astroberry, perfis e controles de captura continuam próprios da PWA; não é cópia de todos os menus do desktop Stellarium.
- Hora inicial vem do navegador e progride no motor. Posição provisória interna não é exibida como posição real; interface informa GPSd pendente. Não consultar geolocalização do celular. Novo ObserverContext recebe latitude/longitude/elevação/UTC/fonte validados por um adaptador futuro, permite invalidar a posição e atualiza o observador do motor. Não há conexão real com gpsd, INDI, Ekos ou montagem nesta etapa.
- Novo botão Sensores: ativação por ação explícita e permissão quando exigida; leituras deviceorientation convertidas pelo modelo W3C Z-X-Y e compensação de paisagem. Calibração relativa na primeira leitura, recalibração e desativação disponíveis. Orientação movimenta somente a câmera virtual; não altera alvo, GoTo, captura ou ângulo do rotador.
- Sem posição/heading calibrados, modo relativo à vista inicial, não apontamento absoluto do céu real. Arraste manual, enquadramento, centralização, planejamento de mosaico, retrato, segundo plano e saída do planetário pausam o modo. Dados ausentes/negados/indisponíveis são informados, sem inventar leituras.
- Sensores do navegador requerem contexto seguro. A prévia Windows HTTP em IP de LAN não oferece esse contexto: botão informa necessidade de HTTPS confiável. Não habilitar flags inseguras, instalar certificados nem alterar Caddy/firewall para contornar. Preparar HTTPS confiável e validação física numa etapa posterior. Referência: https://www.w3.org/TR/orientation-event/ . Internet não é necessária depois de servir arquivos localmente por HTTPS.
- Testes puros: matrizes de pose em paisagem, ortogonalidade, giro relativo/360°, recalibração, validação do observador e avanço de UTC. Edge/CDP validou projeção=2, ausência de lookAt artificial durante arraste, pinça, seleção, rotação, mosaico e bloqueio com aviso em HTTP. Fixture HTTP somente em loopback (contexto seguro padrão) validou movimento com eventos sintéticos de orientação e desligamento, sem mudar apontamento. Teste físico do giroscópio no Redmi permanece pendente.
- Sem recompilar ou modificar o binário do Stellarium; hardware permanece em MockBridge. Sem backend, scripts de captura, instalação, serviços, firewall ou rede alterados. Prévia estática pode continuar ativa conforme autorização permanente.
- Backup Windows anterior verificado: TEMP/astroberry-before-native-sky-sensors-20261118-050357-987014. Salvar commit/estado e encerrar implementação nesta etapa, conforme pedido do usuário. Retomar lendo AGENTS.md e contexto, preservando todos os backups/arquivos.


---

# Nitidez e seleção nativa — 18/11/2026

- Removido o limite fixo de 1,5× dos canvases WebGL e de sobreposição. Usar devicePixelRatio real, com limites do GPU e orçamento máximo de 8 Mi pixels, sem deformar a vista. No teste de 900 px CSS a 2,75×, ambos os canvases usam 2475 px de largura.
- Seleção agora passa pelo hit-testing nativo do Stellarium, incluindo estrelas/objetos que não existem no catálogo reduzido da PWA e os rótulos reconhecidos pelo motor. Não há mais fallback silencioso da seleção para uma lista limitada enquanto o Stellarium está ativo.
- Ao tocar, ler designações, nome, magnitude e coordenadas do objeto nativo. Converter ICRF/ASTROM pelo motor; aproveitar nomes conhecidos sem substituir as coordenadas nativas por posições antigas. Registrar alvos adicionais somente num catálogo transitório em memória, sem alterar os catálogos locais originais.
- Inspecionar não muda alvo da sessão, GoTo ou captura. Selecionar associa explicitamente o objeto; GoTo continua somente MockBridge. Coordenadas atualizadas de um mesmo alvo só entram no estado da sessão por nova seleção explícita, respeitando os bloqueios de captura/GoTo concorrentes.
- Busca complementada pelo core_search nativo para designações/nomes disponíveis no motor local; não baixa catálogos ou consulta serviços da internet. Seleção e busca limitadas ao conteúdo local disponível, não prometem todos os catálogos do site completo.
- Detalhes de objetos continuam acessíveis mesmo com a grade de mosaico visível.
- Removido cálculo duplicado de milhares de pontos de hit-testing na camada PWA. Preservados arraste/pinça, rotação explícita de campo, mosaico e desktop. Limpar seleção ao fechar os detalhes; pesquisa destaca o objeto nativo sem mover equipamentos.
- Testes puros de densidade/limites gráficos e catálogo transitório passaram. Edge/CDP a 2,75× confirmou seleção por toque de uma estrela nativa com identificação única fora do catálogo PWA, dados, associação e GoTo mock; demais gestos/mosaico/exportação e ausência de recursos externos continuam verificados. Uso físico no Redmi ainda pendente.
- O aumento da resolução do canvas melhora estrelas, linhas e textos; texturas de fundo continuam limitadas aos dados locais iniciais. Nenhum catálogo adicional, novo motor binário ou pacote do sistema foi instalado nesta correção.


---

# Stellarium integrado e offline — 18/11/2026

- Substituição visual na mesma área do planetário: motor oficial Stellarium Web Engine compilado do commit público 2103935134e09ba1715171241769fce03cebebe4. Não utiliza iframe do site, CDN, analytics ou servidor externo.
- Motor JS/WASM e catálogos iniciais armazenados em frontend/vendor/stellarium. Recursos estáticos do próprio Pi/servidor local são carregados por HTTP/XHR/fetch sob /pwa/; a restrição antiga de ausência absoluta de fetch tem exceção para esses assets, nunca para APIs de equipamentos ou internet. Não registrar service worker automaticamente.
- Build feito apenas em pasta isolada Windows. Nenhum pacote, serviço ou configuração do Pi alterado. Fontes correspondentes, licenças, script e hashes preservados em third_party/stellarium; SDK e dependências de compilação não são enviados como frontend.
- Carregamento preguiçoso ao abrir Planetário; WebGL nativo como fundo e camada transparente da PWA para toque, seleção, campo e mosaico. Renderização limitada a aproximadamente 30 fps somente enquanto a vista está aberta. Canvas do exemplo não registra seus próprios gestos: a PWA controla arraste/pinça e edição explícita da rotação.
- Conversão de coordenadas ASTROM/VIEW/MOUNT feita pelo próprio motor; projeção/inversa e norte celeste usados para sobrepor corretamente alvos e mosaicos. Tempo do observador fixado na inicialização; sem posição física do usuário configurada e sem horizonte/visibilidade apresentados como reais. Vista equatorial é para planejamento. Não constitui calibração/plate solving da foto.
- Base inicial offline: estrelas até magnitude 7, catálogo DSO, constelações ocidentais e Via Láctea do exemplo público. Busca/seleção da sessão continua no catálogo local Astroberry já existente; não prometer seleção de todos os objetos de catálogos mais profundos do motor. Expansão dos dados e localização/horário configuráveis são evoluções futuras.
- Se WebGL/WebAssembly falhar ou o contexto gráfico for perdido, retornar explicitamente ao planetário anterior com aviso. Abertura via file:// usa a visualização anterior; validar o motor real por servidor HTTP. Não trocar silenciosamente o nome do renderer.
- MockBridge mantém GoTo, captura e rotador exclusivamente simulados. O Web Engine não incorpora automaticamente drivers ou protocolos de montagem do Stellarium desktop. Integração INDI/Ekos/OnStepX permanece separada e ainda não implementada.
- Smoke test renderizou o motor real com 38 requisições locais, nenhuma externa e sem erros; alvo centrado por conversão nativa. Edge/CDP validou renderização, projeção/inversa, arraste, pinça in/out, rotação desejada sem motor, bateria, mosaico 2×3, exportação e Desktop. Capturas stellarium-mosaic-qa.png e stellarium-touch-qa.png. Teste físico no Redmi ainda pendente.
- Cópia anterior do frontend verificada antes da alteração em TEMP/astroberry-before-stellarium-20261118-040048-290351. Preservar commits e backups anteriores. Prévia principal só é atualizada depois da validação isolada.


---

# Mosaico inicial e acesso Desktop — 18/11/2026

- Novo Mosaico no dock esquerdo: planejamento de 1–5 linhas por 1–5 colunas, até 25 painéis, sobreposição nominal de 0–50%, rotação e ordem por linhas/serpentina.
- Escolher centro da vista ou alvo da sessão, gerar a grade sobre o planetário, ajustar a vista, recolher o editor, ocultar a grade e inspecionar cada painel. Inspecionar muda apenas a vista virtual; nunca executa GoTo, rotação ou captura.
- Coordenadas calculadas em geometria esférica, com sensor físico e focal do perfil; orientação dos campos transportada pela esfera e cantos calculados por painel. Sobreposição é nominal no plano de referência, não garantia de cobertura real; campos muito amplos são rejeitados nesta versão. Validar futuramente com astrometria.
- Plano imutável registra perfil, focal, sensor, centro, ordem, sobreposição e cada painel com AR/DEC, rotação e cantos. Alterar perfil/focal marca o rascunho anterior como desatualizado; gerar novamente para atualizá-lo.
- Rascunho em memória. Exportação JSON identificada astroberry-mosaic-plan versão 1, simulated=true, status=draft. Não é sequência executável. Não há importação, persistência no Pi, montagem final das imagens ou execução automática nesta etapa.
- Grid não intercepta gestos do céu. Ocultar restaura o campo individual; abrir enquadramento também retorna ao campo individual. Bateria continua discreta nos metadados inferiores.
- Novo Desktop/VNC no dock: abre quadro com endereço HTTP/HTTPS editável do Astroberry Manager e link em outra aba; pode pedir login e depois selecionar Desktop no Manager. URL padrão http://astroberry.local/ na prévia Windows; no ambiente atual pode-se usar http://192.168.18.18/. Não foi localizada rota independente de desktop; não inventar /desktop/ ou /vnc.html. Acesso é real e explicitamente separado da simulação; sem conexão VNC automática, senha armazenada ou alteração dos serviços originais.
- Usuário quer evoluir a configuração de KStars/Ekos/equipamentos pela PWA, reduzindo a necessidade de VNC. Manter atalho de contingência. Isto é uma direção futura, não implementação de todos os recursos nem autorização automática para comandar hardware.
- Novos mosaic.js, mosaic-ui.js e desktop-ui.js. Testes de geometria esférica, polos/AR, tamanho angular por painel, sobreposição, imutabilidade e entradas inválidas passaram. Teste Edge/CDP confirmou geração 2×3, grade/lista, exportação, inspeção sem movimento, navegação, aviso de perfil alterado e validação do link Desktop. Captura docs/mosaic-qa.png; validação física no Redmi pendente.
- Todos os componentes continuam locais e simulados. Sem backend, instalação, INDI/Ekos/KStars reais, novos serviços, firewall ou configuração do sistema. Stellarium offline continua pendente; o modelo do mosaico é separado do renderizador para reaproveitar na migração.


---

# Estado em 18/11/2026 — bateria do sistema e correção dos gestos

- Nova bateria na barra superior: ícone, porcentagem e cores graduais de verde a vermelho. Carga baixa/crítica indicada visualmente e no texto acessível; símbolo de carregamento.
- Sem sensor físico: padrão é carga desconhecida (—%), nunca uma medição inventada. Tocar no ícone abre demonstração manual identificada SIMULAÇÃO, com slider 0–100%, carregamento e opção de voltar a desconhecido. Não usa a bateria do celular, não persiste nem descarrega artificialmente com timer.
- Modelo independente battery.js; atualização por assinatura do MockBridge; UI em battery-ui.js. Futura telemetria da bateria que alimenta o sistema pode substituir o adaptador sem confundir dados reais com simulação. Sem integração de hardware nesta etapa.
- Causa confirmada do bloqueio do planetário: .stage.framing-active .image-plane tinha especificidade maior que a regra para desabilitar eventos no planetário. A camada interceptava os toques do canvas. Corrigidas as prioridades sem alterar a captura/rotação da tela de imagem.
- Navegação: um dedo arrasta; pinça aproxima/afasta. Toque curto na borda do campo ativa edição; dois dedos então giram o ângulo desejado. Navegar sai da edição e devolve eventos ao canvas. O interior do campo permanece navegável fora da edição; seleção de objetos continua disponível.
- Campo central, proporção do sensor e tamanho calculado pela focal preservados. Teste confirmou que mudar 50 mm para 200 mm reduz o tamanho do campo, sem mudar o zoom do céu. Gesto não altera ângulo informado nem envia movimento real.
- Verificações de assets/sintaxe/modelos e regressões existentes passaram. Novo verify-battery.cjs. Novo verify-touch-browser.cjs usa Edge headless + CDP para eventos touch confiáveis: hit-testing real, arraste, pinça in/out, ativação por toque, focal, rotação e bateria; nenhuma requisição HTTP externa. Screenshot battery-touch-qa.png. Uso físico no Redmi ainda pendente.
- Stellarium offline continua a direção aprovada. Esta entrega corrige o protótipo atual; não instala nem integra ainda o motor Stellarium e não representa céu atual/efemérides.
- Backup Windows verificado antes de editar: TEMP/astroberry-before-battery-touch-20261118-025817. Fonte revisada em v2-review/pwa; clone Git Windows em astroberry-pwa/repositorio. Sincronizar com Pi somente após confirmar acesso, ler especificação/contexto atuais e criar backup remoto verificado.
- Pi não respondeu via ssh Astroberry no IP anterior 192.168.18.18. Solicitado IP atual ao usuário. Servidor temporário Windows anterior também não está ativo; não foi iniciado novo servidor nem alterado firewall. Não há novo link de prévia ativo nesta etapa.
- Nenhum backend, instalador, serviço, configuração de rede ou hardware foi alterado. Não executar scripts antigos de migração cegamente. Próximo passo: sincronizar com Pi após reconexão e validar no Redmi; prosseguir depois com Stellarium local/offline.


---

# Marco de versionamento — 16/11/2026

- Usuário autorizou versionar e enviar ao GitHub. Repositório existente sm-192/astro-pwa verificado privado, branch master, histórico anterior preservado.
- Marco: Protótipo v2 — planetário local e captura simulada. Sem publicação da PWA e sem alteração de serviços/hardware.
- Versionar frontend completo, asset demonstrativo local, especificação, contexto, README atualizado, diff preexistente do instalador (sem executá-lo) e testes locais puros. README anterior preservado em docs/README-historico.md.
- Backend legado, testes de equipamento, resultados e backups permanecem intactos e fora deste marco. Backend precisa de revisão específica de dados locais/identificadores antes de versionamento; não foi alterado.
- .gitignore corrigido para /backups/ e para permitir somente a imagem de demonstração explicitamente selecionada. Exclusões não apagam arquivos.
- Previa Windows verificada HTTP 200 em 192.168.18.8:8766/pwa/?v=planetarium. Regra de firewall encontrada pelo nome de exibicao, limitada ao Redmi 192.168.18.16, porta 8766 e Python correto. Nenhuma regra modificada; acesso no celular ainda pendente.
- Próximo passo: validar acesso e gestos no Redmi; integrações reais permanecem fora do escopo.

---

# Estado atual — 16/11/2026: planetário navegável local

- Planetário ocupa a área da imagem, com estrelas coloridas por índice B-V, constelações, Via Láctea e objetos do catálogo. Busca local, seleção por toque, arraste de um dedo e pinça para zoom; também botões e teclado.
- Dados locais do Astroberry: 15.544 estrelas até magnitude 7, 304 estrelas nomeadas selecionáveis e os 3.309 objetos de céu profundo já existentes. Fontes, hashes e licenças em frontend/data e frontend/vendor. Nenhum catálogo consultado pela internet em execução.
- Renderização própria Canvas e projeção esférica com D3 3.5.17 local, reaproveitado do Astroberry original. O usuário autorizou instalar Stellarium/catálogos se necessário; não foi necessário instalar nesta etapa. Avaliado Stellarium Web Engine: https://github.com/Stellarium/stellarium-web-engine . Não confundir esta implementação com o Stellarium completo.
- Céu equatorial de catálogo, sem horizonte/localização/horário, precessão, planetas ou efemérides. Via Láctea é geometria ilustrativa do catálogo. Não usar para avaliar visibilidade ou segurança de apontamento real.
- Toque/busca apenas inspeciona. Selecionar associa o alvo à sessão. GoTo chama exclusivamente MockBridge e centra a vista, sem motores. Enquadrar ajusta o zoom ao campo da câmera e ativa o gesto já existente de dois dedos para rotação. Navegar retorna ao arraste/pinça. Campo permanece no centro; ajuste numérico e confirmação simulada preservados.
- Campo calculado a partir do sensor e distância focal do perfil ativo, com proporção de pixels do sensor. Mudar zoom altera seu tamanho angular aparente. A foto demo continua sem WCS e inalterada. Imagem retorna à tela de captura aprovada; iniciar captura fictícia também retorna à imagem.
- Live View real permanece planejado, sujeito às capacidades do driver/câmera e autorização específica para integração. Não foi implementada comunicação real nem um falso Live View. Preservar o planejamento e a sugestão de arquivos tipo-alvo-data.
- Testes estáticos, regressões de captura/perfis/rotação/paisagem, projeção inversa, polos/AR, alinhamento entre D3/estrelas/campo e catálogo passaram. Edge headless confirmou renderização, zoom, busca Sirius, seleção, GoTo mock, enquadramento centralizado e retorno à foto; screenshot screenshots/planetarium-qa.png. Gestos físicos/performance ainda precisam de teste no Redmi.
- Backup remoto verificado antes da edição: backups/planetario-navegavel-20261116-052356. Backup Windows de v2-review: astroberry-before-planetarium-20261116-022357-667 no TEMP; prévia preservada em astroberry-preview-before-sky-20261116-024053.
- Prévia continua no servidor Windows existente, /pwa/?v=planetarium. Sem novos servidores, firewall, serviços, configuração do sistema, backend, publicação, instalação PWA, registro de SW ou commits.
- Próximo passo: validar toque e fluidez no Redmi; depois refinar apresentação/efemérides conforme necessidade. Hardware continua isolado.


---

# Estado atual — 16/11/2026: Atlas offline simulado

- Novo Atlas na barra superior: busca por M/NGC/IC e nomes comuns, filtros por tipo, resultados, informações/AR/DEC e mapa equatorial esquemático local.
- Catálogo com 3309 objetos únicos derivados do d3-celestial já instalado, incluindo M42, Andrômeda, Carina e IC 4604/Rho Ophiuchi. Sem internet/API externa. Origem, hash e licença BSD-3-Clause preservados em frontend/data/.
- Não usamos dsos.bright.json por divergência encontrada em M4; base dsos.6.json e complemento IC 4604 de dsos.14.json foram usados sem modificar originais.
- Fluxo: Selecionar alvo > GoTo simulado > Enquadrar. Seleção independente de GoTo. MockBridge não comunica com montagem real, KStars/Ekos/INDI.
- Coordenadas são do catálogo, não leituras do equipamento; sem transformação para data atual. Mapa sem horizonte/visibilidade calculada. Foto local de demonstração permanece igual e não representa o alvo escolhido.
- Nome, ID, designação e coordenadas do alvo são associados à sessão e copiados aos metadados fictícios da captura. Captura ativa/pausada bloqueia troca de alvo/GoTo; GoTo pendente bloqueia seleção concorrente/início de captura/troca de perfil.
- Sugestão de arquivos tipo-alvo-data preservada na especificação: NÃO gerar nomes/arquivos reais nesta etapa. A implementação de nomenclatura fica para backend autorizado futuramente.
- Novos atlas.js, atlas-ui.js, data/atlas-catalog.js e documentação/licença do catálogo. Ajustados app/capture/index/CSS/SW preparado e atualizador local.
- Testes de catálogo/aliases/filtros, formatos AR/DEC, MockBridge, concorrência/falhas e alvo imutável na captura passaram, além das regressões anteriores. Novo verify-atlas.cjs.
- Backup remoto anterior verificado: backups/atlas-offline-20261116-050354. Cópia Windows preservada e atualizada na prévia existente, sem servidor novo ou firewall.
- Mantidos aro externo do play/pausa, contador do campo, gesto de dois dedos e orientação horizontal com aviso sobreposto sem rolagem.
- Tudo simulado; sem novos serviços, instalações, publicação, registro de SW ou commits. Teste manual do Atlas no Redmi ainda pendente.
- Retomar por AGENTS.md, ESPECIFICACAO.md e CONTEXTO.md. Não executar helpers históricos cegamente; novo backup antes de escrever.


---

## Sugestao futura: nomes automaticos dos arquivos de captura
- Implementar somente na etapa apropriada de backend e salvamento real; nenhuma alteracao de codigo nesta solicitacao.
- Gerar nomes conforme o tipo de quadro/sequencia (light, dark, flat, bias), nome do alvo/regiao e data da captura.
- Exemplo sugerido pelo usuario: light-rhoophiuchi-16112026.
- O alvo pode vir da regiao selecionada ou do nome usado no GoTo; permitir confirmar/corrigir o texto.
- Definir na implementacao normalizacao de nomes, data local da captura, extensao real e sufixo unico por quadro (numero/hora) para nao sobrescrever imagens de uma mesma sessao.
- Para calibracao sem alvo (dark/bias/flat), definir um nome coerente sem inventar uma regiao fotografada.
- Esta e uma ideia registrada, nao autorizacao para integrar hardware, iniciar capturas ou escrever arquivos de imagem.


---

# Estado atual — 16/11/2026: aro externo, contador do campo e dock

- Exposição colore o próprio aro cinza externo do botão play/pausa: dois círculos SVG no MESMO traçado (trilho cinza e trecho colorido), sem anel separado. Pausa congela e indica cor de alerta.
- Contador somente leitura SIM xx/yy acompanha o canto superior direito do RETÂNGULO do campo de visão, mantendo texto na horizontal durante o giro. Quantidade restante nos detalhes acessíveis e painel Câmera.
- Campo aparece centralizado ao iniciar a simulação, sem abrir painel. Imagem e gesto de dois dedos preservados.
- Botão Tela cheia integra o fluxo do dock esquerdo após Ajustes; não fica fixo sobre configurações. Dock usa rolagem interna em alturas insuficientes.
- Quadro compacto de configurações e toda sequência continuam simulados, sem KStars/INDI/Ekos ou captura real.
- Testes de lógica e geometria passaram: progresso por exposição, pausa, contagem/restantes, canto rotacionado, dock sem posicionamento absoluto, sequência, dois dedos, orientação e assets.
- Backup remoto anterior: backups/anel-campo-tela-cheia-20261116-045010. Cópias Windows e documentação preservadas.
- Nenhum backend, serviço, firewall, rede ou arquivo do Astroberry original alterado. Sem instalação, publicação, SW ou commits. Testar o uso desta revisão no Redmi.


---

# Estado atual — 16/11/2026: câmera compacta, anel e contador

O usuário preferiu a apresentação anterior compacta e pediu um quadro de configuração da câmera, progresso ao redor do disparador e contador xx/yy na imagem.
- Preview (captura única) volta a ser o modo inicial. Alternar Preview/Sequência não abre configurações automaticamente.
- Botão quadrado com engrenagem na lateral direita e ícone Câmera abrem quadro flutuante: modo, quantidade, exposição, ISO, formato FITS/RAW/JPEG e tipo Light/Dark/Flat/Bias, todos simulados.
- Não são todas as propriedades reais do driver KStars: nenhuma capacidade foi consultada nem opção enviada ao equipamento. Perfis, sensor, óptica e montagem continuam em Equipamentos.
- Ao iniciar, recolher popups para preservar a imagem. Histórico inicialmente fechado.
- Anel ao redor do disparador indica a exposição atual, reinicia em cada quadro, congela na pausa e zera parcial no cancelamento. Relógio numérico acompanha a exposição.
- Contador no canto superior direito: SIM · concluídas/total · faltam N. Mantido após concluir/cancelar até o próximo lote.
- Pausar/retomar/cancelar e preservação do histórico continuam no motor simulado local. Não gerar arquivos ou imagens, não comunicar com KStars/Ekos/INDI/câmera/montagem.
- Novos testes verify-camera-progress.cjs passaram, junto com sequência, perfis JSON, dois dedos, orientação e assets. Teste de uso no Redmi ainda pendente.
- Backup remoto verificado anterior à alteração: ~/astro-pwa/backups/camera-compacta-20261116-044057.
- Fonte Pi e cópia Windows atualizadas. Servidor temporário existente e firewall não alterados; sem instalações, publicação, registro de SW ou commits.
- Toda a sequência permanece em memória nesta aba; fechar/recarregar encerra a simulação.


---

# Estado atual — 16/11/2026: sequência de captura simulada

Implementado o fluxo aprovado: configurar exposição/quantidade, iniciar, pausar, retomar, cancelar, acompanhar progresso e histórico.
- Motor MockCaptureSequence dentro do MockBridge, separado do painel. Fechar painéis mantém o estado da rodada e seu progresso.
- Câmera abre o painel de captura. Botão circular inicia/pausa/retoma; indicador flutuante reabre o painel enquanto há sequência ativa/pausada.
- Única usa 1 imagem fictícia; Sequência usa quantidade configurada (1–999). Exposição 0,001–3600 s. Perfil e parâmetros não mudam durante rodada ativa/pausada.
- Histórico em memória limitado a 200 metadados, últimos 30 exibidos. Cancelar não apaga quadros simulados concluídos; nenhum arquivo ou imagem é produzido.
- Simulação só nesta aba; recarregar ou fechar encerra. Não há motor no Pi nem promessa de execução persistente em segundo plano.
- Novos frontend/capture-sequence.js e frontend/capture-ui.js. Alterados index.html, style.css, app.js, profiles-ui.js, sw.js e ESPECIFICACAO.md. Backend e sistema originais não alterados.
- Testes de lógica e regressão passaram: pausa parcial, retomada, cancelamento, conclusão, validação atômica, timers atrasados, histórico e isolamento. Novo verify-sequence.cjs.
- Permanecem aprovados: campo central fixo, giro com dois dedos e aviso de retrato em camada preta transparente fixa, sem rolagem. Perfis JSON e demais ferramentas preservados.
- Backup remoto anterior verificado: ~/astro-pwa/backups/sequencia-simulada-20261116-040926.
- Prévia Windows atualizada no servidor já existente em http://192.168.18.8:8766/pwa/. Nenhum novo servidor, regra de firewall, instalação ou publicação nesta etapa.
- Teste manual das novas sequências no Redmi ainda pendente. Não acionar INDI, Ekos, KStars, OnStepX, câmera real ou scripts de captura. Sem commits.
- Retomar por AGENTS.md e especificação/contexto vigentes. Não executar helpers de migração antigos cegamente; fazer novo backup antes de qualquer escrita.


---

# Ajuste atual — 16/11/2026: aviso na frente, sem rolagem

Camada preta semitransparente fixa no viewport, acima de toda a interface, sem blur. Mensagem centralizada na tela visível; documento e camada sem rolagem. CSS crítico no HTML e stylesheet versionado evitam o aviso abaixo da página com estilos antigos em cache. Sem botão de ativação. Controles continuam bloqueados em retrato.


---

# Ajuste atual — 16/11/2026: camada preta semitransparente

Em retrato, camada preta a 75% cobrindo a tela inteira, com a interface visível por trás sem desfoque. Mensagem centralizada orienta girar o celular. Sem botão ou trava de orientação. Bloqueio de comandos preservado; camada removida em paisagem.


---

# Estado atual — 16/11/2026: aviso de paisagem simplificado

O usuário pediu somente mensagem sobreposta à interface ofuscada exigindo girar o celular. Botão Ativar modo horizontal removido, sem chamadas para travar orientação ou solicitar tela cheia pelo aviso. Em paisagem, mensagem e ofuscamento somem automaticamente. Controles permanecem bloqueados em retrato. Botão habitual de tela cheia independente preservado.

Backup remoto verificado: backups/aviso-paisagem-20261116-035528. Testes de orientação, dois dedos, JSON e assets passaram. Prévia existente atualizada, sem mudanças no servidor, firewall ou hardware.


---

## Registro anterior preservado

# Estado atual — 16/11/2026: paisagem obrigatória

- A aplicação só fica operacional na horizontal; em retrato, uma tela dedicada pede para girar o celular.
- Bloqueio antes do JavaScript por CSS, complementado por inert/aria-hidden e interceptação de eventos na área da aplicação.
- Ativar modo horizontal solicita tela cheia e tenta travar landscape após toque explícito. Se o navegador recusar, orientar rotação automática do Android e giro manual; não liberar retrato.
- Não rotacionar toda a página artificialmente, não deformar imagem nem deslocar o campo central.
- Manifesto já mantinha landscape/fullscreen. Não instalar/publicar PWA nem registrar service worker.
- Arquivo novo: frontend/landscape.js. Alterados index.html, style.css, app.js, sw.js e ESPECIFICACAO.md. Atualizador local inclui o novo asset.
- Testes de lógica/DOM simulado passaram: retrato/paisagem, inert e eventos, orientação por toque, falhas do navegador, retorno a retrato e teclado. Regressões de dois dedos, perfis JSON, geometria e assets passaram.
- Novo teste local: v2-review/verify-landscape.cjs. Teste efetivo da orientação no Chrome do Redmi ainda pendente.
- Exportação/importação de perfis foi testada pelo usuário, que informou que aparentemente funcionou.
- Cópia temporária Windows atualizada no servidor existente; nenhum servidor novo nem regra de firewall criados nesta etapa.
- Último endereço usado: http://192.168.18.8:8766/pwa/. Redmi informado agora como 192.168.18.16. Usuário ajustou regra existente em terminal administrativo; acesso voltou a funcionar. Rede Martins nos dois dispositivos.
- Backup remoto verificado anterior à alteração: ~/astro-pwa/backups/paisagem-obrigatoria-20261116-034423.
- Tudo continua simulado, sem hardware, backend, Caddy, serviços, rede, install.sh ou commits.
- Retomar com AGENTS.md, ESPECIFICACAO.md e CONTEXTO.md; sempre fazer novo backup antes de editar e não executar helpers históricos cegamente.


---

## Registro anterior preservado

# Atualização do estado — 16/11/2026

## Última etapa aprovada e concluída
Exportação e importação de perfis simulados em JSON, em Ajustes > Equipamentos.
- Exportar JSON gera download dos perfis salvos/em memória, sem incluir edição não salva.
- Importar valida o arquivo inteiro (formato/versão, limite de 256 KiB, até 50 perfis no total e campos válidos).
- Importação adiciona cópias, com IDs novos e nomes diferenciados; preserva originais, perfil ativo e edição aberta. Confirmação no navegador antes de adicionar.
- Nenhum upload, conexão, ativação de equipamento, backend ou INDI/Ekos/KStars.
- Dados incompatíveis e falta de espaço no armazenamento são tratados sem apagar os anteriores; exportação continua disponível para os dados em memória.

## Arquivos
Alterados frontend/profiles.js, frontend/profiles-ui.js e ESPECIFICACAO.md. O layout, campo central e gesto com dois dedos permanecem como aprovados em 15/11.
Teste novo local: v2-review/verify-profile-json.cjs.
Backups remotos verificados em ~/astro-pwa/backups/perfis-json-20261116-031356, incluindo frontend, especificação e contexto anteriores.
Fonte principal no Pi: ~/astro-pwa/frontend/. Revisão Windows: astroberry-pwa/v2-review/pwa.
Prévia estática Windows preparada sem iniciar servidor ou alterar firewall; não publicar/instalar a PWA.

## Verificação
Passaram sintaxe JS, assets/UTF-8/IDs, exportar/importar e recarregar, nomes/IDs duplicados, lote inválido sem alterações parciais, limites, campos desconhecidos descartados, armazenamento corrompido e quota. Regressões de perfis, enquadramento e dois dedos também passaram.
Ainda não testado no Redmi: download JSON e seletor de arquivos. A aprovação visual e gestual de 15/11 permanece registrada, mas não substitui este teste novo.

## Retomada
Não iniciar servidor automaticamente: precisa de autorização. Conferir IP atual antes de reabrir a prévia no Windows. A regra de firewall temporária anterior pode continuar existente; nenhuma regra foi alterada nesta etapa.
Continuam valendo: simulação local, sem CDN, /api ou /ws globais, sem registro de service worker e sem mudanças no Pi original. Não executar helpers antigos cegamente; fazer novos backups antes de escrever. Não foi feito commit.
Próxima etapa sugerida: autorizar a prévia temporária e validar exportação/importação pelo Chrome do Redmi.


---

## Registro anterior preservado

# Astroberry PWA — estado salvo em 15/11/2026

## Ponto de parada aprovado
O usuário aprovou o visual e o gesto no Redmi Note 12S em paisagem ("tá perfeito agora").
- Interface v2 inspirada na organização ASIAIR e identidade Astroberry: preto/grafite, destaques verdes, SEM tema vermelho.
- Imagem local proporcional e sem recorte; ferramentas flutuantes recolhíveis, captura à direita e histograma ilustrativo.
- Campo de visão com borda uniforme, sem botão/alça de giro, sempre no centro exato da imagem (50%/50%), independentemente dos painéis.
- Rotação com DOIS dedos; um dedo não gira. Pinça não redimensiona, arrasto não desloca o centro. Ajuste numérico fino permanece.
- Ângulo desejado separado do informado SIMULADO; Confirmar altera apenas o MockBridge; Cancelar restaura o último confirmado.
- Câmera: somente dados e controles da câmera. Configuração geral em Ajustes > Equipamentos.
- Perfis DSLR/mirrorless ou câmera dedicada, sensor, resolução, focal, montagem, foco e rotador. Canon EOS 500D é apenas exemplo inicial.
- Perfis salvos somente no localStorage do navegador/origem, chave astroberry.pwa.simulated-profiles.v1; NÃO são perfis INDI/Ekos. Guia anônima pode descartá-los ao fechar.
- Campo angular calculado a partir do sensor/focal configurados. Retângulo ilustrativo; foto sem calibração WCS.
- Nenhuma integração com equipamento real. Sem refrigeração, binning configurável ou câmera guia.

## Arquivos e cópias
- Fonte principal no Pi: ~/astro-pwa/frontend/.
- Documentação vigente: ~/astro-pwa/ESPECIFICACAO.md e este CONTEXTO.md.
- Scripts frontend: framing.js (geometria e dois dedos), profiles.js (dados locais), app.js (UI/MockBridge), profiles-ui.js (Câmera e Equipamentos).
- Revisão Windows preservada fora da pasta temporária: C:\Users\Samu\Desktop\Meus-Projetos\astroberry-pwa\v2-review\pwa.
- Cópia temporária usada no teste: C:\Users\Samu\AppData\Local\Temp\astroberry-preview-20261115-023429\pwa.
- Atualizador local: astroberry-pwa/v2-review/Atualizar-Preview.ps1. Política Windows bloqueia execução direta de .ps1; não mudar a política para contornar. Preferir cópia explícita Python com backup verificado.
- Helpers de preparação/sincronização em v2-review são registros da sessão, NÃO devem ser executados cegamente: alguns são migrações de uso único ou referenciam backups antigos. Sempre inspecionar e fazer novo backup antes de escrever.
- Backups preservados em ~/astro-pwa/backups/. Último anterior à edição de gesto: gesto-dois-dedos-20261115-064800.
- Cópias anteriores Windows e snapshots de revisão preservados no TEMP, sem remoção.
- O backend existente NÃO foi alterado nem iniciado nesta sessão; install.sh já tinha alterações anteriores e foi preservado.

## Verificação concluída
- Sintaxe JavaScript, assets locais, IDs, ícones, ordem dos scripts e isolamento de rede.
- Testes locais verify-v2.cjs, verify-profiles.cjs, verify-two-fingers.cjs e verify-assets.py passaram.
- Cobertura: geometria/FOV; confirmar/cancelar/falhas; dados de perfis inválidos e armazenamento bloqueado/corrompido; dois dedos, dedo único, terceiro contato, retomada, pinça, translação e passagem por 180 graus.
- Prévia retornou HTTP 200 antes do encerramento e foi aprovada pelo usuário no aparelho.

## Encerramento e retomada
- Servidor HTTP temporário Windows ENCERRADO ao fim da sessão; porta 8766 confirmada sem listener.
- Endereço usado: http://192.168.18.8:8766/pwa/; Redmi informado como 192.168.18.7.
- A regra de firewall temporária Astroberry-Preview-8766-Redmi pode continuar existente: o usuário a criou em terminal administrativo. Não foi removida nem alterada nesta etapa; consultas/mutações de regras exigiram privilégios indisponíveis ao agente.
- Não iniciar a prévia automaticamente na próxima sessão. Conferir IPs atuais e pedir autorização para iniciar servidor ou alterar firewall.
- Não foi feito commit; os arquivos existentes não rastreados e todas as alterações anteriores continuam preservados.
- Nenhuma próxima implementação foi aprovada. Retomar lendo AGENTS.md local, ESPECIFICACAO.md e este registro; resumir o estado e combinar a próxima etapa.

## Restrições que permanecem
- Exclusivamente simulação local. Não comunicar com INDI, Ekos, KStars, Canon, montagem ou OnStepX.
- Não executar install.sh, scripts de captura ou testes de hardware.
- Não alterar Caddy, serviços, rede, hotspot, sistema Astroberry original ou backend sem nova autorização.
- Não publicar nem instalar PWA. Service worker preparado SOMENTE para /pwa/, sem registro automático nem limpeza de caches de terceiros.
- Sem CDN; nenhum recurso externo; sem /api e /ws globais.
- Preservar todos os backups, testes, resultados e não rastreados. Fazer backup datado verificado antes de editar.
- O perfil INDI chamado Simulators contém equipamento REAL: não usá-lo como backend de simulação.
- status.sh consulta /health, mas o backend define /healthz: seu diagnóstico não basta para concluir que backend está parado.
- As instruções e receitas antigas abaixo são HISTÓRICAS. Não executar seus comandos de instalação, início de INDI/KStars ou commits como parte da retomada. O escopo atual é frontend simulado e sem tema vermelho.


---

## Hist?rico anterior a esta sess?o (refer?ncia, n?o executar automaticamente)

# CONTEXTO.md — Memória do Projeto Astroberry PWA

> **Como usar:** a cada nova sessão, leia este arquivo primeiro, rode `./status.sh`, resuma em poucas linhas onde paramos e proponha o próximo passo antes de agir. Atualize este arquivo ao fim de cada etapa e faça commit.

---

## 1. Objetivo e Escopo
Estender a **interface web atual do Astroberry** (a página em `astroberry.local`, servida por Caddy → Flask Astroberry Manager na porta 8080) com recursos de controle estilo ASIAIR/StellarMate:
- PWA instalável, mobile-first, modo noturno vermelho
- **100% local/offline** (campo sem internet)
- Mesma visual e disposição do Astroberry atual
- Sem mexer nos arquivos originais do `astroberry-server-wui` (atualizações `apt` não apagam nada)
- noVNC continua existindo para acesso esporádico ao desktop

**Recursos desejados (ordem de prioridade ajustada):**
1. Preview ao vivo (loop captura simulador/Canon, auto-stretch, JPEG leve no celular)
2. Captura e montagem (exposição, ISO/ganho, binning, goto, sincronizar, parar/estacionar)
3. Planetário offline (estilo Stellarium) com toque no objeto, Goto / Goto+Center, FOV do equipamento desenhado
4. Assistente de foco manual com HFR ao vivo (sem focalizador confirmado)
5. Sequências (plano alvo/filtros/exposição/qtd/dither/autofoco a cada N/meridian flip), rodando no Pi, sobrevivendo a queda de Wi-Fi
6. Mosaico (painéis a partir de FOV, overlap, rotação, ajustados no planetário)

Também desejável: guiagem (PHD2) e plate solving (ASTAP/astrometry.net) integrados.

---

## 2. Equipamento Real
| Componente | Driver INDI | Status |
|------------|-------------|--------|
| Montagem OnStepX | `indi_lx200_OnStep` (LX200 OnStep) | Perfil **Simulators** (nome enganoso — contém equipamento real) |
| Câmera Canon DSLR | `indi_canon_ccd` (gphoto) | Mesmo perfil |
| GPS | `indi_gpsd` | Mesmo perfil |
| SkySafari | `indi_skysafari` | Mesmo perfil |
| Roda de filtros | — | **Não tem** |
| Focalizador | `indi_lx200_OnStep` pode expor? | **A confirmar com equipamento ligado** |
| Guia / autoguia | PHD2 instalado | **A confirmar** |

> **Perfis INDI:** `Simulators` (id=1, autostart=1, autoconnect=1) já contém os 4 drivers acima. `OnstepX` (id=3) é perfil alternativo vazio.

---

## 3. Decisões Tomadas e Motivo
| Decisão | Motivo |
|---------|--------|
| **Caddy no lugar de Nginx** | Astroberry Server usa Caddy (portas 80/443, `tls internal`). Não mexer no Caddyfile original — criar drop-in em `/etc/caddy/`. |
| **Certificado Caddy interno + IP 10.42.0.1** | Service Worker/PWA exige HTTPS. Caddy gera cert auto-assinado para `astroberry.local`. Adicionar `10.42.0.1` nos SANs. Guiar instalação da CA raiz no celular. |
| **Pasta FITS configurável na PWA** | Ekos salva em `~/Pictures/` ou configurável. Ler do Ekos (`kwriteconfig5`) ou permitir override. |
| **Senha do hotspot fora do repo** | Segurança — não comitar segredos. |
| **Setup versionado em `~/astro-pwa/setup.sh`** | Reprodutibilidade: tudo que instalar/configurar fica scriptado, commit a cada etapa. |
| **kstars-ekos.service como user service + loginctl enable-linger** | KStars+Ekos headless precisa D-Bus de sessão. `Xvfb` + `dbus-run-session` ou `loginctl enable-linger astroberry`. |
| **Aproveitar Astroberry Manager + d3-celestial** | Já tem Flask + Socket.IO + PyIndi + d3-celestial (dados locais até mag 14). Não reescrever — estender. |

---

## 4. Arquitetura Atual
| Serviço | Porta | Descrição |
|---------|-------|-----------|
| **Caddy** | 80, 443 | Reverse proxy, TLS interno, rotas: `/api*`→8624, `/websockify*`→8070, `/*`→8080 |
| **astroberry-manager** (Flask) | 8080 | UI principal, templates em `/usr/lib/python3.13/dist-packages/astroberry_manager/templates/`, assets em `assets/`, Socket.IO em `/socket.io/` |
| **astroberry-indiwebmanager** (FastAPI) | 8624 | API INDI: `/api/server/start/{profile}`, `/api/server/status`, `/api/drivers`, `/api/profiles`, `/api/devices` |
| **astroberry-websockify** | 8070 | noVNC WebSocket proxy |
| **KStars/Ekos** | — | Roda headless com `xvfb-run`, D-Bus `org.kde.kstars` no session bus. Objetos: `/KStars/Ekos`, `/KStars/Ekos/Scheduler`, `/KStars/INDI`, `/KStars/INDI/GenericDevice/N` |
| **INDI Server** | 7624 | Iniciado pelo indi-web-manager com drivers do perfil ativo |

**Caminhos importantes:**
- Templates: `/usr/lib/python3.13/dist-packages/astroberry_manager/templates/`
- Assets (JS/CSS): `/usr/lib/python3.13/dist-packages/astroberry_manager/assets/`
- d3-celestial data: `/usr/lib/python3.13/dist-packages/astroberry_manager/assets/js/d3-celestial/data/` (estrelas até mag 14, DSOs, constelações — **100% local**)
- equipment.py: `/usr/lib/python3.13/dist-packages/astroberry_manager/equipment.py` (PyIndi → Socket.IO bridge)
- Caddyfile: `/etc/caddy/Caddyfile.astroberry` (symlink em `/etc/caddy/Caddyfile`)
- Perfis INDI: `/home/astroberry/.indi/profiles.db` (SQLite: tabela `profile` e `driver`)

---

## 5. Estado Atual
| Item | Status |
|------|--------|
| **Fase 1 Investigação** | ✅ Concluída — relatório em `~/astro-pwa/relatorio-fase1.md` |
| **qdbus-qt6 instalado** | ✅ Permite introspecção D-Bus Ekos |
| **Perfil Simulators ativo** | ✅ Drivers: GPSD, SkySafari, Canon DSLR, LX200 OnStep |
| **KStars/Ekos headless** | ✅ Sobe com `xvfb-run -a kstars`, registra `org.kde.kstars` no session bus |
| **D-Bus Ekos introspectado** | ✅ `/KStars/Ekos` (start/stop/setProfile/connectDevices), `/KStars/Ekos/Scheduler` (loadScheduler/setSequence/start/stop), `/KStars/INDI` (get/setNumber/Switch/Text/BLOB), dispositivos INDI em `/KStars/INDI/GenericDevice/N` |
| **Módulos Ekos (Mount/Capture/Focus/Guide/Align)** | ⚠️ **Não são objetos D-Bus separados** — controle fino via `/KStars/INDI` (propriedades INDI brutas) |
| **ASTAP / astrometry.net** | ⚠️ Binários instalados, **índices/bancos NÃO instalados** (precisam download/criação) |
| **PWA / setup.sh / CONTEXTO.md** | 🔄 **Em criação agora** |
| **Backup do Pi** | ⏸️ Pulado a pedido (reconfigurável do zero) |

**Próximo passo exato:** Criar `setup.sh` versionado, criar `status.sh`, atualizar relatório com seções "Pendências com equipamento real" e "Suposições", commit inicial.

---

## 6. Pendências com Equipamento Real (testes adiados)
| # | Teste | O que decide | Suposição atual |
|---|-------|--------------|-----------------|
| 1 | Canon via gphoto: modelo detectado, formatos (RAW/CR2/JPEG/FITS), modo bulb, tempo real ciclo captura+download | Formato de saída do preview, se precisa conversão, latência | **Suposição:** driver entrega FITS ou RAW convertido; bulb funciona; ciclo ~2-5s |
| 2 | LX200 OnStep: expõe focalizador? Quais propriedades INDI? | Se autofoco/assistente de foco é viável | **Suposição:** não expõe focalizador → assistente manual HFR |
| 3 | LX200 OnStep: meridian flip, limites (az/alt/ha), park/unpark | Sequências e goto seguros | **Suposição:** propriedades padrão LX200 (`TELESCOPE_MERIDIAN_FLIP`, `TELESCOPE_LIMITS`) |
| 4 | Focalizador dedicado (se houver) | Autofoco real vs manual | **Suposição:** não há focalizador dedicado |
| 5 | Guia (PHD2 + guider) | Sequências com dither/autoguia | **Suposição:** não no escopo inicial |
| 6 | Plate solving real (ASTAP/astrometry.net com índices) | Goto+Center, sincronização precisa | **Suposição:** índices baixados depois; usar simulador por enquanto |

> **Regra:** camada de hardware isolada em módulo `hardware/` na PWA — trocar backend Canon/OnStep não refatora resto.

---

## 7. Como Retomar Após Reinício do Pi
```bash
# 1. Subir perfil INDI (Simulators = equipamento real)
curl -X POST http://localhost:8624/api/server/start/Simulators

# 2. Subir KStars/Ekos headless (user service ou manual)
loginctl enable-linger astroberry  # uma vez só
systemctl --user start kstars-ekos.service  # ou manual:
# cd /home/astroberry && xvfb-run -a kstars &

# 3. Verificar D-Bus
qdbus6 --session org.kde.kstars /KStars/Ekos

# 4. Verificar serviços
systemctl status astroberry-indiwebmanager astroberry-manager astroberry-websockify caddy

# 5. PWA (quando existir)
systemctl --user status astro-pwa-backend  # FastAPI :8765
```

---

## 8. Regras e Armadilhas Encontradas
- **Não mexer em `/usr/lib/python3.13/dist-packages/astroberry_manager/`** — updates `apt` apagam. PWA em `~/astro-pwa/`, rota extra no Caddy.
- **D-Bus Ekos só vive com KStars rodando** — precisa service persistente.
- **Módulos Ekos não tem D-Bus próprio** — controle via propriedades INDI brutas (`/KStars/INDI` get/setNumber/Switch/Text/BLOB).
- **Perfil "Simulators" contém equipamento real** — nome enganoso.
- **ASTAP/astrometry.net sem índices** — precisam `apt install astrometry-data-tycho2` etc. ou download manual.
- **Caddy `tls internal`** — cert auto-assinado; celular precisa confiar na CA raiz do Caddy (exportar `~/.local/share/caddy/pki/authorities/local/root.crt`).
- **Service Worker/PWA exige HTTPS** — `astroberry.local` + `10.42.0.1` nos SANs do cert.
- **Wi-Fi hotspot = 10.42.0.1/24** — IP fixo do Pi no modo AP.
- **FITS folder** — ler do Ekos (`kwriteconfig5 --file ekosrc --group Capture --key saveDir`) ou default `~/Pictures/`.
- **Simulador INDI** — útil para dev sem equipamento; perfil já existe.

---

*Última atualização: 2026-10-26 — fim da Fase 1 investigação, início setup versionado*


## Refinamento aprovado em 18/11/2026 — bateria discreta
- Remover a bateria da barra superior e integrar icone, porcentagem e SIM na faixa de metadados inferior existente, junto da origem da imagem. Sem nova barra de navegacao; indicador compacto e acionavel para abrir a demonstracao.
- Preservar carga desconhecida sem sensor, atualizacao por MockBridge e cores graduais. Nenhuma leitura real de bateria/celular.
- Corrigir captura de eventos do botao dentro da faixa de metadados, que originalmente nao recebia eventos. Validar posicao, hit-testing e demais gestos no navegador.


## Rotacao de campo limitada - 24/11/2026
- Enquadramento: ajuste continuo de -90 a +90 graus (180 graus totais), precisao de 0,1 grau e atalhos -90/0/+90.
- Gestos respeitam os limites e permitem inverter imediatamente, sem dar a volta, inclusive ao posicionar o campo no planetario.
- Angulos desejado e confirmado separados, com sinal. Confirmacao exclusivamente MockBridge; nenhum limite de motor configurado ou comando fisico enviado.
- Mosaico conserva rotacao independente de 360 graus.
- Backup: backups/rotation-180-20261124-032904.
- Testes: verify-v2, verify-two-fingers, verify-mosaic, verify-assets e sintaxe JS. Edge/CDP touch: limite +90, reversao +85, atalho -90, confirmacao negativa e cancelar; sem erros JS. Teste fisico no Redmi pendente.
- Interface: http://192.168.18.18/pwa/?v=rotation-180


## Estrutura expansivel das capturas - 24/11/2026
- Usuario pediu abrir a estrutura de pastas para visualizar arquivos. Adicionada arvore de diretorios expansivel, com carregamento sob demanda, mantendo lista de arquivos da pasta selecionada. Toque no arquivo abre nome/caminho/tamanho/data; download agora exige o botao Baixar arquivo original. ZIP e selecionados preservados.
- Somente frontend; mesmo escopo readonly de capturas, sem pastas ficticias em producao, backend/rede/servicos/camera alterados. Sem arquivos reais, mostra que ainda nao ha pasta criada.
- Backup verificado Pi: backups/files-tree-20261124-093557. Teste verify-files-tree-browser.cjs com respostas interceptadas validou arvore alvo/tipo/arquivo, detalhes sem download automatico, cache de leituras e planetario preservado. Sintaxe/assets/publicacao e diff validados; hardware nao utilizado.
- Link /pwa/?v=files-tree . Preview visual de FITS/RAW continua etapa separada; esta entrega mostra estrutura/lista/detalhes e permite baixar o original.


## Camera e alinhamento polar manual - 24/11/2026
- Camera: preview real dos arquivos confirmados da sessao, FITS/RAW/JPEG, histograma do preview e auto-stretch sem alterar originais; opcao de acompanhar novas fotos, home Stellarium preservada. Arquivos abre preview e permite selecionar FITS para alinhamento. Ganho/offset opcionais derivados de propriedades gravaveis do driver; entram na ESQ ao capturar, campos vazios preservam driver.
- Alinh. polar: assistente proprio de tres imagens resolvidas por solve-field offline, mesma geometria de eixo do KStars para hemisferios norte/sul. Rotacao de AR MANUAL entre medidas e ajustes de altitude/azimute MANUAIS. KStars 3.8.2 nao exporta PAH start/refresh/stop por D-Bus; nao afirmar que isto controla o PAH nativo. Sem movimentos de montagem, GoTo, GUI automatizada ou refresh continuo; repetir tres medidas apos ajuste. Fonte em docs/ALINHAMENTO-POLAR.md.
- Localizacao manual real e horario UTC do Pi sao obrigatorios; GPSd pendente. FITS DATE-OBS UTC, meio de exposicao, tres horarios crescentes em ate30min, rejeicao de geometria degenerada/eixo muito distante. Resultado experimental, sem certificado de precisao; IERS local antigo pode afetar precisao e nao baixa atualizacoes automaticamente.
- Indices somente Pi: run/astrometry, indices4208..4219 mais4119 demonstrativo, ~153.12MiB, hashes/origens/creditos registrados; campos amplos (~>=1grau), escalas menores pendentes. Receita tools/fetch-polar-indexes.py. Sem dados volumosos no Windows/Git, sem /etc/pacotes/rede/Caddy originais alterados.
- Capturar medida real e acao explicita camera-only, Light/FITS/quantidade1, fila/habilitacao existentes e LiveView parado. Restaura ajustes anteriores da sessao. Camera precisa estar previamente conectada no Ekos; criar/conectar perfil integralmente na PWA ainda pendente. Cancelar solucao nao envia comandos a camera/montagem. Interromper captura usa abort da fila propria.
- Backup verificado somente Pi: backups/camera-preview-polar-20261124-225346. Preservados backups/arquivos nao rastreados e originais. Ponte do proprio projeto pode ser recarregada somente com camera desarmada, run ausente e Live View nao pertencente; nunca reiniciar durante capturas/stream.
- Testes fixtures camera/live/arquivos/HTTP/CSRF/ganho/ESQ/Bayer e geometria polar passaram, navegador mobile interceptado validou preview/retorno ceu/3 medidas sem hardware. Solver real resolveu APOD4 oficial em16.9s, UTC sintetico somente QA; demo Via Lactea nao resolveu em71.6s. Nenhuma captura fisica, streaming ou movimento executados; validacao presencial camera/Redmi/polar ainda pendente.
- Acesso pelo Pi /pwa/?v=camera-polar. Ler docs/ALINHAMENTO-POLAR.md e CAMERA-EKOS.md antes de continuar. Proximo: validacao presencial da camera e polar, perfis/conexao pela PWA, indices estreitos e GPSd; montagem/Bluetooth continuam etapa separada e nao devem ser acionados automaticamente.


## Plate Solve real e base de centralizacao - 25/11/2026 UTC
- Usuario aprovou continuar: priorizar GoTo com plate solving; modelo de apontamento multiponto fica depois. Entrega desta etapa e resolver FITS salvo e medir erro ate alvo; NAO implementa ainda movimento/ciclo automatico de GoTo ou sync. Botoes GoTo existentes seguem MockBridge.
- Botao Plate Solve habilitado no planetario, Arquivos ganha Plate Solve e painel permite usar ultimo FITS confirmado da sessao. Resolve pixels offline, mostra centroICRS/UTC, campo/escala/orientacao+YFITS, separacao ao alvo, vetor celeste leste/norte, tolerancia e diagrama. Centrar vista so move planetario; Ver imagem usa preview existente.
- Alvo e tolerancia congelados no inicio da tarefa. J2000(FK5) convertido a ICRS antes de comparar; EOD recusado, AR em graus no contrato. Resultado vale SOMENTE para arquivo, nunca posicao atual da montagem nem certificado polar. Sem mudanca automatica de alvo/rotador/telemetria.
- Nova plate_alignment.py e alignment-ui.js; rotas isoladas /pwa/bridge/alignment GET e POSTsolve/cancel com origem/CSRF/idempotencia. Sem captura ou comandos de montagem. Solver compartilhado com polar, trava unica de concorrencia, resultados separados e cancelamento somente do subprocesso proprio. Mesmos indices amplos/limites; indices estreitos e teste fisico pendentes.
- Backup verificado somente Pi: backups/plate-solve-20261125-023943, incluindo registros locais Windows. Nenhum backup/catalogo grande novo Windows. Sem alteracoes Caddy/rede/servicos originais, pacotes, Bluetooth, drivers, install.sh ou SW. Ponte propria recarregada somente com camera desarmada/run ausente/live nao pertencente e polar sem tarefa.
- Testes fixtures geometria/RA0/polos/J2000-ICRS/CSRF/cancelamento/trava passaram; regressao polar/preview/HTTP/assets passou. Browser mobile interceptado confirmou painel no ceu, escolhaFITS, comparacao/tolerancia/diagrama, vista virtual e cancelamento. APOD4 oficial de QA resolveu em4.2s com dica34graus, erro17.09arcsec ante referencia; UTC sintetico, nao captura real. Nenhum comando fisico executado.
- Ler docs/PLATE-SOLVE-E-CENTRALIZACAO.md. Link /pwa/?v=plate-solve. Proximo: validacao presencial camera/solver, montagem OnStepX por Ekos/INDI com estados/limites/parada, depois ciclo GoTo/resolver/corrigir. Modelagem multiponto posterior. Nao confundir atual entrega de medicao com centralizacao automatica ja funcional.


## Capturar e resolver no Pi; limpeza autorizada - 25/11/2026
- Usuario autorizou seguir implementacoes e apagar backups/dados desnecessarios do projeto no Pi. Esta autorizacao substitui a preservacao irrestrita anterior APENAS para copias redundantes verificadas; preservar capturas, configuracoes unicas, resultados e dados ativos. Sem limpeza automatica/agendada.
- Plate Solve agora tem Capturar e resolver REAL: backend reserva solver, pede um Light/FITS quantidade1 pelo adaptador camera-only existente, espera arquivo confirmado do lote aceito e resolve/compara. Mantem settings da sessao sem mutar. Acao explicita exige modo real/camera habilitada, Ekos conectado e LiveView parado; nao inicia perfis/drivers.
- Operacao continua no Pi se celular desconectar/fechar; reabrir mostra estado. NAO sobrevive reboot/reinicio da ponte. Cancelar opera somente sobre lote proprio ou subprocesso proprio; mudanca da fila/proprietario bloqueia interferencia. Parada/estado incertos exigem conferir Ekos, sem repeticao automatica. GoTo/sync/montagem seguem ainda sem comandos reais nesta entrega.
- Corrigido bug: variaveis de limites de ganho/offset sobrescreviam os limites de exposicao em capabilities(). Agora separados e com regressao especifica.
- Backup datado/verificado Pi: backups/capture-solve-20261125-025401, inclusive notas locais Windows. Somente ponte propria recarregada com camera desarmada/run ausente/live nao pertencente e sem solver ativo. Caddy/rede/servicos originais/Bluetooth/driver/install.sh/SW preservados.
- Limpeza realizada apos HEAD/GitHub confirmados:56038 arquivos,2194.41MiB logicos (91.36MiB backups com bytes recuperaveis em Git HEAD;2103.06MiB staging Gaia/DSS identicos porSHA256 aos publicados). Espaco livre aumentou2.25GiB, agora ~40GiB. Backups273->176MiB; tres recentes completos, arquivo historico Windows e dados unicos preservados. Cache fonte original preservado; dados publicados nao apagados.
- Relatorio privado run/maintenance/cleanup-20261125-025710.json registra hashes/caminhos/blobGit/liveCopy. Auditoria confirmou todos blobs apagados alcancaveis no HEAD publicado, zero excecoes. Receita tools/prune-project-storage.py readonly porpadrao; --apply so exclui arquivos redundantes verificados, sem rm recursivo. Ler docs/LIMPEZA-PI.md.
- Testes sem hardware: fluxo Light/FITS, espera arquivo, cancelamento loteproprio, substituicao fila, idempotencia, reserva solver; capabilities exposicao independente; regressao polar/plate/camera/HTTP; navegador comandos interceptados confirma botao condicionado e settingspreservados, camera/live regressao passou. Nenhuma captura fisica/movimento/stream executados.
- Ler docs/PLATE-SOLVE-E-CENTRALIZACAO.md. Link /pwa/?v=capture-solve. Pendencias: teste presencial camera/formatos/solver, perfis Ekos pela PWA, montagem OnStepX Bluetooth validada, GoTo corretivo e refresh visual polar; nada disso deve ser declarado ja validado fisicamente.


## Montagem, GoTo corretivo e refresh polar - 25/11/2026
- Usuario autorizou iniciar montagem e concluir funcionalidades de GoTo/polar, continuando camera. Esta autorizacao substitui a restricao historica de montagem exclusivamente MockBridge para os comandos REAIS escolhidos explicitamente na nova interface. Desenvolver/testar com fixtures; nao movimentar/capturar equipamentos como teste sem etapa presencial. Montagem liga via Bluetooth administrado pelo driver INDI existente, sem pareamento/varredura/rfcomm/WebBluetooth automaticos.
- Novos mount_control.py/operation_gate.py e mount-ui.js: leitura nativa e habilitacao explicita, limites de altitude aplicados somente por botao, GoTo nativo slew EOD, abort proprio, Park/Unpark pela configuracao existente. Nome/owner unico, introspeccao e metodos fixos, CSRF/idempotencia antes de chamada fisica. Resposta incerta nao repetida. Armar/abrir/selecionar alvo nao move. Voltar simulacao separado. Setas mock ficam desativadas no modo real.
- Camera aceita montagem reconhecida/habilitada no mesmo owner KStars, mantendo recusa de outros dispositivos independentes. Captura/live bloqueados em movimento/estacionamento/estado incerto; snapshot inclui queueState nativo para bloquear GoTo com captura externa ativa. Trava compartilhada coordena camera/mount/polar/GoTo, sem acesso a portas Bluetooth direto. Ainda exige perfis/drivers previamente conectados no Ekos.
- Plate Solve inclui GoTo e centralizar REAL: alvo/observador/settings congelados, limites ativos, movimento/estabilizacao, Light/FITS e solver, correcao diferencial esferica sem Sync/modelo multiponto. Ate3 tentativas UI/max5 API, erro>5graus e alvo>80grausDEC recusados para centralizacao. TETE/EOD com ARhoras pro nativeMount; comparacao ICRS e transformacao J2000/FK5. Ultima medicao preservada se nao convergir. Sem reiniciar ponte durante operacao; continua no Pi se perder WiFi, sem persistencia apos reboot.
- GoTo requer ALTentre15e85graus tambem dentro dos limites Ekos e HA+-5h; verifica localizacao/hora contra telemetria nativa. GPSd ainda pendente. Nao e verificacao de obstaculos/cabos/colisoes/caminho; nao usar controlador externo simultaneo. Meridian flip/comportamento do driver exigem teste real. Limites escritos somente por acao explicita via propertiesSetfixo; Caddy/rede/servicos originais intactos.
- Polar: tres imagens iniciais ainda exigem giro MANUAL de AR20-30graus. Capturar e medir agora e operacao no backend, sem mutar settings da sessao. Apos3, refresh por novas imagens com orientacao WCS recupera estimativa do eixo ajustado; considera tracking sideral ou parado declarado, conferindo observado se montagem habilitada. Referencia15min; manter AR/DEC/camera/tracking fixos e ajustar somente parafusos. Repetir3medidas para confirmarprecisao.
- Overlay polar mostra centro e destino estimado verde sobre preview preservando proporcao, com erro/UTC; nao e estrela rastreada nem PAH nativo. Opcao explicita de fotos repetidas enquantopagina visivel/conectada, para comerro/perdaresposta/segundoplano/stop; frame ja iniciado podeconcluir. TodosFITS preservados. Nenhum giroautomaticoRA/servo/rotador/focoreal implementado; permanecem fora destaentrega.
- Backup verificado Pi: backups/mount-goto-polar-20261125-031023, incluindo testes/docs adicionais e notas locais Windows. Nenhum backup novo Windows, pacote, install.sh ou SW. Somente ponte propria recarregada inativa; nunca reiniciar se camera armada/run/live/solver/GoTo/park ativos. Nao repetir limpeza automaticamente; anterior liberou2.25GiB.
- Testes sem hardware passaram: geometria polar N/S comtrackingon/off e pixels corrigidos, GoTo convergente/limite/cancelamento, nativeowner/park/limites/hora, comandosincertos semrepeticao, trava, ssvDBus, camera/live/arquivos/HTTP/assets. Browser mobile interceptado validou habilitacao mount+camera, limites/GoTo, centralizacao, refresh/overlay/fotosrepetidas/stop. Nao declarar validacao fisica ou equivalencia completa PAH desktop.
- Ler docs/INTEGRACAO-MONTAGEM-GOTO-POLAR.md e docs/CAMERA-EKOS.md. Link /pwa/?v=mount-polar. Proximo: validacao presencial guiada camera/montagem/solver/polar, transporteBluetooth real, perfilEkos/localizacao/hora; modelosmultiponto, criacao deperfis e integracoes focador/rotador/GPSd ainda futuras.


## Operacao real sem fallback e conexao Ekos - 25/11/2026
- Usuario confirmou NENHUM equipamento conectado. Nenhuma captura, movimento, streaming, inicio de perfil/driver ou desconexao fisica foi executado nos testes. Fixtures nao certificam hardware.
- Producao usa HardwareBridge e adaptadores nativos camera/montagem; MockBridge, sequencia ficticia e bateria-demo fora dos scripts carregados. Sem equipamento: comandos indisponiveis, bateria --%, angulo informado desconhecido. Foco/autofocus/rotador/setas sem integracao ficam indisponiveis. Campo/mosaico continuam planejamento optico, sem leitura fisica inventada.
- Icone de conexao abre perfis NATIVOS EXISTENTES do KStars, SQLite somente leitura. Novo ekos_session.py + ekos-session-ui.js: start/setProfile/connectDevices fixos, habilitacao explicita e espera limitada, origem/CSRF/idempotencia e trava de operacao. Perfis com simuladores (inclusive nome disfarcado), scripts ou drivers remotos bloqueados; contrato nativo verificado. Criar/editar perfil nativo ainda depende KStars, nao escrever no banco ativo.
- OnstepX tem GPSD/SkySafari/Canon DSLR/LX200 OnStep reais. Teste Canon contem simuladores e e bloqueado. Camera/montagem rejeitam nome/DRIVER_EXEC simulador e SIMULATION.ENABLE ativo. GPSD/SkySafari aceitos somente pelos executaveis conhecidos, sem comandos da PWA. INDI agregado parcial exige validacao de cada dispositivo; nao afirmar tudo conectado.
- Servidor INDI existente ocupa7624 com drivers reais, embora Manager informe nome Simulators. Nao parar automaticamente nem presumir que nome indica drivers. PWA bloqueia outro servidor e oferece link Web Manager8624 para usuario conferir. Nenhuma alteracao INDI original.
- Encerrar somente sessao propria da ponte atual, camera/montagem desabilitadas, fila inativa e montagem estacionada/estado verificavel. Cancelar espera nao encerra drivers. Propriedade em memoria, nao assumir sessao apos restart. Abrir/navegar somenteGET; zero POST automatico verificado em browser.
- Backup Pi verificado: backups/real-only-session-20261126-021426 (UTC), incluindo arquivos adicionais/testes/notas locais. Ponte propria recarregada apos camera/montagem desarmadas, run ausente/live nao pertencente e solvers inativos. Sem pacotes, Caddy, rede, servicos originais, pareamento Bluetooth, install.sh ou SW. Sem nova limpeza de backups.
- Passaram: syntax JS proprio, assets, session/perfis/simuladores/idempotencia/conflito, camera ESQ/capacidades, LiveView/arquivos, mount/GoTo/polar com fixtures, HTTP camera/session/CSRF; browser real-only (zeroPOST, estados desconhecidos, conflito/perfis bloqueados) e native-workflows com todos comandos interceptados. IERS local antigo permanece limitacao astrometrica.
- Ler docs/OPERACAO-REAL-E-CONEXAO.md. Acesso /pwa/?v=real-only. Pendencias: validar fisicamente camera/LiveView, Bluetooth/montagem/limites/GoTo, polar no ceu; perfis nativos completos sem VNC, GPSd/foco/rotador. Nao declarar100% operacional sem testes presenciais.


## Primeiro teste fisico da camera - 26/11/2026
- Usuario conectou Canon EOS500D SEM CARTAO e autorizou somente captura salvando no Pi. Foco controlado por OnStep, eletronica da lente danificada: NENHUM teste/comando de foco, montagem, rotador ou LiveView nesta etapa.
- USB04a9:31cf reconhecido. Gphoto2 existente leu Capture Target=Internal RAM, RAW, ISO1600, shutterBulb. Teste USB direto de0.5s funcionou (exit0), download e remocao somente da copia temporaria RAM; nada solicitado ao cartao. Shutter restaurado a Bulb (exit0).
- RAW preservado: ~/Astroberry-Capturas/teste-camera_26112026/light/usb-083659/light-teste-camera-26112026-0001.cr2,21021851bytes,SHA256 5d043ca82115e9b0c9cc6ba6c17e7aa645999cc47b5b23314624aec6646571a6. Rawpy validou pixels4770x3178 (areaRAW4832x3204). API PWA files/image-info decodificou CR2 e geroupreview1600x1066/histograma. Arquivo acessivel em Arquivos na PWA.
- Teste seguinte Bulb2s por gphoto2 falhou PTP Device Busy (exit1), SEM segundo arquivo. Nao repetido. Leitura posterior responde, capturetargetRAM e shutterspeedBulb; propriedade bulb retornou2, significado nao interpretado como exposicao encerrada. Liberacao bulb=0 tambem retornouDeviceBusy(exit1). Estado fisico depende confirmacao do operador; NAO fazer novos disparos antes disso. Relatorio teste-captura.json junto ao RAW preserva resultados.
- IMPORTANTE: captura bem-sucedida usou gphoto2 USB direto, NAO validou disparo/fila Ekos/PWA. Somente preview da PWA foi validado com arquivo real. Ekos permanece0/INDI0, camera/montagem PWA desarmadas, semrun. Perfis existentes nao incluemcamera-only semsimuladores; servidorINDI7624 preexistente preservado. Nao iniciarOnstepX comautoconnect para testeapenasCamera.
- Sem mudanca de codigo, pacotes, servicos, Caddy, rede ou drivers. Proximo: confirmar camera fisicamente ociosa/aviso, investigarBusy e prepararperfilnativocamera-only antes da validacao de sequencia pela PWA.


## Camera: exposicao temporizada real validada - 26/11/2026
- Usuario confirmou camera travada aposBulb, liberou com disparo manual e autorizou mudar parametros. RepeticaoBulb2s tambem falhouDeviceBusy, registrada em light/bulb-reteste-084413, nenhumRAW. Nao insistir neste metodo.
- Novo teste mudou shutterspeed para2 e usou capture-image-and-download SEM --bulb/togglebulb. CapturetargetInternalRAM, RAW, ISOmantido; todasetapasexit0. RAW11647732bytes salvo em ~/Astroberry-Capturas/teste-camera_26112026/light/temporizado-084720/light-teste-camera-26112026-0001.cr2. SHA256 379249137480d4ba28647e2abaa9bccdbf9a5aed53ce7afcb098e6278a9c1b2b.
- EXIF33434 confirmou duracao REAL2s; rawpy4770x3178 e previewPWA1600x1066 validos. RelatorioJSON na mesma pasta. Camera mantida shutterspeed2s, sem restaurarBulb. Nada gravado emcartao; somente RAMtransitoria e arquivoPi. Nenhum foco/montagem/LiveView.
- Diferenca entre caminhos de disparo reproduzida: temporizado funciona, toggleBulb falha; causa raiz ainda nao comprovada. Proxima investigacao e suporteBulb/libgphoto2/driver/modelo, sem repetirdisparos automaticamente. CapturaUSBdireta NAO valida filaEkos/PWA; perfilcamera-only ainda pendente. CodigoPWA e servicos nao alterados.


## Camera operacional pela PWA/Ekos - 26/11/2026
- Usuario autorizou configurar e testar a Canon EOS 500D USB, sem cartao. A autorizacao fisica vale para esta sessao. Foco depende do OnStep; nenhum comando de foco/autofocus, montagem, rotador ou Bluetooth foi enviado.
- Perfil nativo PWA Camera USB criado pela interface KStars, com somente Canon DSLR, servidor localhost:7624 existente, Auto Connect e Web Manager desligados. Perfis antigos preservados. Trem Primary com camera e demais acessorios vazios; lente previamente cadastrada Canon 250 mm preservada, sem afirmar que a focal real foi medida. Nenhuma escrita SQL no banco ativo.
- Inicio/reconexao pela PWA conecta somente a camera e prepara o trem apos INDI pronto. Teste real passou, mantendo o PID do servidor. Servidor compartilhado nao pode ser encerrado nem desconectado globalmente pelo novo painel.
- Adaptador suporta mainCameraDeviceName e camera legado. Getter nativo sem trem inicializado causou crash do KStars durante configuracao; guarda somente leitura agora confere camera conectada e trem existente antes de chama-lo. Inicio explicito prepara apenas o trem camera-only.
- Corrigido sufixo nativo -0001_N: N e indice real. Preview usa ultimo frame confirmado e bloqueia arquivo ainda em captura. Destino RAM verificado quando informado; selecao de cartao bloqueia inicio. CCD_EXPOSURE Busy bloqueia novo disparo, streaming e limpeza da fila. Clear remove apenas fila propria inativa, preserva imagens e desarma.
- Fisico PWA/Ekos/INDI: RAW 2 s 1/1; sequencia RAW 2x2 s 2/2; FITS 2x4 s 2/2, pausa apos primeiro e retomada, 4752x3168 e EXPTIME=4; abort de lote 8 s confirmou Aborted e driver ocioso; Live View com 3 frames 928x616 e stop confirmado. Navegador Edge mobile emulado: formulario, habilitar e clique no obturador produziram RAW 1 s, contador 1/1 e preview associado. Download HTTP do RAW conferido por SHA256. Redmi fisico ainda nao testado.
- BULB NAO RESOLVIDO: gphoto2 toggle Bulb causou Device Busy, liberado manualmente pelo usuario. Limite temporario de 30 s para EOS 500D na PWA, com aviso; outros modelos preservam seus limites. Nao declarar causa confirmada nem 100% de todos os recursos/modelos. Light validado fisicamente; Dark/Flat/Bias configuraveis, mas exigem preparo manual. Sem servo/tampa/luz.
- Incidente informado: o FIFO temporario original havia sido apagado e recriado como arquivo regular. Tentativa de acessar descritor antigo fez o INDI reler comandos ate exceder descritores e terminar. Arquivo preservado no backup; FIFO correto recriado e servidor restaurado pelo perfil existente, sem capturas/movimentos no incidente. NUNCA administrar FIFO apagado por /proc. Autenticacao temporaria Xvfb tambem havia desaparecido, exigindo recarga de KStars inativo.
- Backup verificado no Pi: backups/camera-ekos-20261126-085123, com codigo, testes, SQLite, kstarsrc e notas Windows. Ponte propria recarregada somente ociosa. Imagens e relatorios em ~/Astroberry-Capturas/teste-pwa*. Nenhum pacote, Caddy, rede, firewall, Bluetooth, SW ou install.sh alterado; sem nova limpeza de dados.
- Regressoes de camera, sessao, RAM, clear, sufixos, live, arquivos, preview/polar, HTTP/CSRF, assets e browsers interceptados passaram. Teste REAL tests/verify-real-camera-physical-browser.cjs exige ASTROBERRY_PHYSICAL_CAMERA_TEST=YES e aciona obturador: NUNCA executar automaticamente ou sem autorizacao presencial.
- Ler docs/CAMERA-VALIDACAO-REAL.md. Acesso /pwa/?v=camera-ekos. Camera deixada conectada, pronta e DESARMADA, fila vazia e Live View OFF. Pendentes: Bulb, validacao Redmi, controles ampliados de perfil/driver e foco; montagem somente apos firmware e etapa presencial.


## Bulb validado pelo Ekos/PWA - 26/11/2026
- Investigacao adicional encontrou a propriedade nativa CCD_FORCE_BLOB (grafia do driver para Force BULB), ligada. O caminho INDI e diferente do gphoto2 --bulb que travou antes; nao repetir automaticamente o CLI como fallback. Nenhum driver ou pacote foi modificado.
- Captura REAL pela API PWA/Ekos/INDI de 35 s, RAW, ISO1600, RAM e sem cartao: Complete1/1. RAW light-teste-pwa-bulb35-26112026-0001_1.cr2,11679289 bytes; EXIF ExposureTime confirmou35.0 s e duracao observada~39.65 s incluindo download. Diretorio teste-pwa-bulb35_26112026/light/20261126-092701-bc3e97; relatorio validacao-bulb.json preservado.
- Estado do driver ainda Busy no instante de Complete: nenhuma nova operacao enviada. Consulta posterior confirmou ociosidade; clear da fila propria passou, imagens preservadas e camera desarmada. Nao confundir fim da fila com driver ja ocioso.
- Limite PROVISORIO de30s retirado apos teste; substitui a restricao anotada no marco59d06dd. PWA respeita capacidades do driver ate teto3600s, sem afirmar validacao de todos os tempos. Bulb pelo produto agora validado; problema do CLI separado, causa raiz nao afirmada.
- Backup verificado camera-bulb-20261126-092614 no Pi. Docs CAMERA-VALIDACAO-REAL.md atualizados. Nenhum foco/montagem/rotador acionado. Estado final: camera pronta/conectada e DESARMADA, fila vazia, Live ViewOFF.


## Camera: sequencias longas e Live View nativo - 26/11/2026
- Usuario autorizou testes fisicos Canon EOS500D USB sem cartao, salvando somente no Pi. Nenhum comando de foco/autofocus, montagem, rotador ou Bluetooth. Autorizacao fisica limitada a esta sessao; nao executar testes fisicos automaticamente no futuro.
- Confirmados RAWs por EXIF:3x60s ISO800;90s ISO1600 com obturador observado pelo usuario;0.5s ISO100/1600; transicao automatica0.5s->60s com duracoes exatas; foto aposLiveView em resolucao completa. Capturas/relatorios e diagnosticos falhos preservados em ~/Astroberry-Capturas. Nao tratar os ensaios iniciais arredondados/FITS inesperado como sucesso.
- Subsegundo usa presets anunciados quando ForceBULB existe. Ponte desliga temporariamente CCD_FORCE_BLOB, restaura preferencia, reconecta somente camera ociosa e reaplica apos reconexao. Escrita OneOfMany seleciona somente elemento desejado On. Sem gphoto2 --bulb como fallback: esse CLI travou antes. DriverBusy bloqueia proximas operacoes.
- Botao Live View lateral explicito e atalho no painel camera. Imagem anterior limpa, JPEG decodificado antes de apresentar, proporcao preservada e obturador bloqueado durantevideo. Stop/reinicio/planetario/segundoplano e inicio ainda pendente tratados. Watchdog15s sem requisicoes encerra somente streaming proprio; desconexao foi testada porCDP, sem mudar rede real.
- Live preserva JPEG nativo sem recompressao e dimensoes originais; RAW8/RGB usa JPEG95 semsubamostragem. Limites8MP/24MiB permanecem. Resolucao exibida. EOS500D anuncia apenas tamanhoLarge:campo inteiro928x616, tambem observados944x632 durante zoom; nao oferece HD do campo inteiro neste driver. RAWs continuam4770x3178 decodificados. Outras cameras dependem capacidades e validacao.
- Zoomeletronico1x/5x/10x somente quando eoszoom gravavel anunciado. Endpoint isolado live-zoom, valoresfixos, arm/owner/fila/origem/CSRF/idempotencia, confirmaOk/valor emate5s semrepetir. Retorno1x ao parar; falharetornonaoimpedestop. Nao movimenta lente nem aumenta resolucao do campo inteiro. Preview/polar preservam parametros noswrappers.
- Backups verificados somentePi:camera-long-live-20261126-093047 e camera-live-resolution-20261126-231844, incluindo notasWindows/adaptadores/configcamera. Sem novos dadosvolumososWindows. Somente pontepropria recarregada ociosa. Caddy/rede/firewall/pacotes/install.sh/SW/servicosoriginais preservados. DriverCanon reiniciado individualmente para recuperarhotplug aposboot; servidorINDI original preservado.
- Ler docs/CAMERA-SEQUENCIAS-LIVE.md e CAMERA-VALIDACAO-REAL.md. Fixtures de camera/Live/zoom/HTTP/assets e browserinterceptado validados. Testes verify-live-physical-browser.cjs e verify-real-camera-physical-browser.cjs exigem ASTROBERRY_PHYSICAL_CAMERA_TEST=YES; nunca incluir em regressao automatica. Redmi fisico, outrosmodelos/formatos/temposnaotestados e focoOnStep ainda pendentes; nao declarar100%universal.

Validacao final: LiveView fisico com zoom1x/5x/10x, novosframes, stop/restart/planetario/segundoplano e watchdog live-expired passou; browserpreview/polar interceptado passou. Sequencia aposvideo2x2s ISO400 confirmou doisRAWs EXIF e foi limpa sem apagar imagens. Houve falha transitoria camera-capabilities-unavailable durante leitura, sem repetir disparo; telemetria continua ponto de acompanhamento. Estado final camera pronta/desarmada, semfila/LiveView e driverocioso.


## Live View continuo e resposta - 26/11/2026
- Usuario autorizou otimizar a fluidez e questionou resolucao das fotos. Backup datado e verificado no Pi: backups/live-continuous-20261126-235424, incluindo notas Windows.
- Interface usa MJPEG continuo nativo em /pwa/bridge/camera/live/stream, sem fetch por frame ou dupla decodificacao. Removido throttle 0.18s do receptor. Estado/FPS via /live/status uma vez/s, sem D-Bus nem renovar watchdog. Sempre ultimo frame; sem fila propria, 2 consumidores, timeout de escrita 3s, fecha sem quadros por5s. GET nao inicia camera, origem e isolamento preservados.
- Real EOS500D: loopback recebeu54 frames a8.22fps, idade maxima4.6ms APOS gerar JPEG na ponte, NAO latencia camera-tela. Edge mobile pela rota publicada recebeu1.223.098 bytes em1.8s e video decodificado, com fonte perto8fps. Zoom1x/5x/10x, stop/reabrir/planetario/segundoplano e watchdog live-expired passaram. Offline somenteCDP mais abort da conexao da imagem, sem POSTstop; rede real intacta. Redmi fisico ainda precisa teste de fluidez.
- Fotos originais nao reduzidas: RAWs4770x3178 decodificados, FITS4752x3168 dos testes. Preview do navegador limitado1600x1200 e processamento Bayer reduzido; baixar RAW/FITS preserva original. Video928x616 nao limita foto. Nao prometer30fps ou resolucaoHD nesta camera.
- Somente Live View fisico nesta etapa; nenhuma captura, foco, montagem ou rotador. Ponte propria recarregada apenas ociosa/desarmada. Caddy/rede/firewall/servicos originais/pacotes/install.sh/SW intactos. Ler docs/LIVE-STREAM.md. Relatorio privado run/maintenance/live-continuous-20261126.json; nao executar testes fisicos automaticamente.


## Live View perto de30fps: limite de previa identificado - 26/11/2026
- Usuario exige meta de pelo menos24fps. Comparacao mostrou driver nativo30fps, mas LIMITS_PREVIEW_FPS=10 descartava frames antes da PWA. Nao atribuir os8fps anteriores a limite fisico da camera.
- Testes fisicos somente video EOS500D: RAW teto10 recebeu8.37fps; teto30 recebeu17.74fps; teto60 recebeu24.39fps, driver29.70fps. MJPEG + teto60 na versao integrada recebeu30.1fps, passou criterio ASTROBERRY_MIN_LIVE_FPS=24 e video chegou ao Edge mobile pela rota publicada. Nao e medicao de FPS renderizado no Redmi nem latencia camera-tela.
- Inicio explicito de Live ajusta teto de previa para60 respeitando capacidades e preservando teto previo maior; prefere encoderMJPEG quando anunciado RAW/MJPEG gravavel. Confirma e estabiliza antes de frames. Stop/watchdog restaura valores anteriores somente na camera/owner original, preservando mudancas externas. Sem salvarconfigdriver, genericoRPC, mudar exposicao ou buffer. JPEGs passam sem recodificar na ponte; qualidadeMJPEG do driver.
- Zoom5x mediu30fps; media movel logo apos transicao10x mostrou21.5fps incluindo pausa. Nao prometer24fps em todas as transicoes. Nenhum frame interpolado/repetido para falsificar FPS. Originais RAW/FITS completos preservados.
- Backup verificado no Pi: backups/live-fps-20261127-000322 (UTC,26/11 local), com camera/config/fontes/notas Windows. Somente ponte propria recarregada ociosa. Nenhuma captura, foco, montagem, rotador, Caddy, rede, pacote, binario, install.sh ou SW.
- Ler docs/LIVE-30FPS.md. Fixtures verify-camera-live-fps.py cobrem controles fixos, ausencia de escritas ao abrir/armar, restaura e alteracoes externas. Testes fisicos exigem opt-in e autorizacao da sessao, nao executar automaticamente. Link /pwa/?v=live30fps-20261126.


## Camera: telemetria parcial, arquivos e presets - 26/11/2026
- Usuario autorizou continuar. Backup verificado no Pi: backups/camera-reliability-20261127-004213, com fontes e notas Windows. Somente ponte propria recarregada ociosa; nenhum Caddy/rede/pacote/binario/servico original/install.sh/SW.
- Falha de descoberta de opcoes nao apaga progresso independentemente confirmado no Ekos. Snapshot retorna capabilitiesPending/warning, sem capacidades antigas. Interface bloqueia novo lote/configuracao, mantendo pausa/retomada/abort da fila propria quando estado/owner validos. Backend ainda exige capacidades novas para cada captura; sem repetir disparos. Falha real de owner continua bloqueando progresso.
- Contagem separada de frames presentes no Pi: saved/savedFileCount/savedBytes; nomes/indices/formatos esperados, nao vazios, sem symlink, sem indices futuros/duplicados. Aviso se falta qualquer arquivo mesmo com um presente. Nao e hash/fsync/certificado de integridade. Pasta de lote so liberada para download em massa apos driver ocioso e opcoes confirmadas.
- RAW selecionado no driver prefere Original da camera na primeira configuracao quando Native existe; demais casos preferemFITS. Escolha explicita preservada. Capturar/resolver e polar continuam usando copia Light/FITS, sem mudar preferencia do formulario.
- Fisico encontrou2x2s Bulb com EXIF1s: preservado como falha de duracao, apesar de salvar2/2. Teste com preset nativo2s confirmou2.0s. Codigo agora prefere presets anunciados dentro dos limites quando correspondem ao pedido (500D ate30s), ForceBULB temporariamenteOff; restaura/reconecta somente camera ociosa antes de voltar aBulb ou clear/release. Tempos fora da lista continuamBulb/driver e requerem validacao de precisao, sem prometerEXIF exato universal.
- Validacao final REAL pelaPWA:2 RAWs2.0s ISO400 e1FITS2s4752x3168, contadores2/2 e1/1. Relatorios nas pastas teste-confiabilidade-final-* do Pi. Data das pastas27112026 porque Pi marcava UTC27/11; usuario ainda26/11 SaoPaulo. Nenhum fuso de sistema alterado.
- Fixtures novas reliability/native-presets e regressoes camera/live/polar/solver/HTTP/assets passaram; browser mobile interceptado validou selecaoRAW, escolhaFITS, progresso parcial, controles e arquivos faltantes. Nenhum foco/montagem/rotador/cartao. Camera final pronta/desarmada, semfila/Live, ForceBULB original restaurado.
- Ler docs/CAMERA-CONFIABILIDADE.md. Live30fps anterior preservado. Pendentes: Redmi fisico, persistencia/recuperacao aposreboot, validacao presencial montagem/foco/polar, opcoes de fuso da observacao. Testes fisicos nunca automaticos sem autorizacao da sessao. Link /pwa/?v=camera-reliable-20261126.


## Preparacao antes da montagem/GPS: recuperacao e armazenamento - 26/11/2026
- Usuario autorizou adiantar o que independe da montagem/GPS, ainda em programacao. Backup verificado no Pi: backups/camera-recovery-storage-20261127-010112, inclusive notas Windows e teste adicional camera-control.
- Novos lotes guardam referencia privada atomica/fsync em ~/Astroberry-Capturas/.astroberry-session.json, limitada/validada e oculta no navegador/ZIP. GET so le, nao grava/adota/habilita. Estagios prepared/started/cleared; preserva arquivos e configuracoes.
- POSTrecover explicito verifica mesmo boot, instanciaD-Bus, ownerKStars, camera/trem e campos da fila (quantidade/duracao/tipo/prefixo unico). Nao chama load/start/resume/connect; permanece desarmado ate cliqueHabilitar. Outra fila/proprietario, registro incompleto/corrompido, symlink ou reboot sao historico somente. Nao recupera automaticamente GoTo/polar/solver/LiveView nem exposicao aposquedaenergia. Nao editar fila simultaneamente no Ekos.
- Nomes novos preservam tipo-alvo-data e acrescentam HHMMSS-token do lote antes da numeracao, para distinguir sessoes iguais. Diretorios alvo_data/tipo/lote preservados. Referencia de ForceBULB sobrevive reinicio da ponte e so restaura na camera/owner conferidos por acao explicita segura.
- Painel mostra espaco livre. Inicio/retomada recusados abaixo de256MiB ou se consulta indisponivel, antes de carregar/disparar. Pausa/abort continuam disponiveis. Nao reserva blocos nem garante lote inteiro; nenhuma limpeza automatica de capturas/backups.
- Testes de recuperacao/armazenamento com filas falsas passaram, incluindo falha antes do despacho e aposdisparo sem repeticao. Browsermobile interceptado validou recuperacao semarmar, historico e bloqueios por espaco. Regressoes camera/presets/live/arquivos/HTTP/preview/polar/capturarresolver/GoTo passaram. Verificacao nativa somente leitura confirmou IDs e tremPrimary. Nenhuma captura, movimento, reconexao ou reboot real nesta etapa.
- Ler docs/CAMERA-RETOMADA-ARMAZENAMENTO.md. Apenas ponte propria recarregada ociosa; Caddy/rede/drivers/pacotes/servicosoriginais/install.sh/SW preservados. Ainda falta validar retomada presencial controlada e hardware montagem/GPS/foco/polar. Link /pwa/?v=camera-recovery-20261126.


## OnStep Bluetooth e perfil nativo - 27/11/2026
- Usuario autorizou conexao/testes da controladora sem motores e, separadamente, reiniciar somente kstars-ekos.service e criar perfil nativo. Sessao grafica reiniciada para recuperar autorizacao Xvfb desaparecida; servidor INDI PID1488 e driver OnStep PID1496 preservados. Nenhum GoTo, park/home/sync, foco ou rotador executado.
- ONSTEPX confirmado Classic SPP canal1 em /dev/rfcomm0. Pareamento antigo falhava PIN/Key Missing e Authentication Failed; copia privada verificada antes de refazer somente esse pareamento. Firmware real On-Step10.29f. Tracking ligou ao conectar e foi imediatamente desligado; verificacao final TRACK_ON Off e quatro direcoes Off.
- Perfil nativo PWA OnStep GPS criado pelo editor KStars, remoto localhost:7624, Auto Connect/Port Selector/Web Manager desligados. GPSD e LX200 OnStep declarados. Ekos exige driver CCD para iniciar: Canon DSLR incluido apenas como declaracao, camera fisica ausente/desconectada. Perfis antigos preservados, sem escrita SQL. Primary seleciona montagem real. Interface mostra foco/rotador --, mas banco ainda registra OnStep nesses campos: revisar persistencia antes de qualquer uso desses acessorios; nenhum comando enviado.
- GET publicado /pwa/bridge/mount confirmou ready=true, armed=false, idle, tracking=false, connectedCameras=0. Limites nativos ainda desabilitados, GoTo bloqueado. Isto valida transporte/telemetria, nao motores, apontamento, alinhamento ou precisao. Nao armar automaticamente. Iniciador PWA ainda restringe perfil remoto a camera-only: adaptar selecao/conexao individual de Mount/GPSD sem connectDevices global antes de prometer inicio completo pela PWA.
- GPS M8N confirmado pelo usuario nos pinos FISICOS14/15: ligacao incorreta para UART. Corrigir DESLIGADO conforme rotulos do modulo: TX GPS -> fisico10/GPIO15 RX; RX GPS -> fisico8/GPIO14 TX; GND -> GND (fisico14). Alimentacao conforme placa, logica UART3.3V. Aguardar confirmacao fisica. GPSd ativo /dev/ttyAMA0 -n, sem TPV/NMEA/fix; nenhum baud/config/servico GPS alterado. GPIO14/15 ja mapeados TXD0/RXD0; /dev/serial0 aponta outra UART no Pi5, nao substituir cegamente.
- Backup privado perfis/config/pareamento: backups/onstep-connection-20261127-032024. Contem chaves Bluetooth e banco/config privados: NUNCA exibir, versionar ou enviar ao GitHub. Backup de notas verificado backups/onstep-progress-20261127-034920. Nenhuma instalacao/pacote/Caddy/rede/firewall/install.sh/SW alterado. Status.sh legado consulta porta8765 parada, mas PWA real permanece no Caddy /pwa/ e ponte8767; WebManager ainda rotula perfil Simulators, sem ser prova de drivers simulados: device real confirmado pelo executavel/firmware.
- Proximo: corrigir fisicamente GPS e validar NMEA/fix; adaptar inicializacao individual do perfil na PWA; validar montagem/motores somente em nova etapa presencial. Camera nao conectada nesta etapa. Nao executar teste de captura automaticamente.


## Indicador GPS inferior - 28/11/2026
- Usuario corrigiu a informacao de pinos: sao GPIO14/15 (fisicos8/10), nao fisicos14/15. Desconsiderar a recomendacao anterior de trocar pinos; conferir TX/RX cruzados/GND somente em diagnostico autorizado. Ainda nao confirmou GPS respondendo e condicionou testes reais a essa confirmacao.
- SVG de satelite fornecido aplicado antes da bateria, na faixa inferior. Exibe em uso/visiveis, verde para fix2D/3D recente, laranja para busca, cinza para dados ausentes. Zero somente quando observado, -- quando desconhecido. Toque abre explicacao. Atualiza5s e pausa consultas do navegador oculto.
- Nova rota GET /pwa/bridge/gps e gps_status.py: assinatura unica gpsd loopback2947, SKY/used/nSat/uSat e TPV/mode, deduplicacao de bandas, validade15s, limpa ao desconectar e recusa multiplos receptores recentes. Sem coordenadas/horario/identificadores publicados ou logs brutos, sem UART/baud/configuracao/DEVICE nem comandos INDI. Nao atualiza ainda observador do ceu/montagem automaticamente.
- TRAVA DE AUTORIZACAO: leitura real so inicia se ~/astro-pwa/run/gps-monitor.enabled existir. Arquivo NAO criado; GET atual awaiting-authorization com numerosnull sem abrir socket. Criar somente apos confirmacao explicita do usuario; nao incluir em testes/commits. Remocao interrompe assinatura. Codigo instalado nao valida recepcao fisica/fix/antena.
- Backup datado/verificado somente no Pi: backups/gps-indicator-20261129-010441 (nome UTC do relogioPi; sessao usuario28/11), incluindo fontes afetadas e notasWindows. Nenhum ajuste de relogio feito. Ponte propria recarregada apos conferir camera/montagem desarmadas, semrun/LiveView/comando pendente; servidor INDI preservado. Nenhum gpsd/KStars/Caddy/rede/firewall/pacote/install.sh/SW alterado.
- Testes puros GPS/DOM e fixtures HTTP passaram sem hardware: autorizacao, unknown/zero, fix/search, expiracao, falhas, multiplos receptores, bandas duplicadas e privacidade. Assets e publicacao42recursos passaram. Docs/GPS-SATELITES.md explica protocolo, seguranca e ativacao futura. Validacao fisica do GPS permanece aguardando confirmacao.
- Acesso pelo Pi: /pwa/?v=gps-satellites-20261128 . Pendencias anteriores do iniciador de perfil Mount/GPSD e persistencia do trem permanecem; nenhuma captura ou movimento nesta etapa.


## Repositorio desenvolvimento e logo oficial - 29/11/2026
- Usuario determinou TODOS os commits em desenvolvimento, inclusive documentacao/receitas e mudancas feitas no Pi. GitHub default branch corrigida de master para desenvolvimento via API autenticada existente, sem expor credenciais. Todas as branches remotas auditadas ja eram ancestrais de desenvolvimento; historico e branches antigas preservados.
- Novo AGENTS.md VERSIONADO na raiz e hooks pre-commit/pre-push exigem desenvolvimento. Ativar core.hooksPath .githooks em cada clone; git clone nao ativa hooks automaticamente. Ref de push origin desenvolvimento:desenvolvimento preparada; ativacao persistente nos clones aguarda retorno SSH para preservar antes o config local no backupPi. Nenhum commit futuro de tarefa em feature/fix/master/main.
- Logo da barra e frontend/icons/icon.svg substituidos pelo SVG fornecido, preservando morango/folha e cor verde. Favicon com versao de cache. Sem alteracoes funcionais de hardware.
- README principal e entrada deploy corrigidos: nao descrever mais tudo como simulacao nem instruir previaWindows. Novo deploy/REPRODUCAO.md documenta fontes e lacunas reais; tools/audit-deployment.py compara receitas instaladas/pre-requisitos sem escrever ou consultar hardware. Tres receitas atuais conferidas byte a byte: Caddy PWA e units ponte/coletor. Nenhum arquivo untracked pendente no Pi antes desta entrega.
- Clone ainda NAO equivale a instalacao automatica completa validada. install.sh/uninstall.sh sao legados, nao executar. Pendentes instalador idempotente/dry-run/versoes e teste em imagem limpa; perfis nativos, pareamento, UART e dados volumosos precisam receitas e validacao. Segredos/bancos/capturas/backups/credenciais nao entram no GitHub.
- Tailscale recomendado para Pi no hotspot do celular e Windows ligado/internet em casa; cliente nos dois, sem necessidade de VPN no celular so para compartilhar internet. Proposta em docs/ACESSO-REMOTO.md. Nao instalado/configurado, nenhuma troca de rede. Operacao offline AP continua independente. GPS real segue aguardando confirmacao; marcador de autorizacao nao criado.
- Backup datado/verificado no Pi: backups/repo-logo-20261129-030852, incluindo fontes e notas locais. Nenhuma instalacao, reinicio de servico, captura ou movimento nesta entrega.

Conectividade nesta entrega: Pi parou de responder antes da transferencia dos novos arquivos; aplicacao de logo/fontes e configuracao persistente dos hooks no Pi aguardam restauracao SSH. GitHub default ja desenvolvimento; salvamento do trabalho local nao depende do Pi.


## Atualizacao concluida apos religar o Pi - 29/11/2026
- Pi retornou no mesmo alias/IP apos usuario informar desligamento por bateria. Identidade hostname/usuario astroberry confirmada; nenhum ajuste de rede feito.
- Backup verificado backups/repo-logo-resume-20261129-031857, incluindo arquivos afetados, configsGit Pi/Windows e notaslocais; complemento post-pull preserva auditor/CONTEXTO/ESPEC atuais antes deste registro.
- Pull fast-forward de desenvolvimento aplicado no Pi; logo correta da barra/favicon publicada. Protecoes persistentes core.hooksPath=.githooks e push origin desenvolvimento:desenvolvimento ativadas NOS DOIS clones, sem configglobal. Hooks executaveis e LF versionados; outrasbranches historicas preservadas. GitHub HEAD ja desenvolvimento.
- verify-assets e verify-published-static passaram (42recursos), sem GPS/hardware. Auditor confirmou as tres receitas implantadas iguais ao Git e modulosPython presentes. Ajustada deteccao de executaveis em sbin, pois PATH de SSH nao inclui necessariamente /usr/sbin; essa verificacao so consulta arquivos, nao executa gpsd.
- Nenhum servico reiniciado, nenhuma captura/movimento/testeGPS, nenhum pacote/Tailscale/rede alterado. Aguardar autorizacao especifica para Tailscale e confirmacao para consultaGPS. Trava GPS permanece ausente. Instalador completo em imagemlimpa continua pendente, conforme deploy/REPRODUCAO.md.


## Cores oficiais da logo - 29/11/2026
- Usuario forneceu referencia colorida oficial: orbitas brancas, fruto vermelho e folha verde sobre fundo escuro. Aplicadas variaveis morango/folha e currentColor branco na barra e no SVG do favicon/PWA, preservando os caminhos fornecidos. Icone externo com fundo preto para manter contraste. Versao do favicon atualizada.
- Backup verificado no Pi: backups/logo-colors-20261129-032149. Somente assets e registros, sem servicos/rede/equipamentos. Commit exclusivamente em desenvolvimento. GPS segue sem consulta/autorizacao.


## Tailscale autorizado e operacional - 29/11/2026
- Usuario autorizou instalar/preparar Pi e Windows e confirmou autorizacao dos dois dispositivos na mesma conta. Versao1.104.7 em ambos; Pi Debian13/trixie ARM64 com repo oficial assinado, Windows pacote oficial winget AMD64/hashverificado. Pi instalou somente tailscale+iptables+libip4tc2+libip6tc2,0upgrades/0remocoes.
- Backup verificado somentePi: backups/tailscale-20261129-032348, incluindo documentos, configSSHWindows privado e PIDsantes. Fontes/chaves publicas APT oficiais reobtidas; estado privado em /var/lib/tailscale e login nunca no Git. Receita sanitizada em docs/ACESSO-REMOTO.md.
- DNS/rotas anunciadas por outrosnodes desativados nosdois. Sem exitnode, sub-redes anunciadas, Funnel ou TailscaleSSH. Pi usa OpenSSHexistente; Windowscliente shields-up=true e unattended=true. ServicosTailscale ativos, Pi enabled. Nenhuma mudanca de WiFi/apagamento de perfis/reinicio dosservicosoriginais: KStars/INDI/Caddy mantiveramPIDs.
- AliasWindows Astroberry agora aponta para IPv4Tailscale doPi, conservando HostKeyAlias da identidade antiga ja conhecida. SSH StrictHostKeyChecking=yes confirmou hostname/usuario/diretorio. AliasAstroberry-LAN/astroberry.local preserva rotaanterior. Configpessoal/enderecos ficam somente no backupprivado, foraGit.
- Tailscaleping e HTTP200 PWA/SVG passaram peloIPvirtual, mesma tailnet/usuario conferidos sem publicardadosda conta. Teste ainda na mesmaLAN, transporte direto; acessoexterno/operadora/roaming dohotspot PENDENTE. Nao prometer validacaoWAN sem moverPi comusuariopronto.
- Windows suspendena tomada apos2h/bateria15min. Usuario EXPLICITAMENTE escolheu manterconfiguracao; nenhuma energia alterada. ManterPCacordado/janelaaberta/internet durante testes.
- Proximo passo comusuario: ativardados/hotspotRedmi e conectarPi aoSSID, senha SOMENTE no prompt local nmcli --ask via SSHinterativo ou redeoriginal; nunca pedir/enviar senha chat/Git. Sem redecelular, usarAP offlineoriginal. Tailscale ehopcional para manutencao; GPSnaodependeinternet.
- GPSseguebloqueado: marcador run/gps-monitor.enabled ausente; rota retornou awaiting-authorization semabrirsocketgpsd. Nenhuma captura/motor/testeGPS. AutorizacaoTailscale nao autoriza novos testesfisicosGPS. Commits exclusivamente desenvolvimento.


## Hotspot Redmi e Tailscale pela internet movel - 29/11/2026
- Usuario explicou que acessaPi somentepelaPWA; acessoWiFi foi tratado diretamente peloSSH, sem exigirterminal/VNC noPi. Scan filtrado confirmouSSID Redmi/WPA2/sinal97. Criado perfilRedmi separado, inicialmente semautoconnect, preservandoMartins/AP.
- Primeira janelaPowerShell teve errodequoting; tentativa interativa teveperdadeconexao. Usuario desligouhotspot/reiniciouPi e ele retornouMartins. Novo prompt recebeu falha de comunicacao. Credencial fornecida pelo usuario usada somente via stdinSSH/DBusNetworkManager, sem reproduzir/salvar emcodigo/docs/Git; nao consultar/exibir segredos do perfil.
- tools/connect-hotspot-windows.py registra procedimentoseguro: preflightSSH/chaveconhecida, senhaoculta local, envioJSONstdin, settings.Update D-Bus, ativacao em unittransitoria independenteSSH, tentativadevolta ao perfilanterior se falhar. Parte remota validada na conclusao; interfaceWindows completa ainda nao certificada. Sintaxe e fixture de senha foraargv/preflight antesdapergunta passaram semhardware.
- PerfilRedmi conectou; SSH/Tailscaleping e HTTP200 daPWA/SVG confirmados. Usuario confirmou celularcomWiFidesligado e dadosmoveis: acessoexterno por operadora agora VALIDADO. AliasAstroberry segueTailscale; nao trocar Windows derede.
- Redmi salvo com autoconnectyes e prioridade abaixoMartins/acimaAP. RedeoriginalMartins e AP preservados; sem novas unidadespersistentes. Nenhuma captura/movimento/GPS. TravaGPS retornou awaiting-authorization semconsultarreceptor. Windowsenergia permanece inalterada conformeusuario.
- Backupmetadados/documentacao noPi: backups/redmi-wifi-20261129-034007 (docs-before), semcopiar credenciais paraoprojeto. Novos commits exclusivamente desenvolvimento. Configuracao deWiFi pelaPWA ainda naoimplementada; nao sugerir ao usuario que controles inexistentes ja existem.


## Prioridade SSH direto determinada pelo usuario - 29/11/2026
- Quando Pi/computador estiverem na mesma rede, priorizar SSH LOCAL direto. Tailscale somente para executar acao solicitada pelo usuario quando Pi estiver fora dessa rede. Nao interpretar simples timeout local como prova de redeexterna nem iniciar trabalho espontaneo.
- AliasWindows Astroberry restaurado para LAN. RotaTailscale guardada em Astroberry-Tailscale, preservando HostKeyAlias/chaveconhecida e aliasesLAN/mdns. Ferramentas usam sempre aliasAstroberry; em tarefaexplicitamente solicitada comPiforadarede, HostNameTailscale pode ser passado explicitamente. Nenhuma trocaWiFi/energia/servico ou testeGPS.
- Backup verificado noPi: backups/ssh-priority-20261129-035218, inclusive SSHconfig/notasWindows. Preferencia registrada noAGENTS versionado e docs. Commit somente desenvolvimento.


## GPS real operacional e observador Stellarium - 29/11/2026
- Usuario confirmou GPSconectado/fix e autorizou testes/implementacoes. SSHdiretoLAN confirmouastroberry; gpsd jaativo, nenhum baud/UART/configoriginal alterado. ReadonlyWATCH encontroufix2D3-4satelitesusados, evoluindo3D com5usados/16-19visiveis. Nao gravar/exibircoordenadas reais noslogs/Git.
- BackupverificadoPi backups/gps-real-20261129-123211 (inclui fontes/controles/testes/documentos/notasWindows). Marcadorprivado run/gps-monitor.enabled criado aposautorizacao, chmod600, ignoradoGit; habilita leitura persistente nestainstalacao. OutroPi exigeautorizacao propria.
- Corrigido SKYparcial somenteDOP que apagavacontagemvalida. Apenascontagensnovasrenovam medicao; [] explicitozero preservado. Dadosvelhos/simulados/invalidos/desconectadosmultiplosreceptores rejeitados. APIcontagens /pwa/bridge/gps continua semposicao.
- Nova leitura /pwa/bridge/gps/observer entrega posicao somente aPWAlocal/privada, RAM/no-store/sem persistenciadados. Planetario recebe lat/lon+MSLem3D; 2Dpermiteposicao masaltitudeNULL, referencia0m soemvisualizacaocomaviso. UTCGNSS exige3epocas3Ddistintasestaveis+leapseconds; fallbackhoraPi identificado. Naoaltera relogioSO/KStars/INDI/montagem.
- ObserverContext expiraGPS em15s aposrecepcao; pausa/erro limpa estadovivo. AtualizacoesnormaisGPSnaorecalibramgiroscopioacada5s. Orientacaocelular continuaRELATIVA, sembussola/pointingabsoluto. MotorStellarium pode reter ultimaposicaovisual aposperdafix, masnaomarcacomodadovivo.
- Botoes Usar localizacaoGPS3D emMontagem/polar apenascopiamcampos, exigemfix3Drecente e altitudeHAE(elipsoidal), diferenteMSL doplanetario. Naopreparammedicao/capturam/armam/movem. Copiaepontual: revisarantesdaacao; guardaslocais/KStars/horario/limitesmantidas.
- TestesGPS/DOM/ObserverContext/HTTP passaram: parciais/zero, fix2D/3D, altitude/UTC, regressaoUTC, invalidez/simulacao/stale/disconnect/privacy/origem/rotasisoladas. Assets/publicacao42recursospassaram. Edge900x410DPR2.75 REAL confirmoufontegpsd, UTCGNSS, altitude, posicaodoMotorigualGPS semimprimircoordenadas; osdoisformulariospreenchidoscomHAE, ZERO POSTs comtravaHTTPdeQA. Nao afirmar testeRedmifisico/precisaoastronomica/alinhamento/motores.
- SomentepontePWA recarregada ociosa/desarmada/semrun/LiveView. PIDs KStars/INDI/gpsd/Caddy preservados. Nenhum comando fisico, pacote, rede/Caddy/clock alterado. Documentos/AGENTS/README atualizados; commits somente desenvolvimento. KStars/Ekos naosao sincronizadosautomaticamente comlocalizacaoGPS; essaetapa decontrole permanece separada.
- Acesso /pwa/?v=gps-real-20261129 . GPS verdecomfix2D/3D,5/19 observadonoQA, numerosemuso/visiveisdinamicos. Pontetelegram pessoalcontinua foraGit; semalteracao nestafase.


## GPS automatico sem copia manual - 29/11/2026
- Usuario pediu sincronizacao ao obterfix, sembotoesdecopia. Removidos botoesGPS de montagem/polar; inscricao no ObserverContext e atualizacao ao abrir/lerformularios sincronizamGPS3Drecente+altitudeHAE automaticamente. Planetario jaautomatico.
- Montagem ociosa acompanhaGPS e bloqueiaedicao enquantoGPSvalido; perda defix limpa dados automaticosociosos/permiteentradamanual. Movimentacao/parking/comandopendente fixaobservador paraoperacao, semsobrescrever contexto. Polar preencheantesdopreparo; siteja preparado ficaimutavel; nova preparacao leGPSatual. Pressao naoalterada. Nenhumsubmit/captura/movimentorequisitadoautomaticamente.
- QAEdge900x410DPR2.75 passou: campospreenchidossemclique, ausencia dosbotoes, perdadefix limpandoocioso, slewsimulado/preparacaopolar simulada mantendooriginal. TodosPOSTsinterceptados/bloqueados; ZERO comandos emitidos; GPSreal somenteleitura/semcoordenadaslogs.
- BackupverificadoPi backups/gps-auto-20261129-125348, incluidocs/notasWindows. Somentefrontend/documentos modificados; semreloadservicos ou alteracaoKStars/INDI/UART/gpsd/OSclock. Pergunta opcional ao usuario sobreincluirsincronizacaonativaKStars/Ekos aindapendente: nestafaseautomaticoSOnaPWA. Todoscommitsdesenvolvimento.
- Atualizar /pwa/?v=gps-auto-20261129 . Regras anterioresdefix/UTCvalidado/dadosprivados e guardasdefisicos preservadas.


## Sincronizacao nativa automatica GPS - 01/12/2026
Usuario confirmou incluir KStars/Ekos. integration/gps_kstars.py acompanha GPS autorizado na ponte existente, independentemente do navegador. Requer fix3D recente, altitude MSL valida e UTC GNSS confiavel. Resolve somente KStars ja aberto, sem iniciar Ekos/drivers. Usa setGPSLocation, confirma leitura e converte UTC pelo fuso retornado antes de setLocalTime; relogio astronomico em velocidade1 e ativo. Nao modifica relogio do SO. Sincronizacao adiada enquanto Ekos/INDI da sessao estiver conectado, controles armados, captura/live/movimento ou polar preparado; nenhum reset automatico. Reaplica no novo processo, mudanca de local/altitude significativa ou apos15min ociosos; evita jitter. API GET so consulta estado, sem executar setters; worker iniciado apenas no main. Status sanitizado em kstarsSync no GPS, sem coordenadas/logs na ponte. KStars pode registrar localizacao em logs privados nativos; nunca exportar esses logs/configuracoes para Git. Backup verificado backups/gps-kstars-20261201-085509. Testes fixtures sem hardware incluem guardas/fuso/meia-noite/reinicio/throttle. Validacao fisica GPS atual registrada ao final da entrega.

Conclusao01/12: fonte e worker publicados, ponte propria recarregada apos conferir controles desarmados/ociosos e ausencia de LiveView/captura/polar/alinhamento. Testes GPS, observador, DOM, guardas nativas, API e assets passaram. GPS real no momento retornou no-data/waiting-gps; portanto sincronizacao nativa com fix real ainda NAO validada. Nenhuma coordenada ficticia foi aplicada no KStars e nenhum equipamento acionado. Atualizar /pwa/?v=gps-kstars-20261201. Sem pacote/rede/Caddy/UART/gpsd/clockSO alterados. A autorizacao expressa para KStars substitui a restricao da fase29/11; notas historicas de pergunta pendente referem-se ao estado anterior.


## Etapa1 GPS - 01/12/2026: sessao conectada ociosa
Esta etapa substitui a exigencia anterior de desconectar Ekos/desarmar controles. O worker verifica Ekos/INDI estaveis (0/0 ou2/2), modulos existentes Scheduler/Capture/Focus/Align/Guide, slew/flip e propriedades INDI de exposicao, streaming, movimentos, foco e rotacao. Tracking ou operacao pendente/pausada impedem atualizar; estado desconhecido falha fechado. Nenhum setter INDI foi adicionado. Guardas PWA preservam captura/LiveView/movimento e local de polar preparado. Controles apenas habilitados nao bloqueiam. Leitura GPS falha sem matar worker; perda de fix invalida sucesso anterior e readquisicao sincroniza novamente; mudanca manual de local KStars e detectada. Lat/lon+MSL e UTCGNSS atualizam apenas relogio astronomico; SO/UART/gpsd/rede preservados.
Backup verificadoPi backups/gps-stage1-20261201-090810. Fixtures sem hardware exercitam sessao conectada ociosa, todosmodulosocupados, pausa, tracking, INDI Busy, falha/reconexaoGPS, fuso, jitter e restart. GPSreal fix3D4/16 e UTCGNSS; leitura nativa confirmou localizacao igualGPS. Ekos real estava desconectado: caminho conectado validado emfixtures, sem iniciar drivers apenas para teste. Recuperacao de sinal testada emfixtures, sem desligar receptor emcampo. URL /pwa/?v=gps-stage1-20261201. Nenhum motor, captura ou comandodeequipamento acionado.

Validacao final real01/12: fix3D5/17, UTCGNSS confiavel, estado synchronized, local nativo igualGPS. Horario astronomico conferido independentemente via getObjectPositionInfo(Sirius), coordenadas horizontais/equatoriais e tempo sideral Astropy offline: discrepancia equivalente0.71s (sem registrar coordenadas). Servico da ponte ativo; testes GPS/nativeguard/API/assets/DOM passaram. Ekos conectado ocioso exercitado emfixtures, nao com drivers reais nesta sessao.


## Camadas persistentes - 01/12/2026
Selecoes de linhas, nomes, Via Lactea, grade, arte, limites, atmosfera, horizonte e DSS salvas em localStorage astroberry.sky.layers.v1 a cada alteracao e restauradas antes da primeira renderizacao. Apenas booleanos conhecidos; nao grava posicao/GPS/estado de equipamentos. Preferencias sobrevivem fechar navegador/reiniciar Pi no mesmo navegador e endereco; mudar origem (IP/hostname/protocolo/porta), apagar dados ou modo privado pode separar/perder preferencias. Storage indisponivel/corrompido conserva defaults sem impedir interface. Sem servicos/backend/hardware alterados. BackupPi sky-layers-20261201-091544.


## Relogio visual do Stellarium - 01/12/2026
Botao Data/hora no planetario: data local editavel1900-2100, pausa, reverso/avanco1x, minuto/hora/dia por segundo, salto +/-1dia e retorno ao horario atual GPS. Marcacao TEMPO SIMULADO permanece no botao enquantoativo. SkyClock independente monotonic/performance.now; nao sobrescreve skyObserver nem horarioKStars, Pi ou dados de comandos. AtualizacoesGPS continuamfornecendo posicao real seminterromper planejamento. Renderer usa horario visual no motor nativo; loop visivel10Hz, pausa render quando paginaoculta; modo nao persisteaposreload. Camadas salvaspreservadas.
BackupPi sky-clock-20261201-092117, inclui verify-assets.py antesdeatualizar ordemdescripts. Testes verify-sky-time.cjs cobrem pausa/reverso/velocidades/limites, chegadaGPS, renderer e botoes. QAEdge900x410DPR2.75 comStellariumreal passou: dataplanning, avancoacelerado, persistenciadurantepollGPS e retornoaoagora, ZEROPOSThardware e ZEROerrosJS. Nao equivale a teste fisicoRedmi. Assets/SVG/IDs/UTF8/isolation passaram. Nenhumbackend/servico/rede alterado.
GPS: planetario/KStars recebemposicao+horarioGPS conformeguardas; relogioSOdoPi NAOfoi configuradoparaGPS. timedatectl observou NTPyes/NTPSynchronizedyes; isso eNTP, nao prova fonteGPS. SincronizacaoSOofflineporGNSS (chrony/NTP/PPSseexistente) e etapa propria ainda pendente, sem alteracao nestaentrega. Nao considerar GPSsistema inteiroconcluido; caminhoEkosconectadopendentevalidacaofisica.


## Relogio do sistema primario GPS - 01/12/2026
Usuario autorizou OSporGPS e NTPsomenteconferencia, sem dependencia de internet. Chrony4.6.1 ja instalado/ativo tinhaSHM0, masNTPera selecionado. BackupverificadoPi gps-system-clock-20261201-092653 inclui configoriginal ePIDs. Receita deploy/chrony-gps.conf instalada em /etc/chrony/chrony.conf: SHM0GPS unica fonteajustavel, poolNTPnoselect, fontesDHCP/externas excluidas, rtcsync e makestepinicial preservados. Nao instala pacotesnem alteraUART/gpsd/Caddy/rede. Somentechrony reiniciado paraaplicar. Offsetserial+0.122592 medidonestePi/M8NantesporNTP; nao ecalibracaouniversal. PPS0atualptp0naoeGPS; PPSnaohabilitado.
Validacao: #*GPS e ReferenceIDGPS/stratum1/LeapNormal, NTPSynchronizedyes. InternetNTPtestadaapenascomparacao (N emselectdata), diferencasobservadas~0.9-5ms, semprometerprecisaoabsoluta (entradaNMEAsemPPS, incertezaestimada~0.3s). Teste chronyc offline deixou0fontesonline/4offline; GPScontinuouselecionado eamostrasnovas, comprovandoindependenciadeNTP semderrubarSSH. ConsultasNTPretomadasonline/burstparacomparacao. PIDsKStars/PWA/gpsd/Caddypreservados. FinalGPS3D4/17, UTCgpsd, KStarssynchronized. Semcaptura/motor.
NoGPSsemfix: holdoverdoChrony/RTC, NTPnaoassume. Readquisicao retoma fonteGPS. PoliticabootpersistenteporChronyenabled e gpsd.socketenabled; naofoireiniciadoPi, arranquefisicoaindaaguardatesteemcampo. SemalterarGPSparainduzirperdaduranteestaetapa. OclockLinux/KStars/planetario agora temGPScomofonteprimaria; mododatavisualcontinuaisolado. Ver docs/GPS-HORA-SISTEMA.md. Estaautorizacaosubstitui notas anteriores proibindoOSclock/adiandointegracao.


## Validacao de reinicializacao - 01/12/2026
Reboot solicitado pelo usuario, executado apos confirmar camera/montagem desarmadas e ausencia de captura, Live View, alinhamento, polar e sessao Ekos ativa. Identificador de boot mudou, comprovando reinicio real. SSH LAN e PWA HTTP200 retornaram; Chrony, gpsd, Caddy, KStars e ponte PWA iniciaram automaticamente, sem reinicio manual de unidades.
GPS inicialmente buscou sinal e o sistema corretamente aguardou GNSS, embora NTP estivesse acessivel. Em aproximadamente tres minutos de uptime, GPS voltou ao fix3D com4 satelites usados, UTCgpsd e KStars synchronized; Chrony mostrou #*GPS, ReferenceIDGPS, stratum1, LeapNormal e NTPSynchronizedyes. Localizacao do KStars conferiu com GPS; verificacao independente do horario astronomico por tempo sideral indicou diferenca equivalente0.43s. NTP permaneceu noselect e serviu apenas de comparacao (~49-66ms de diferenca nesta partida, compativel com limitacao serial semPPS; nao prometer estabilidade submilissegundo entre boots).
Backup dos documentos antes de registrar: backups/gps-reboot-validation-20261201-094805. Nenhum ajuste de codigo/configuracao foi necessario; sem comandos de captura/motores. Validacao fisica do caminho Ekos conectado e ocioso continua separada.


## PPS opcional GPIO18 - 01/12/2026
Usuario autorizou preparar leitura PPS na GPIO18, ainda sem conexao fisica e sem tornar obrigatorio. BackupPi pps-gpio18-20261201-101006 verificado. Overlay pps-rp1,pin=18,pull-down=on aplicado emruntime e acrescentado ao [all] do boot. GPIO18 fisico12: input, pull-down, low; echo desativado, nenhum pulso artificial. Kernel registrou pps1/pps@12.-1; pps0/PTP preservado.
Chrony agora prefere PPS quando houver amostras validas, lock GPS (data/segundo UART). GPS serial continua selecionavel; NTPnoselect preservado. Helper deploy/gps-pps-config.py instalado em /usr/local/lib/astroberry e dropin deploy/chrony-pps.conf em /etc/systemd/system/chrony.service.d/astroberry-pps.conf. AntesdeiniciarChrony, gera refclock opcional em /run/chrony/astroberry-pps aposidentificar deviceTreeGPIO18, driver/nomePPS e caracterdevice; nenhum numeroN fixo. Ausencia/ambiguidade gera configsemPPS, naoimpede GPSserial. Udevwait limitado3s. Confdir interno gerado e unica excecao aosdiretorios externosde fontes.
Fixtures tests/verify-gps-pps.py passaram emWindows/Pi: semdevice, PTP, numeroalterado, GPIOerrado, ambiguidade, lock/prefer e remocaoconfigvelha. Configchronyd/systemd validou. Real semfio: #*GPS e #?PPS, assert0, Chrony/gpsd/Caddy ativos. Semcapturas/movimentos; gpsd/rede/UARTintocados; apenasChronyrecarregado. Ligacaofutura PPS3.3V/GNDcomum, bordasubida. Leitura/precisao/polaridade comfio ainda NAOvalidadas; configbootpreparada masnovo reboot naofoiexecutado nestaentrega. Documentacao docs/GPS-HORA-SISTEMA.md.


## Etapa2 conexao OnStep, Hall e GPS conectado - 09/12/2026
Usuario autorizou trabalho semGPS e monitoramento comvalidacao quando sinalchegasse; semmovimento de motores. ONSTEPX ja conectado ClassicSPP/rfcomm0, driverreal e firmware10.29f confirmados. Tracking estavaONna primeiraleitura; enviado somenteTRACK_OFF e confirmadoIdle, direcoesOff. Origemdoautotracking pendente; revisar firmware/driver antesdemotores.
Implementado modoattachOnly para perfil local existente OnStep/GPSD (camera declarada opcional), autoConnectoff, semscripts/simuladores/acessorios extras. Inicia/anexa Ekos ao servidor existente sem connectDevices, seminicializarcamera/foco/rotador. Adocao explicita de sessaoativa naotroca perfil nem afirma t?-lo iniciado; aposreloadponte reanexa comleiturasegura. Tracking/direcoes/movimento/Home/parkbusy/alert bloqueiam anexo. UI habilita Anexar e bloqueia conectar/desconectar global. Montagem real readytrue, armedfalse, idle, trackingfalse. Limitesdesativados preservados/GoTobloqueado. Homecapabilitiesreadonly:GO/SETtrue,SEARCHfalse, referencianull e controlesdisabled. BuscaporHall naoimplementadaantesdevalidarfirmware/sensores; naoexecutar SET/GOcomosubstitutodebusca.
GPSmonitorado evoluiubusca/2D/3D4satelites18visiveis, UTCgpsd confiavel. PiChronyselecionouGPS, corrigiu dataantigaRTC; NTPnoselectpreservado. Encontrada/corrigida incompatibilidadeKStars: Focus.statusportrainnome->enumstruct; guardaagoraverificatodostrens. MountsemmeridianFlipStatus aceitaapenasnativeidle/parked maisguardasINDI. Testereal comEkosOnStep conectadoocioso confirmouKStarssynchronized, localigualGPS ehorarioastronomicoequivalente0.39s. Semcoordenadasnoslogs/Git.
BackupverificadoPi backups/stage2-onstep-20261010-041500 (nomedataantigaantesfix; sessao09/12). Incluifontes/docs eSQLitebackup/configprivados600, naoGit. Testessessao/GPS/legadomultitrain/API/assets/DBusisoladopassaram; QAEdge900x410confirmouanexo/bloqueioglobal/homedesconhecido/GPSauto comZEROPOSThardware eZEROerrosJS. APIrealanexacaotestada separadamente. So pontePWA recarregadaociosa; nenhumservicooriginal/pareamento/rede/UART alterado, sempacotes/captura/GoTo/home/park/foco/rotacao. NenhumaquedafisicaBTinduzida. Proximo: esclarecerautotracking, firmwareHall e testarpresencialmotor/sensor. Ver docs/ETAPA2-ONSTEP-HALL.md.


## Power Control V0.4 - 10/12/2026
Pedido anexado implementado na arquitetura ativa: daemon independente astro-power.service (usuario dedicado, IPC Unix, lock I2C) e ponte REST existente /pwa/bridge/power/status,battery,shutdown. Nao foi iniciado o FastAPI/WebSocket legado. Frontend reaproveita bateria compacta/tema escuro, SIM visivel, tensao, media calculada por celula, percentual estimado por curva e confirmacao DESLIGAR.
Placa confirmada AUSENTE pelo usuario. Instalacao e estado final: mode=simulation, real_shutdown=false, MockBus desconectado, carga desconhecida. Sem habilitar I2C/GPIO, sem novos pacotes (smbus2 ja presente), sem comandos reais ao MCU, motores ou camera. Servico novo e ponte PWA foram recarregados apos aviso/ociosidade; originais preservados.
Protocolo: leitura bruta5bytes, escrita1byte, GPS0/2D/3D ->10/11/12 hex, montagem parada/tracking/GoTo ->20/21/22 hex. RawBus bloqueia simulation e comandos01/02 se real_shutdownfalse. Estado1 MCU entra no mesmo fluxo PWA; bloqueio imediato de novas operacoes, preparacao da ponte e stops INDI independentes, sync e poweroff. Linux/reboot prepara sem01/02. Hook system-shutdown poweroff-only, root/config/confirmacao/PID1 final, envia02 apenas apos servicos e remount; timer30s do MCU nao e garantia absoluta. Handshake GPIO final e alternativa documentada, nao implementada.
Backup verificado: backups/power-control-20261010-042300 (nome RTC antigo antes de GPS; sessao10/12). Config root /etc/astro-power/config.json preservada pelo instalador isolado; units, polkit e hook versionados em deploy/astro-power; install.sh ganhou --power-only/--with-power-control, status.sh mostra energia. Instalador geral NAO executado.
Testes passaram: verify-power.py Windows/Pi, verify-power-api.py, verify-power-ui.cjs, API existente/assets, sintaxe shell e units/ordem systemd. Reinstalacao preservou config/PID. Diagnostico IPC real em simulacao confirmou todosestados, falhas/reconexao e shutdown PWA idempotente sem poweroff. Edge900x410DPR2.75 confirmou painel/confirmacao/estimativas/Sim com zeroPOSTs de equipamentos e zeroerrosJS. Daemon detectou bateria baixa simulada com ponte PWA parada; ponte restaurada, boot preservado. CanPowerOff consultado sem acionar.
Ainda NAO validados: placa fisica, tensaoADC/LEDs, button/low real, aborto real de capturas/motores por energia e corte tardio/reboot com rele. Exigem autorizacao propria para teste destrutivo e firmwareV0.4 confirmado. Ver docs/POWER-CONTROL.md para inventario/procedimento/limites. Nao habilitar real_shutdown automaticamente nem executar poweroff para testar.

## Desligamento real pela PWA - 10/12/2026
Autorizado pelo usuario: botao Desligar no dock esquerdo abre o painel de energia; exige digitar DESLIGAR e confirmar. Nesta instalacao mode=real, real_shutdown=true, board_enabled=false: encerra realmente o Linux pelo mesmo fluxo de bloqueio/preparacao/sync/systemd, sem acessar I2C ou autorizar rele. Ausencia de placa nao impede poweroff; bateria permanece desconhecida. Depois de encerrar o Linux, a fonte continua ligada: confirmar fisicamente antes de desconectar. Nao executar poweroff como teste nesta entrega. Defaults para novas instalacoes continuam simulacao/real_shutdownfalse. Config board_enabled booleana separa placa e desligamento Linux; hook final exige placa habilitada para qualquer corte. Testes com callbacks mock verificam fluxo real, inibicao, idempotencia, ausencia total de I2C/corte; UI verifica botao visivel e operacao sem placa. Backup Pi backups/pwa-real-poweroff-20261010-050202 (RTC antigo; sessao10/12).

10/12/2026 - Confirmacao simplificada autorizada: removido campo de digitacao DESLIGAR da interface. Botao Desligar sistema solicita apenas confirmacao em janela; cancelar nao envia requisicao. Confirmacao interna do protocolo/CSRF/idempotencia preservadas. Substitui a exigencia anterior de digitacao na UI. Nenhum poweroff executado no desenvolvimento.

10/12/2026 - Confirmacao visual de desligamento: dialog modal nativo da pagina, centralizado/top layer, fundo preto translucido, Cancelar e Desligar; sem confirm() do navegador e sem digitacao. Dock Desligar abre diretamente o modal; painel Energia mantem acesso. Consulta GET camera recente antes de habilitar confirmacao, avisa exposicaoBusy/sequenciaRunning/Paused/PausePending/Waiting/Suspended; falha de leitura explicitada sem afirmar ociosidade. Escape/Cancelar nao enviam POST; CSRF/protocolo/idempotencia preservados. Testes usam callbacks/HTTP mock, nunca poweroff real.
QA Edge900x410DPR2.75 na PWA real: modal centralizado/fundoescuro, mensagens ociosa/capturaBusy (cameraHTTPmock), Cancelar semPOST, zeroerrosJS. TODOSPOSTs bloqueados no navegador; nenhumdesligamento/hardware acionado.

## Placa Power Control real conectada - 14/12/2026
Usuario autorizou integracao I2C real, testes apenas de indicadores (sem motores/GoTo/tracking reais), PPS conectado e shutdown automatico imediato se bateria atingir limite. Firmware local confirmado e copiado integralmente para firmware/power-control/src/main.cpp; projeto PlatformIO portavel e README no mesmo repositorio/branchdesenvolvimento. Fonte mantem timer30s/firmwareV0.4/protocolo; GPS_R D3/GPS_G D2 conforme correcao fisica confirmada, prevalece sobre tabela antiga do prompt. Sem upload/fuses/firmware/hardware modificado nesta etapa.
SSHdireto192.168.18.18 confirmado. I2C inicialmente desabilitado: dtparam i2c_arm=on e modulo i2c-dev aplicados, persistidos via /boot/firmware/config.txt e /etc/modules-load.d/astro-power-i2c.conf. Receita deploy/power-i2c.conf. Barramento1/0x08 respondeu5bytes estaveis [0,40,46,0,0],11816mV inicial. Daemon parado brevemente so para primeira leitura protegida pelo lock; depois unico proprietario. BackupPi verificado backups/power-live-20261214-041438 (RTC antigo semfixGPS; sessao14/12).
Configuracao instalada /etc/astro-power/config.json: mode real, real_shutdown true, board_enabled true, host_shutdown_mv9600. Protecao adicional do Pi inicia shutdown seguro na primeira leitura valida <=9600, sem esperar10s do MCU. Usa mesma inibicao/quiescencia/sync/poweroff e corte02 exclusivamente tardio. Protecao so emreal, campo opcional defaultnull; fixture testa fronteira9601/9600, inibicao, idempotencia e ausencia02precoce. MCU permanece com9600/10s como protecao independente. Sem daemon/Pi operacional, MCU apenas solicita e espera autorizacao conforme firmware existente.
Leitura1s e reconexao continua independentesPWA/SSH. Bateria real observada11.67-11.82V/carga estimada; nao multiplicar fator11 novamente, media calculada porcelula, nao autonomia. SerialI2C/clockhost monotonic protege temporizadores semGPS. CalibracaoADC fisica nao validada: comparar multimetro antesdeuso definitivo. Nenhum shutdown/corte real feito como teste; autorizacao atual permite executar se limiaratingido. Sem comandos01/02 para testar LEDs ou perdafisicainduzida.
DiagnosticoLED via IPC do daemon confirmou readback GPS0->0,2D->1,3D->2 e montagem0/1/2; somente bytes10/11/12/20/21/22 enviados. Override temporario e restauracao para dados reais; nao falsearGPS real naPWA. INDI informa TRACK_ON na controladora aposboot, sem afirmar movimento fisico; PWA/Ekos pode estar notready. NenhumcomandoINDIreal de movimento/tracking enviado. Origemautotracking preexistente continua pendente.
USB: modo restrito JAativo, DeviceTree usb_max_current_enable0/max_current3000, semoverrideboot/EEPROM. Limite compartilhado600mA preservado; nenhuma alteracaoUSB/rede/Caddy/servicosoriginais/reboot. PPS GPIO18 identificado agora como pps0/pps@12.-1; pps1 e PTP, naoGPS. GPIO18inputpulldown, contador0, ChronyGPS/PPSsemamostras. Helper jaidentifica dinamicamente; semfix/pulsos ainda nao afirmar PPSfisico/sincronismo. GPSprimario/NTPnoselect preservados.
Testes fixturesPower/API/readonlyAPI/assets/PPS passaram; firmware compila7176flash/467RAM. CLI/HTTP reais exibem telemetria semSIM, monitor ativo e threshold9600. Nao validar criteriohardwaretotal: LEDcoresvisuais/ADCcalibracao/rele/corte/rebootfisico/PPScomfix permanecem pendentes. Protecao automatica depende de leitura valida e servico vivo; falhaI2C da carga desconhecida, nao inventa zero.
QA final14/12: HTTP/PWA realconnected/battery11.745V/semSIM, threshold9600 e phaseidle; Edge900x410DPR2.75 validou bateria real/modal/fundoescuro/avisocaptura(mock)/cancelamento com TODOSPOSTs bloqueados e zeroerrosJS. PPSconfiggerada aponta /dev/pps0 correto lockGPS/prefer, contadorzero; semrecarregarChrony. Intervalopoll configurado1s soma duracaoconsultas; guarda age na primeira amostra valida recebida no limiar, nao e corteinstantaneo dehardware.

14/12/2026 - GPS2D amarelo piscante/PWM solicitado: fonte Arduino no projeto VSCode e firmware/power-control/src/main.cpp atualizada, sem upload/fuses/hardware. Niveis calibraveis RED255/GREEN96, pisca500msaceso/500msapagado; D2 semPWMhardware exigeTimer2software32fases/~504Hz noscanaisD2/D3. ISRpreservaoutrosbitsPORTD/Timer0; stopGpsPwm no corte. Timer2reservado, nao combinar tone/analogWriteTimer2. Semfixvermelhopiscante/3Dverdefixo, protocoloV0.4 eenergia preservados. BackupPi gps2d-pwm-20261214-042821. Compilou7426flash/470RAM. Fixtureg++ tests/verify-power-firmware.py exercita fonteREAL comregistrosfalsos: duty32/12em32fases, 2Dblink, 3Dfixo, isolamentoPORTD, I2C5bytes, POWER/montagem, paradaPWM; Powerfixtures passaram. Cor/jitter/funcionamentofisicoPendente, MCU ainda firmwareanterior; naoafirmarPWMgravado. MonitorPi ativo, bateria11.674Vobservada; nenhum comando01/02/GoTo/tracking enviado nestaetapa. EncerrarPiantesdeupload/resetarcontrolador para preservaralimentacao.

## OnStepX Bluetooth, bancada e GPS PPS - 15/12/2026
Usuarioautorizou integracao RA/DEC ligadossomenteembancada, placaFYSETCE4/TMC2209 funciona foraPWA. NOVAREGRA: agente devepedir eaguardarconfirmacaoespecifica ANTESDECADA movimento (eixo/sentido/velocidade/duracao), avisarantes; naoagrupardiversosmovimentossobumconfirmacao. Paradascontinuamautomaticas. Naoafirmar100%operacional semrotacaofisica e montagemreal validadas.
Implementados botaoBluetooth/dock, BlueZClassicSPPscan/pair/conexao, backendrootbrokerrestritoUDSastro-mount-link.service; pontePWApermaneceNoNewPrivileges/naoroot. Reusarpareamentovalido/binding/driverOnStep e perfilEkosattachOnly. NaoalteradosCaddy/rede/servicosoriginais oufirmwareOnStep. PINtransitorio/nuncalogs/Git. Fonte/instaladorunidade versionados; semnovospacotes.
Bancada explicita RAM120s, pulsos0.4/1/2s de0.25xate48x, semHalfMax/Max; tracking10s/Parartudo. Guardasdeestado/driver/camera/gate/shutdown, paradaemprocessoseparado daPWA comreservaantesOn/ativacaocontagemdepoisaceiteINDI ecapabsoluto, STOPprioritario. Desconexao/estadodesconhecido desarma. SemGoTo/Park/Homeautomaticos, sembuscaHall. UI/codigo/rotas/testes documentados docs/MONTAGEM-BANCADA.md.
ConexaoBluetooth/driverreal eEkosattached2/2 confirmados. ErroBelowHorizon detectadoNCPcomsiteGPSsul; usuarioAUTORIZOU referenciavirtualbench: SET HOME uma vez, aposbackupprivadostate0600, resultadoSCP/rastreioOff/parado. NaovalidaHallnemposicaofisica. Pulsosanteriores eOnOff/tracking aceitos/stopconfirmado, masusuarioNAOpercebeurotacao; traceRA2s48xmostrou:Me# eQ/stopserial. TemporizacaodesdeaceiteINDI implementadadepois; novotesteunicoRAaguardaconfirmacaousuario. Nenhum movimento novo semeleconfirmar; preservarprotecoes. BackupPi backups/mount-bluetooth-20261215-042516.
GPSPWA fix3D7-8sat mostravawaitingGPS porqueTPVsemleapseconds. Agora3epocas3D+PPSUTCfresco/concordantedomesmoreceptor validaUTCsemNTP; fixturesrejeitamoutroreceiver/stale/divergencia/invalido. Realconfirmado timeSourcegpsd/timeValidationgpsd-pps-agreement eKStarssynchronized. PPSGPIO18contadorreal/Chrony#*PPS observado. RelogioGPSdiscretojuntoGPS/bateria, fusoIANAdefaultdocelular/ajustavel/persistente, seminferirfusoautomaticoporlocal. Overlayretratoanimacelularrotacionando+setas/reducedmotion; bloqueioinertpaisagempreservado.
FixturesMount/API/watchdogprocessoseparado/Power/assets/GPS/KStars/PPS eNodeGPSclock/landscape passaram. Edge900x410DPR2.75: DOM/CSS/moduloBluetooth comfixturesoffline/zeroescritasrede; GPSclockREAL+fuso eoverlayanimado/reducedmotion comtodosPOSTsbloqueados, zeroerrosJS. PareamentonovoPIN/perdareconexaofisica/motoresreais/precisaomontagem pendentes. Bateriadescarregou ePioffline duranteiteracoes, usuariotrocou(~11.9V), protecaohost9.6Vcontinuaativa; journalsnaopersistentes, naoprovarcausadoshutdownporlogs. Testeshutdown14/12corterealconfirmadoefetuado; so consolidacao agora, semnovoshutdowns.


16/12/2026 ? Testes longos de bancada autorizados: op??o de 30 s em RA/DEC, guardas e parada independente preservadas; velocidades at? 48?. Agente aguarda confirma??o espec?fica antes de cada eixo/sentido, sem movimentos autom?ticos. Rotacionador conectado informado pelo usu?rio; reconhecimento e integra??o f?sica ainda pendentes. Corre??o do hostname adiada a pedido; usar IP, pois navegador do usu?rio bloqueia assets por prote??o de rede local. Git do Pi apresentou 32 objetos vazios ap?s reinicializa??o; recupera??o pendente, n?o afirmar integridade do clone.

16/12/2026 ? Teste autorizado individualmente: RA leste, ?ndice7/48?, dura??o30s. Primeiro ARM bloqueado409 antes de qualquer jog; STOP confirmado, novo ARM aceito. ?nico jog30s aceito; driver indicou moving=true e erroNone, final idle/movingfalse/trackingfalse e STOPok. Observa??o f?sica do usu?rio ainda pendente; n?o inferir rota??o s? pela telemetria. Bateria11.710V durante teste. INDI LX200 OnStep exp?e ABS_ROTATOR_ANGLE/ROTATOR_ABORT_MOTION/ROTATOR_HOME/limites/backlash; nenhum comando ao rotacionador, DEC ou Home enviado.


16/12/2026 - Atualizacao dos testes de motores: usuario confirmou RA e DEC fisicamente pela PWA. Painel Testar motores, habilitacao RAM sem prazo/countdown, desabilita ao sair/perder estado/reiniciar/Parar tudo. Todas as velocidades reais incluindo Half-Max/Max, Max padrao, sem enviar alvo/GoTo. Pulsos ate30s continuam limitados e protegidos por broker independente. Inversao por clique: STOP keepEnabled booleano, parada confirmada, aguarda workerocioso antes de novo jog; STOPexplicito/saida cancela intencao pendente. RespostaHTTP aceita rapidamente, leitura de seguranca feita no worker sob gate; guardas imediatas camera/ownership preservadas. GPS somente reserva gate quando precisa APLICAR sincronismo, revalida seguranca sob gate; polling readonly sem reservar motores. Fixtures/backend/API/GPS e navegadoroffline verificaram Max, ausencia decontador e Norte->STOP->Sul; nova velocidade/inversao fisicas ainda pendentes, nenhum novo movimento executado pelo agente. BackupPi motor-controls-20261216-044655. GitPi:32objetos vazios restaurados exclusivamente da copia local integra, SHA1/zlib e fsync, originais vazios preservados em backup; fsck sem erro (blobsdangling preservados). Hostnameadiado; usarIP. Bateria11.461Vobservada, protecao9.6Vativa.


16/12/2026 - Correcoes de parada e rotacionador: usuario relatou demora, inversao com falsa espera e pulso que exigiu STOP manual. Transporte agora indi_mount_channel.py persistente, ordem unica para escritas, cancelamento verificado antes de enviar, cache com liveness e consultas frescas direcionadas. Medicao REAL somenteleitura: consultas frescas0.006-0.015s; HTTPestadoquente~0.057s; primeira descoberta~1.6s. Nao mede tempo fisico. STOP invalida controlEpoch, rejeita jog/tracking/rotator atrasados, aguarda worker encerrado; navegador descarta respostas antigas. Broker confirma respostasOff, preserva deadline se STOP nao confirmar, retenta3vezes e bloqueia novasreservas em erro; callback antigo protegido por token/lock.
Rotacionador real integrado ao painelEnquadramento, habilitacao separada ROTACIONADOR LIVRE, angulo desejado separado do informado, gesto/numero sem comando, Confirmar envia uma vez ABS_ROTATOR_ANGLE, limitesdriver/interface-90..90, abort explicito, prazoindependente30s. Sem Home/sync/referencia automatica; camera/montagem ocupadas e shutdown bloqueiam. Fonte frontend/rotator-ui.js; docs/ROTACIONADOR-ONSTEP.md.
Fixtures transporte/ordem/cancelamento, mount/API, rotador/limites/abort e watchdog incluindo STOPsemACK/rejeicao/recuperacao passaram. EdgePWA completa com TODOSPOSTsreaisbloqueados: startup, gesto semPOST, arm/confirm/stopfixture, desejado/informadoseparados; UI motoresoffline confirmou Norte->STOP->Sul e nova geracao. Real somenteleituras e comandos exclusivamente STOP/ABORT: watchdogrotator semerro; nenhum novo movimento/captura/Home efetuado pelo agente. Validacao fisica dos novoscontroles e falhadeparada pendentes; nao declarar100%. BackupPi motor-stop-rotator-20261216-051230. Monitorbateria daemonindependente1s comlimiar9.6Vpreservado, margemoperacional10.5V para interrompertrabalho/salvar, sem alterarconfig. Hostnameadiado porpedido; continuarporIP.

16/12/2026 - Ativacao final ociosa: leiturasHTTPquentes0.057s; consulta fresca direcionada0.006-0.015s; STOP real sem movimento confirmado1.069s (nao confundir leitura rapida com latencia mecanica). Habilitacoes e movimentos agora carregam controlEpoch; STOP invalida inclusive ARM atrasado. Worker so libera proximo pulso depois de STOPconfirmado e reserva independente encerrada. Testes finais passaram; bateria11.106V, estadoidle, teste/rotador desabilitados ao terminar. Nenhum angulo/movimento real enviado. Protecao9.6V continua autonoma no daemon.


16/12/2026 - Usuario confirmou corrigidos disparos indevidos e mensagens de parada/inversao; ainda relata atraso fisico e exige resposta imediata. Rotacionador informado conectado na porta errada; teste fisico adiado pelo usuario. Preservar paradas/epochs. Diagnostico passivo strace somenteRAM, sem movimento: 17consultas de estado por rodada, cerca0.568-0.985s por rodada com polling1000ms; esperas totais4.841/5s, maiorwait0.066s. Indica gargalo no fluxo sincrono do driver/Bluetooth; latencia fisica ainda NAO medida. Nenhuma alteracao do driver original, baudrate, polling, firmware ou instalacao de pacotes. HeadersINDI/cmake ausentes noPi.
Otimizacoes seguras: TCP_NODELAY no canal proprio; nao reenviar TELESCOPE_SLEW_RATE quando velocidade selecionada ja e a desejada. Instrumentacao retornada em latencyMs mede safetyRead/speedReady/watchdogReady/sentToIndi/indiAcknowledged em milissegundos cumulativos, sem dados sensiveis. FixturesMount/channel/rotator/API passaram. BackupPi motor-latency-20261216-054155. Usuario foi consultado para UNICO teste RA leste Max30s; SEM resposta ate agora, nenhum novo movimento feito. Nao declarar resposta instantanea resolvida; medir driver e movimento aposconfirmacao. Bateria~11.06V, protecao9.6Vpreservada.


16/12/2026 - Separacao de secoes solicitada pelo usuario: Bluetooth apenas busca/selecao/PIN/pareamento/conectar/desconectar e estado de comunicacao. Icone superior OnStepX abre Montagem; botao Testar motores RA/DEC e rastreio abre subpainel proprio com arm/pulsos/velocidade/rastreio/STOP e retorno para Montagem. Rotacionador permanece no Enquadramento. Backend/epochs/watchdog inalterados. BackupPi equipment-sections-20261216-054851. Assets/Node syntax e EdgePWAcompleta passaram: Bluetooth semtestes, Montagem->Testes->Voltar, rotador noEnquadramento, ZERO POSTscomtodoscomandosreaisbloqueados. Nenhum motor acionado, nenhum servico reiniciado. Latencia fisica continua pendente de teste especifico autorizado, nao tratar reorganizacao como correcao de latencia. Bateria11.000V ao concluir; daemon/protecao9.6Vpreservados.


16/12/2026 - Investigacao concluida sem iniciar motores: docs/DIAGNOSTICO-LATENCIA-MOTORES.md. Driverreal1.26/indi-bin2.2.1. Mesmo valor de velocidade indice8 reaplicado com equipamento parado: envio0.10-1.78ms, ACK4.81/996.73/1342.92/2076.53/1251.96ms com polling1000. A/B temporario5000ms: ACK363.8/1.97/2.03/1.93/1.93ms. Original1000ms salvoem backups/latency-ab-20261216-055825/polling-original.json e RESTAURADOemfinally, conferido porsegundo processo. Sem persistirconfig/restart/pacotes/rede/firmware. BluetoothSNIFF somente consultado, nao provarmodoativo.
Clique->fetch0.9ms com POSTfake etodosPOSTsreaisbloqueados; HTTPdiretoWindowsPi82.5-117.8ms/ping5-21mssemperdas; navegadorheadlesssoftware403.7-598.2msnaorepresentaprodfisica. Gargaloprincipalreproduzido: atendimentodriverentreconsultas; naomedirrotacaofisica. Proxima correcao: driver com comandosprioritarios/consultascurtas, semsegundaSerialconcorrente, preservarsafety. Poll5sapenasmascara picos, naoadotardefinitivo. Backupdosregistroslatency-report-20261216-060110. Nenhum movimento/GoTo/trackingON/rotator/captura/Home; velocidadefinaligual8, estadoparado. Bateria10.959Vultimaobservacao, protecao9.6Vcontinua.


## 16/12/2026 - Recuperacao de energia e prioridade OnStep implantadas
Fonte constante confirmada pelo usuario. Backup datado e verificado no Pi:
`backups/power-recovery-priority-20261010-041840` (RTC antigo antes do GPS).
Falha anterior: estado failed impedia nova tentativa e retornava aceite sem
reexecutar shutdown. Corrigidos retry automatico limitado, nova tentativa manual,
erro preservado e registros sanitizados persistentes em /var/lib/astro-power.
Preparacao com erro ainda tenta poweroff; autorizacao systemd restrita ao usuario
astro-power, unidade poweroff.target, acao start. Fallback logind mantido.
Nao ha evidencia persistente para provar a causa inicial da falha anterior.
Protecao real 9,6 V e comando de corte 02 exclusivamente no hook final preservados.
Servico de energia atualizado, idle/sem erro. Novo corte real nao foi testado.

Driver cooperativo INDI 2.2.1 compilado com Clang19 extraido localmente, sem
instalacao de pacotes. Testes C++/geracao/driver completo em PTY isolada passaram:
ACK original 568,69 ms, cooperativo 18,2 ms; inversao/parada sinteticas verificadas.
Selecao propria reversivel implantada; um unico driver isolado ativo, SHA igual
ao build validado e driver original intacto. Nenhum servico INDI original
reiniciado. Comandos aguardam STATE=ready apos inicializacao, STOP permanece livre.
Receita/limites/rollback em drivers/onstep-priority/README.md.
Fixtures Power/API/recuperacao/UI, montagem, seletor concorrente e assets passaram.
Usuario escolheu concluir SEM mover motores. Resposta fisica, RA/DEC/rotador e
novo desligamento controlado continuam pendentes; nao declarar 100% operacional.


## 17/12/2026 - RA/DEC validados pelo usuario; meridiano e rotador investigados
Usuario confirmou funcionamento perfeito RA/DEC e melhora de resposta. OnStep atualmente desconectada: nao conectar nem mover sem acompanhamento. Erro anterior nao recuperavel dos journals atuais. Codigo confirma bloqueio global PWA quando controllerError indica meridiano, inclusive rotador. Acrescentados diagnosticos somente leitura e mensagens; nenhuma guarda removida. Causas do rotador ainda nao comprovadas: erro compartilhado, capacidade AXIS3/config/porta ou driver. Ver docs/MERIDIANO-ROTACIONADOR-20261217.md. Backup Pi mount-diagnostics-20261217-093253. Nenhum comando fisico, Home/sync, mudanca de limites ou firmware nesta sessao.


## 17/12/2026 - Correcao funcional de meridiano e rotador
Recuperacao explicita de RA com erro exato de meridiano, pulsos ate2s e2x..48x, rastreioOff, confirmacao por requisicao e guardas/watchdog preservados. Nao desabilita limites nem mudaHome. RotadorAXIS3 independente do erro de meridiano, outros erros bloqueiam; permite nova tentativa explicita aposAlert. Driverisolado corrigido MoveRotator ACK(retorno0sucesso) e sinal negativo fracionario(-0.5). Compilacao ePTYcomcontroladorfalso passaram: sucesso/rejeicao/conclusao/-0.5, ACK18.84ms. Instalador exigevalidacao correspondente. Nenhum movimento fisico feito peloagente; firmware/AXIS3 mecanico e recuperacaorealpendentes. BackupPi meridian-rotator-fix-20261217-100525. Ver docs/CORRECOES-MERIDIANO-ROTADOR-20261217.md.


## 18/12/2026 - Planetario com interface simplificada
Removida a barra horizontal permanente. Icone superior Planetario abre menu contextual com busca, catalogo, camadas, data/hora e sensores. Busca flutuante recolhe ao selecionar/Escape/toque fora; ultima foto movida para Camera. Enquadrar oferece Ajustar composicao (arraste/gesto local existente) e Apontar para este enquadramento (revisa GoTo existente, sem automatico). Sem botao Posicionar permanente; zoom permanece por gestos/roda. IDs internos antigos preservados ocultos para compatibilidade, novos menus nao enviam comandos. Assets/Node e Edge900x410DPR2.75+desktop1366x768 passaram: busca/menu, arraste mantendoangulo, datahora e ultimaFotoacessiveis, zeroPOSTs/errosJS. Nenhum backend/servico/hardwarealterado. BackupPi clean-planetarium-20261218-042522.


## 18/12/2026 - Rotador consultado diretamente, sem movimento
OnStepINDIdesconectado; consultasBluetooth exclusivas confirmaram firmware10.29f, rotadorR, posicao0, limites-90/+90, estadoS3, velocidade10graus/s, calibracao0.50625graus/passo, eixo3Step/DirTMC2209UART. Consultasdetalhadas retornam0, nao provam falha nem correntezero. Usuario confirmou conectorZ, correspondente ao pinmappublicoE4. Nenhum movimento, enable, zeragem, calibracao oufirmwarealterado. Testefisicoindividual solicitado aguardandoresposta; nao executar semconfirmacao. Ver docs/ROTADOR-LEITURAS-20261218.md. BackupPi rotator-readonly-20261010-042118 (RTCsemsincronismo).


## Teste fisico autorizado e causa identificada
Usuario autorizou teste unico +30graus e repeticao instrumentada, cada qual precedida de aviso. Ambas as solicitacoes foram rejeitadas, posicao0; usuario relatou sem movimento/ruido, motor energizado. STOPfinal confirmouRA/DECparados/rastreioOff. Instrumentacao nova ASTROBERRY_ROTATOR_COMMAND captura resultado/transporte e GE imediatamente apos rejeicao. Codigo real09=CE_PARKED: rotacionador estacionado, independente de RA/DECdesestacionados. Desestacionamento INDIpadrao e ignorado quando montagemja esta desestacionada; comandoOnStephRglobalpodeatingiroutroseixos. NenhumhRglobalnemresetzeroenviado. ReferenciaespecificarZsomente aposconfirmacaoindividual; aguardandoresposta. Instrumentacao compilada/PTYvalidada(17.86ms) eimplantada; GUIexplicacodigo09. BackupPi rotator-command-error-20261010-042433.


## 18/12/2026 - Referencia zero do rotador confirmada pelo usuario
Usuario confirmou posicao fisica atual0graus e autorizou referencia especifica. AposSTOPe desconexaoINDI, portaBluetoothexclusiva; antesrG+000*00/rTS3. Enviado rZ umaunica vez, sem pedido de giro e semhRglobal. DepoisGE00/rG+000*00/rTS3: comando aceito, parado. Nenhuma alteracaoRA/DEC/limites/firmware/calibracao de passos. Novo teste+30solicitado separadamente; aguardarconfirmacao. BackupPi rotator-zero-20261219-023029 (UTC).


## 18/12/2026 - Teste apos referencia; polling e calibracao investigados
Teste unico +30 autorizado e avisado. OnStep aceitou o alvo, mas usuario nao percebeu giro/ruido. INDI manteve0 e operacao expirou; STOPfinal adicional confirmou parado/semrastreio. Leitura direta apos desconexao: rG+029*52/rTS3. Isso e posicao calculada pela controladora, nao encoder ou prova de movimento mecanico.
Trace passivo: nenhuma consulta rG/rT durante7s apesar de POLLING_PERIOD1000. Fonte INDI permitia restaurar m_RememberPollingPeriod0 nos STOPs. Corrigidos fallback para periodo configurado e reinicio do timer. Driver agora publica resolucao rD somenteleitura; conclusao considera meiaetapa+precisao do protocolo, limitada0.5grau, evitando falso timeout por quantizacao. Drivercompilado ePTYpassaram, incluindo STOPsrepetidos, resolucao, ACK/sinal e erros. ACKsintetico26.17ms. Implantado ocioso; leitura realPWA29.8666667/step0.50625, igual firmware; estadoidle, erroNone, rastreioOff/eixosparados aposSTOP.
Config real encontrado em Documents/PlatformIO/Projects/Power_Module_Astroberry/config.h, somente leitura sanitizada: FYSETCE4, AXIS3TMC2209, velocidade10, steps1.9753, microsteps32, IRUN1000mA, statusOFF, limites-90/+90; AXIS4focoTMC2209, AXIS5naodefinido. Nao copiar arquivo completo nem alterar/uploadar firmware. Usuario informou motor200passos e polia16T no motor; falta dentes da outra polia. Formula correta: steps/grau=(200*32*dentesSaida)/(360*16)=1.111111*dentesSaida. Valor atual equivale a polia1.78dentes, incompatível com conjunto informado; teste30gera~59pulsos/~3.32graus no eixo motor a32microsteps efetivos. Movimento pequeno pode nao ter sido percebido; falha eletrica nao excluida. Nao escolher calibracao por tentativa. Proximo passo: numero de dentes e validacao visual individual, sem novos movimentos sem confirmacao.
BackupPi rotator-polling-20261219-024305. Nenhum parametro/corrente/firmware OnStep alterado nesta etapa.


## 19/12/2026 - Configuracao preparada para polia121
Usuario escolheu121dentes. Arquivo local Documents/PlatformIO/Projects/Power_Module_Astroberry/config.h alterado somente AXIS3_STEPS_PER_DEGREE1.9753->134.444444. Formula200*32*121/(360*16); microsteps32/corrente/limites/eixos preservados, comparacao de bytes confirmou unica alteracao. Backup privadoPi rotator-121-20261219-030226/config.h comSHA256verificado antesdaedicao. Receita sanitizada docs/ROTADOR-CALIBRACAO-121.md; config completo nao vaiGit. Nenhuma compilacao/upload/reset/movimento. OnStep continua comcalibracaoanterior ateatualizarfirmware/configpersistente; este arquivo esta temporariamente no projetoPowerControl, nao compilarporengano nele. Validacao mecanica da contagem/angulo pendente.


## 19/12/2026 - Auditoria real da autenticacao Git
Usuario autorizou corrigir autenticacao/publicacao. Windows: origemHTTPSlimpa, credential.helpermanager, semrewrites; Pi: origemSSHlimpa ecore.sshCommandpersonalizado. Consultaautenticadals-remotevalidada emambos, mesmaHEADc4cda4c, branchdesenvolvimento. Nao foi encontradaURLcomcredencial embutida nem alteracoespendentes; nenhuma troca de autenticacao necessaria. Relatoanteriordebackuprotator-stop-20261219-032549/correcaoSTOPcompiladapendente nao corroborado: backupinexistente, arvoreslimpas, AbortRotatorfixadoenvia rQblind e retornatrue, seminversao deexpressaode retorno. Nao inventar/ativarbinarioSTOPnovo. Mantidoshardware/driver/servicos. BackupPi git-auth-audit-20261219-030947. docs/REPOSITORIO.md atualizado; preservarchaveSSHpersonalizada doPi. Nenhumtoken/chaveexibidoouversionado.


## 19/12/2026 - Teste maior equivalente a 200 pulsos
Usuario autorizou individualmente rotador negativo, +29.8667 para -71.3833graus, avelocidadeconfigurada10graus/s, watchdog30s. Resolucao lida0.50625grau/passo, limite-90/+90; 400pulsos nao caberiam na faixa. Alvo aceito, telemetria atualizou progressivamente29.8667/27.8333/7.5833/-12.15/-33.9167/-54.1667/-71.3667, finalOk/idle/erroNone. STOPfinal confirmado; RADECparados e trackingOff. Usuario confirmou nenhumgiro/ruido. Deslocamento esperado no motor200passos/32microsteps ~11.25graus. Isso confirma processamento e posicao logica, nao sinal STEP medido nem giro mecanico.
Nao repetir movimento sem nova confirmacao. Investigar firmware/saidaZ STEP/DIR, UART/TMC2209 e potencia; nao atribuir ausencia apenas a calibracao. Arquivo fornecido tem AXIS3_DRIVER_STATUSOFF, semtelemetriaeletrica util viaGXU3. Nenhuma alteracao de status/corrente/firmware executada neste teste. Config121preparado continua pendente de compilacao/gravação. BackupPi rotator-200-pulses-20261219-031623.


## 20/12/2026 - OnStep10.30e reconectada e teste+10
Aposflash, BTfalhava: HCI06PINorKeyMissing/05AuthenticationFailed. Backupprivadoroot0700onstep-bt-repair-20261220-050248, removidoapenasvinculoONSTEPX e recriadoSSPpadraosemPINdigitado; pareou/conectou. Firmware10.30e, resolucao0.01488grau/passo coerente16micro/67.222222stepsgrau/polias16/121. GXU3retorna0semstatusutil; usuario confirmaSTATUSONnobuild, causaaindanao comprovada. BelowHorizonRADEC indevidamentebloqueavarotador: whitelistrotadorsomentemeridiano/horizonteinferior/superior, falhaseletricassensores/desconhecidos continuam bloqueando; RADECrestricoespreservadas. Backupcodigo onstep-1030e-geometry-20261220-050750; fixturespassaram e pontepropria reiniciada ociosa. TesteUNICO+10autorizado/avisado: comandoaceito,0->8->10.016667graus,finalOk/idle/semerror, STOPconfirmadoRADECparados/trackingOff/desarmado. Usuario relata nenhumgiro/ruido; giroesperadomotor75.6graus. Nao confundirlogicacomfeedbackmecanico. Proximo: Config.h efetivodofirmware e STEP/DIR/UART/TMCsaidaZ, nenhum novomovimento semconfirmacao. Ver docs/ONSTEP-1030E-20261220.md. NenhumhR/rZ/GOTO/firmware/corrente/redealterado nestaetapa.

## 20/12/2026 - Rotacionador fisicamente validado direto e via PWA/INDI

Usuario confirmou giro perfeito no teste direto +20.0167->+35.0167 e no teste
PWA/INDI inverso +50.0167->+35.0167, com parada automatica normal. Cada movimento
autorizado individualmente/avisado; RADECparados/trackingOff. Trace do inverso
confirmou rS035:01:00 e STOP apenas apos chegar ao alvo. Perfil selecionado
PWA OnStep GPS ja inclui rotador LX200 OnStep no tremoptico; nao foi alterado.
Nao atribuir historico inteiro a perfil/eletronica: causa unica nao comprovada.
Ver docs/ROTADOR-VALIDACAO-20261220.md; clique/gesto no navegador e precisao
mecanica na montagem ainda requerem validacao. Nenhum novo movimento semconfirmacao.

Reconexao revelou ready prematuro com angulo antigo10.0167 antesdeatualizar35.0167.
Corrigido gerador: initializing ate primeiro ciclo de polling bem-sucedido.
NativeMount.connect enviaSTOPuma vez e aguarda leitura/prontidao semcancelarpoll
repetidamente. RegressaoPTYcomposicaoprogressiva/reconexaoalterada e fixtureSTOPunico.
BackupPi rotator-ready-20261220-054633 verificado antesdeeditar. Energiareal11.805V,
daemonindependente/protecao9.6Vativos. Firmware/rede/Caddy/INDIoriginal preservados.

Conclusao: buildoffline ePTYcompleto passaram(ACK20.55ms), incluindo posicao
progressiva e reconexao comanguloalterado. Desconexao tambem corrigida: aguarda
Offfrescoate6s emvezdeerroimediatoporcachestale. Drivervalidado instalado ehash
do processo conferido; pontepropria reiniciadaociosa. Ciclo REALdisconnect/connect
passou, angulo35.0167/ready/parado/trackingOff, semnovosalvos. Energia11.811V/idle/semerror.
Backupbinario/unidade rotator-ready-installed-20261220-054952.

Incidente duranteativacao: FIFO/tmp/indiFIFO ausente, seletorproprio recusou.
Tentativamanualporfdapagado foiinadequada e fezservidorencerraraoreabrirocaminho;
NAOREPETIR, precedenteCAMERA-VALIDACAO-REAL.md. WebManagerOnstepXsemLabels nao
iniciouprocessoapesarmensagemsucesso. Restaurados FIFOvalido e processoINDI
commesmosparametros/4driversreais, semalterarservicosoriginais/perfis/firmware.
Todosiniciaramdesconectados; depoisOnStepreconectadapelaponte evalidadaociosa.
Receitas/limites emdocs/ROTADOR-VALIDACAO-20261220.md. Servidororiginal foi
restaurado, naoafirmarqueoprocessonuncareiniciou; configuracoespreservadas.


## 20/12/2026 - Zero explicito do rotacionador

Usuario aprovou botao Definir posicao atual como 0 graus no Enquadramento,
separado de Confirmar rotacao (alvo0 move). Dialogcentral comCancelar/Definirzero,
aviso semgiro eque rZ pode liberar estacionamento doAXIS3. Exigehardwareconectado,
driverReady/capacidadeSYNC, habilitacaoexplicita,epoch,confirmacaoDEFINIR ZERO,
montagem/rotadorparados, trackingOff, semcaptura/live/operacao/shutdown.
PWA->SYNC_ROTATOR_ANGLE=0; driverisoladoaceitaapenaszero, consulta rTparado/semD,
envia rZ uma vez e verifica GE00/rGzero/rTparado. SemrC/hR/ABSangle/GOTO.
Retornosincerto nao temretentativaautomatica; erroexplicitado. Sucessodesabilita
movimento e zera planejamento apenasaposconfirmacaodo backend. O zero nao e
HomingHall nem determinacaoautomatica de orientacaofisica.
BackupPi rotator-zero-20261220-060527 antesdasalteracoes. Testesusamfakes;
naoexecutarzero ou movimento real semnovaautorizacao especifica.


Entrega validada: drivercompilado/PTYesolada comrZuma vezsomenteaposSYNCexplicito,
rejeicaodeSYNC45 eausenciaderZemstartup/reconexao; testesbackend/API noPi e
modalNodecancelarsemPOST/confirmarepoch passaram. HTTPfixtureWindows apresentou
WinError10053 emexecucoesposteriores; mesmofixturepassouintegralmentenoPi.
Driverimplantadoocioso, hashprocessoigualbinariovalidado. CapacidadezeroSupported
realconfirmada, semPOSTrealrotator-zero e semnovosalvos. Leituraposreconexao0graus;
ultimaposicao35era dasessaoanterior, naohaamostraprevia aestaativacaoparaatribuir
quando mudou. NenhumrZrealfoienviadopeloagente. Energia11.825V/idle/semfalha.
Backupbinario rotator-zero-driver-20261220-060854. Uso/limitesdocs/ROTADOR-ZERO.md.


Fechamento: corrigido descarteintermitente derZ causado porflushintermediario;
SYNCagora e transacaounica com mutex, filaordenada, leitura delimitada/limitada
etempo monotonic, semflushentre rZ e GE/rG/rT. DuasregressoesPTYconsecutivas
passaram(18.51/20.61msACK), incluindo rejeicaozerodurantemovimento e semrZauto.
Binariofinalimplantado/hashconferido, conectadopronto/parado, leiturareal0graus;
agente nao enviouPOSTzero nemrZreal. Energia11.815V/idle. Backupantesdaultima
substituicao rotator-zero-transaction-20261010-042756 (RTC semGPS; sessao20/12).

## 20/12/2026 - Interface limpa e comandos diretos dos motores

Autorizacao do usuario substitui as etapas manuais de ARM/desbloqueio da PWA:
montagem conectada e pronta permite ajustar e executar. Removidos checkbox de
motor livre, Habilitar rotacionador, Habilitar teste e Habilitar montagem.
Abrir painel/conectar continua passivo, sem GoTo, tracking ou giro automatico.
NativeMount conserva leitura atual, epoch/cancelamento, limites, gates, erro
da controladora, captura/Live View e watchdog/parada. GoTo/Park/limites Ekos
usam conexao atual; comando enfileirado vincula owner/device e rejeita troca.
Endpoints ARM antigos ficam apenas para compatibilidade, sem uso pelo frontend.
Zero mantem sua confirmacao de referencia, sem desbloqueio previo. A regra de
confirmacao individual para testes fisicos do agente permanece obrigatoria.

Reticulo incorporado ao centro do campo, sempre visivel com o enquadramento;
sem botoes Reticulo/Coordenadas no dock. AR/DEC de alvos preservadas. Localizacao
GPS preferencial; entrada manual centralizada no alinhamento polar, e GoTo
reutiliza esse local preparado se nao houver GPS. Removidos avisos permanentes
de implementacao, qualificadores REAL e redundancias; mantidas instrucoes de
ajuste polar, indisponibilidade e alertas de erro. Focador segue indisponivel.

Backup verificado no Pi: interface-direct-controls-20261220-094237 (132 arquivos
proprios de frontend/testes, controles e registros; sem catalogos no Windows).
Testes Python de movimentos/rotador/API/canal/GoTo/polar passaram com fakes.
Astropy alertou sobre IERS antigo nos tempos sinteticos; nenhuma alteracao de
indices/relogio/GPS ou download executado. Sintaxe JS e assets passaram.
Edge 900x410 DPR2.75 e desktop1366x768: frontend local, TODOS pedidos da ponte
interceptados; reticulo, ausencia de unlocks, Girar/setas/GoTo diretos, campos
manuais polares e bloqueio desconectado verificados, zero erros JS, nenhum
pedido de equipamento escapou. Nenhum movimento, zero, captura ou tracking
real executado nesta etapa. Versoes JS atualizadas para invalidar cache.


Implantacao concluida: ponte propria recarregada somente apos confirmar ausencia
captura/live/movimento/tracking/medicao polar preparada. Arquivos HTTP servidos
conferidos contra copia noPi, incluindo index/app/rotador/montagem/catalogosJS.
Estado real consultado somenteleitura: linkidle/semerror/conectado/driverReady,
controle de rotador disponivel sem ARM; monitor energiaidle/semerror,11.808V.
Nenhum teste fisico, GOTO, giro, tracking, zero ou captura executado pelo agente.
Firmware/servicos originais/Caddy/rede e arquivos nao rastreados preservados.

## 20/12/2026 - Arvore de capturas unificada

Corrigida a separacao que mostrava somente diretorios na arvore e remetia os
arquivos a uma lista abaixo. A mensagem Sem subpastas/arquivos listados abaixo
era incondicional quando nao havia diretorios, mesmo sem verificar arquivos.
Consulta somente leitura da pasta da referencia confirmou 4 arquivos e nenhuma
subpasta, extensoes CR2/ESQ/JSON; nenhum conteudo de imagem foi aberto.

Agora arquivos aparecem dentro da propria pasta, com icone/nome/tamanho,
selecao e protecao de arquivos em captura. Removidos introducao, rodape e lista
duplicada; uma unica area de rolagem usa o espaco disponivel. Pasta vazia apenas
para resposta com entries vazia; erro tem Tentar novamente. Caminho navegavel,
atualizacao preserva expansoes e limpa selecao antiga. Detalhes em dialogo
central, original/ZIP/previa/solve/polar mantidos sob acao do usuario. Abrir ou
inspecionar nao dispara download. Nomes usam textContent; respostas antigas
nao alteram paineis novos. Cache isolado por abertura/atualizacao.

BackupPi files-tree-20261220-100644 verificado antes de editar. Edge mobile
900x410/DPR2.75 e desktop1366x768 passaram com todos pedidos da ponte simulados:
arquivos na raiz/folha, pasta vazia, retry, selecao, captura ativa, nomes HTML
inofensivos, dialogo e expansoes apos atualizar. Assets e sintaxe passaram.
Somente frontend e testes/documentacao; backend, servicos, capturas e hardware
permanecem inalterados. Monitor de energia idle/11.811V na leitura inicial.

## 20/12/2026 - Enquadramento fixo no centro

Nova orientacao do usuario substitui o posicionamento livre do campo do sensor:
retangulo sempre no centro da area visual, com ajustes apenas de campo focal e
rotacao. Retirados Ajustar composicao/Apontar para este enquadramento do painel.
Entrada antiga beginPlanning(field) redireciona para ajuste de rotacao, sem modo
de arraste; posicao celestial antiga nao desloca o retangulo. Centro para legado
GoTo do campo vem do centro atual da vista. Mosaico mantem arraste/rotacao da grade.

Campo/reticulo ocultos fora de planetario e Live View, inclusive foto salva/JPEG;
painel recolhido e botoes de enquadramento indisponiveis nesses outros contextos.
CSS impede flash e interceptacao invisivel; observador de modo sincroniza estado.
Live View usa camada de enquadramento visivel sobre o video e geometria atual
da imagem, sem alterar stream/captura. Angulo nao acompanha movimento do fundo.

BackupPi fixed-framing-20261220-101840 verificado antes de editar. Edge mobile
900x410/DPR2.75 e desktop1366x768, todos pedidos da ponte interceptados: centro
fixo apos pan/posicao antiga, focal altera tamanho, toque unico nao desloca,
dois dedos giram sem POST, transicoes ceu/live/foto ocultam/restauram corretamente.
Controles diretos anteriores e bloqueio desconectado tambem passaram; zero erros
JS, assets e sintaxe validos. Nenhum motor, zero, captura ou Live View real iniciado;
apenas frontend/testes/documentacao, sem mudar backend ou reiniciar servicos.


## 20/12/2026 - Foco em desenvolvimento (ainda nao implantado)

Backup Pi focus-ekos-20261220-103350, 9 arquivos verificados. Novos modulos
focus_control.py/focus_watchdog.py e focus-ui.js locais: foco por passos limitado,
medicao HFR/autofoco nativo Ekos multitrain, calibracao persistente em run/,
curva e cancelamento. Ponte readonly_api.py preparada para /pwa/bridge/focus.
Fixtures verify-focus.py e assets passaram; API/watchdog Linux e browser ainda
precisam conclusao/verificacao. NAO implantado/reiniciado, nenhum motor/captura.
Alimentacao real idle/11.803V na ultima consulta. Branch desenvolvimento.
Contrato Focus nativo e trens opticos consultados somente leitura. Focador
anunciado LX200 OnStep; posicao0/max100000 nao sao limites fisicos calibrados.
Usuario informa dificuldade de obter estrelas e pergunta por fotografia diurna:
proxima extensao deve avaliar contraste/textura/bordas em imagens diurnas,
separada do HFR estelar; uma foto isolada nao prova foco otimo. Busca por varias
posicoes, alvo fixo distante/texturizado, exposicao constante e deteccao de quadro
sem textura/saturado. Validacao final astronomica e folga/curso fisico pendentes.
Antes de publicar esta etapa, revisar gate/stop, watchdog e contrato nativo,
exposicao/folga ainda herdadas do perfil Ekos, finalizar fixtures e testes browser.


## 20/12/2026 - Painel de foco e avaliacao diurna entregues

Continua a etapa anterior: foco externo OnStep, independente da marca de camera.
Backend focus_control.py/FOCUS D-Bus multitrain, limites calibrados privados,
passos manuais, medir HFR/autofoco estelar e curva. Nenhuma posicao/curso fisico
presumido e nenhum zero/homing automatico. Abrir painel apenas GET.

Novo focus_daylight.py mede gradientes suavizados de pixels sem stretch, ROI
central25/50/80%, FITS/RAW/JPEG/PNG. Pode analisar foto salva sem camera/motor.
Busca diurna:9 pontos grossos, ate5 finos, nova foto de confirmacao; exposicao
fixa e FITS atraves do adaptador existente, alvo foco-diurno. Curso nao se amplia.
Imagem sem textura/escura/saturada, iluminacao/resolucao alterada, curva plana,
pico externo ou confirmacao divergente sao inconclusivos. Falta de pico ou quadro
invalido retorna ao inicio. Indice relativo, nao porcentagem/garantia de infinito.

Watchdog separado por operacao com handshake, EOF/timeout/SIGTERM apenas abortam
foco; stop HFR mira owner KStars unico. Gate conserva exclusividade ate limpeza,
STOP prioritario, cancelamento no power prepare. Marker privado focus-active.flag
conserva bloqueio apos interrupcao; permite reconexao, mas nao novo movimento,
ate revisar parada. Configuracao run/focus-settings.json nao vai Git.

BackupPi focus-daylight-20261220-144657,8arquivos verificados antes desta rodada;
backupanterior focus-ekos-20261220-103350,9arquivos. Sem pacotes/firmware/rede/Caddy
ou servicos originais alterados. Apenas ponte propria recarregada apos confirmar
ociosidade nativa, camera/live/motores/parcialpolar. HTTP index/app/focus-ui/CSS
conferidos por hash. Energia daemonidle/11.832V na validacao, monitor preservado.

Fixtures foco/diurno/busca/watchdog/API/readonly/mountlink/rotador/mountAPI/camera/
powerAPI/assets passaram noPi com equipamentos mockados e imagens sinteticas.
Edge mobile900x410DPR2.75 e desktop1366x768: configurar, passos, HFR, analise diurna,
busca FITS e bloqueio desconectado passaram; todos pedidos de equipamentos
interceptados. Regressao enquadramento/toques/controlesdiretos tambem passou.
Nenhum disparo, movimento, foco fisico ou conexao de equipamento iniciado.

Estado real atual: Ekos ocioso/desconectado, moduloFocus nao publicado nesta
sessao; contrato nativo foi lido na rodada anterior. Ponte focus idle/activefalse,
semcalibracao; faltacanalINDI e mostrada na UI, nao como valor ficticio. Depois de
instalar motor: calibrar curso/direcao/folga, validar capturas FITS e movimentos
presencialmente. Exposicao/algoritmo/folga estelares ainda sao do perfil nativo,
nao todos expostos naPWA. Sem afirmar operacionalidade fisica antes dos testes.
Uso/limites/dependencias em docs/FOCO.md. Desenvolvimento e GitHub unicamente
branch desenvolvimento; dados pessoais/diagnosticos reais ficam privados.


## 20/12/2026 - Preparacao do teste fisico de foco STM 55mm

Usuario confirmou motor de quatro fios em E0, passos por volta desconhecidos,
lente EF-S55-250STM fisicamente55mm, lata Tek Bond a90-95cm da frente da lente.
STM especifica minima0.85m; alvo mantido, usuario nao pode afasta-lo. Nenhum
movimento de foco/RA/DEC/rotador foi enviado; PRIMEIRO movimento ainda depende
confirmacao especifica (regraAGENTS). Nao gravar limites mecanicos inventados.

Pi/usuario astroberry confirmados viaSSHdireto. Bluetooth ONSTEPX existente
conectado, driver demorou a inicializar, depois pronto/parado/trackingOff.
KStars sofreu SIGSEGV ao inicializar perfil compartilhado; original service
reiniciou automaticamente6vezes, agente NAO reiniciou unidade original. GDB
existente confirmou pilha de chamada QtDBus (sem simbolos/argumentos), memoria
nao extraida. Servicos proprios de ponte/telemetria pausados temporariamente
para isolar getters, depois restaurados. Nao instalaram pacotes/firmware.

Perfil ativo Primary/id8 tinha camera--. Apos backupSQLite privado/integrityok,
associada Canon conectada pela API nativa OpticalTrain.setCamera, inicializado
Capture.findCameraPosition(Primary,true), sem disparo ou autofocus nessa acao.
Capturas atuais/nativegetter retornam camera correta; contador de reinicios
permaneceu6 depois de restaurar coletores e realizar captura.

Corrigidas consultas de trens historicos: GPSidle usa somente OpticalTrain
exportado na sessao; Camera.Bus.mainCameraDeviceName valida so trens ativos.
Telemetria nao consulta status/fila/jobs de Capture sem verificar widget
principal por lookup somente leitura. Regressao inclui perfil sem camera e
nao consulta nomes historicos. Precisa continuar observando estabilidade;
pilha semsimbolos nao identifica sozinha qual getter nativo falhou.

Uma foto real de referencia autorizada:1/125s ISO100 RAW/FITS,4752x3168, somente
RAM/Pi, alvo tek-bond-55mm-referencia. Muito desfocada, letras nao distinguiveis;
metricainconclusive/no-texture, brilho medio0.0293, saturacao0. Foto preservada
nas capturas; fila propria concluida limpa antes da recarga, sem apagar imagem.
Nome/data dos arquivos usaRTC10/10/2026 enquantoGPSsemfix; nao ajustar relogio
manual/NTP nem interpretar esse timestamp comoUTCconfiavel. PreviaWindows
pequena temporaria apenas para inspecao visual, nao Git/backup.

Nova aproximacao nudge:1-10passos por clique, direcaoexplicita, watchdog2s,
limites anunciados da controladora (NAO calibracao da lente), mesmos guards/gate/
marker/parada. Funciona sem config salva; nao redefinezero, nao persiste curso.
UI manual usa nudge antes de calibrar; autofoco continua bloqueado ate janela
validada. Testes fakes verificam10max/2s/configausente, API/Edge mobile/desktop,
Camera compat/telemetria/GPS passaram; nenhum nudge real executado.

BackupsPi verificados: focus-startup-20261010-042058 (GPShelper/test/context),
focus-camera-init-20261010-042950 (fontes/camera/telemetria/testes eSQLite0600),
focus-nudge-20261010-043508 (9arquivos). DatasbackupRTCnaoconfiavel, sessao20/12.
Alimentacao11.81-11.83V/daemonidle observada continuamente, protecao9.6V intacta.
Proximo: confirmar usuario para10passosFora na velocidade atualOnStep, parada
solicitada no limite2s; observar fisicamente antes de novos passos/fotos. Depois
avaliar direcao/folga e aproximar foco antes de propor janela curta de busca.


## 20/12/2026 - Live View sem dependencia de relogios iguais

Usuario reportou Live View parado durante preparacao do foco. Diagnostico:
camera pronta/armada, videoOffsemerror; reaberto e JPEG real30fps confirmado.
Depois identificada causa de quadro oculto naUI: Windows20/12/2026 ePi10/10/2026
semGPSfix. live-ui.js comparava Date.now(browser) com frameTime(Pi), rejeitando
video novo por diferenca de relogios. Diferenca medida, nao apenas presumida.
Nenhum relogio/NTP/GPS/PPS/rede/servicooriginal modificado.

LiveReceiver agora guarda instante monotonic porquadro, calcula frameAgeMs noPi,
frame() entregaJPEG soenquantoidade<5s. frameTimeUTC mantido comometadado, nao
criterio de frescor. Streamingusa mesmaidade; UI soma idadePi+tempo derequisicao
localmonotonic e usa performance.now para timeout. Cache live-ui invalidado no
index. Regressao prova video visivel com PiUTCpassado/futuro eclockbrowsermudando,
quadros realmente antigos ocultos e recuperacao quando chegam novos.

BackupPi verificado live-monotonic-age-20261010-050128,6arquivos (RTCantigo).
Fixtures live-clock/live-and-files/live-fps passaram noPi semhardware; Edge
mockado passou, todasrotasequipamentos interceptadas. Video real reaberto sem
capturas/motores:JPEGs confirmados,31fps janela inicial/~30fps, idade2.24ms.
Ponte propria recarregada somenteaposlive-stop explicito eociosidade de camera,
foco/montagem/polar/align; video reaberto depois. Na primeiraamostra1s ainda
semquadros; testecomconsumidor aguardouwarmup e confirmou4JPEGs reais.

Watchdog15s semconsumidor e comportamentojaexistente: consultarstatus nao conta
comovisualizacao; semstream/frame ovideoexpira. Usuario precisa atualizarPWA
(CtrlF5desktop) eabrirLiveViewpara conectarvisualizador; naocompensa isso mantendo
video semcliente artificialmente. Validacao visual noChromeusuario ainda pendente.
Bateria11.79-11.81Vidle,protecaointacta. Nenhum foco/RA/DEC/rotador movido; primeiro
nudge10Fora continua aguardando confirmacao especifica. Guard atual de foco ainda
bloqueia Live View; para ajuste manual comvideo simultaneo sera preciso adequar
esseguard com ownership/operacao preservados, nao prometer o fluxo ja funcional.


## 20/12/2026 - Verificacao de captura RAW versus previa FITS verde

Usuario contestou tomverde (naohaesseverde noambiente) eautorizou repetirfoto.
Mantidosfocoparado,55mm,ISO100,1/125s. Uma nova exposicao real NativeRAW/CR2,
salva somentePi/RAM semcartao, alvo tek-bond-55mm-validacao-cor. Driver confirmou
RAW completo; extraido JPEGincorporado pela camera ecomparado coma previaRAW
LibRaw/rawpy.use_camera_wb. Ambos mostram tonsrosados/acastanhados, semdominante
verde anterior; continuam muito desfocados, letrasTekBond nao distinguiveis.

Diagnostico daMESMAfoto: pixels raw_image_visible reempacotados em FITS/BayerRGGB
somenteemmemoria, passados pelo ImagePreview.decode atual, reproduzemverde.
FITSoriginal2D uint16/4752x3168 tem somente BAYERPAT RGGB/ROWORDER TOP-DOWN como
metadadoscor, semWB/matrizcor. RendererFITS calculaRGB2x2 eaplica stretchglobal,
semprocessamentodecor equivalentea RAW/JPEGcamera. Logoverde nao comprova cena
verde nemarquivo deoutracamera: eefeitodaprevia. Naopromover esseRGBcomo cores
reais. Correcao do rendererFITS aindaPENDENTE; nestarodada naoalterado codigo
nemcorrecaocosmetica/grayscale aplicada. RAWoriginal eFITSanterior preservados.

CR2novo4770x3178,white13433,black~1024,cameraWB disponivel. Diferenca de recorte
versusFITS nao foiassumida comocorrupcao. JPEGincorporado eprevia reconstituida
somenteem run/focus-color-validation/ noPi (privado/ignorado), originais nas
capturas. Previews pequenas temporariasWindows inspecionadas e removidas; nao
copiarRAW/catalogos/backup paraWindows nemcommitarimagens/metadata pessoal.

Nao houve comandos a foco/RA/DEC/rotador ou novosservicos/restarts nesta rodada.
Livejaestavainativo noinicio,errohistorico live-expired; nenhuma sessaoativa foi
interrompida. Nova capturaNative concluida permanece owned pelo processo atual;
antes de eventualrecarga da ponte, limparsomente suafila concluida com camera/
clear (preservararquivos), como na rodadaanterior. Monitorenergiaidle/~11.8V.
Proximopasso fisico continua pendente deconfirmacao individual para10passosFora
na velocidadeOnStep,watchdog2s. Analisecor nao autoriza movimento implicitamente.


## 20/12/2026 - Camera independente apos novo boot

Usuario perguntou porcamera desconectada. Leitura confirmouPi novo boot (uptime
279s, journalcaptura debootdiferente), CanonpresenteUSBmasCONNECTIONOff; Ekos0/
INDI0, servicoKStarsativoNRestarts0. Causa debootnaoinvestigada/naoatribuida a
bateria oucodigo semprova. Energia11.80-11.81Vidle duranteestaetapa.

Restabelecida SOMENTECanon peloperfil existente PWA CameraUSB (servidorlocal
existente, apenasCCD,autoconnectfalse). SemconnectDevicesglobal e semconectar
OnStep/GPS/motores. DriverpassouaOn,masINDIglobalpermaneceuPending1. Camera.ready
aceitavaapenas2/3 e mascarava camerajaOncomoekos-not-ready. Alterado paraaceitar
1 somentecomEkos2 e todasvalidacoesindividuaisjaexistentes: CCDconectado, camera
real, contratoCapture/trenativoatual/cameraprincipal eSchedulerocioso. Desconectada
continuanegada; naoaumentarpermissoes desimulacao/filas/ownership.

Sessionwait emperfilCCD/servidorexistente agorainicializa e verificaa cameraja
conectada mesmoemPending/Errorglobal; aguarda metadadosCCD, validaowner e marca
partial semconectarosdemais. Reconnect tambemreconhece envioindividual anterior.
Inicializado controleCameraonlynativo porAPI, semalterarperfilDBmanualmente.
Ponte propria recarregada somenteaposcomprovarcamera/fila/video/foco/montagem/
polar/alignociosos. NenhumCapture.start,LiveView.start oumovimento executado.

Fixturesnativecompat/cameracontrol/readonlyAPIpassaram (PendingcomCameraOnaceito,
CameraOffrejeitada, start/reconnect individuais semcomandosglobais). Verificacao
real APIcamera readytrue,errornull,CanonEOS500D,queueInvalid,Livefalse,armedfalse.
Controle de captura permanecedesabilitado ateacao normaldo usuario. Capturas
anteriorespreservadas. BackupPiverificado camera-independent-ready-20261010-041910
(fonteCamera/Session/test/context,RTCsemfix). Fonte/Gitbranchdesenvolvimento.

Perfilnativoatual CameraUSB; antesde retomar focotestE0, preparar perfilcompartilhado
adequadosemconexaoglobal/movimentos. Nudge10Fora aindaNAOautorizadoindividualmente,
nenhummotorfoimovido. CorverdeFITScontinuaBUGdepreviewpendente, naoafirmarcorrigida.

20/12/2026 - Ekos ativo (2), INDI pendente (1), Canon conectada, OnStep/GPSD/
SkySafari desconectados no INDI. Edge via IP recebeu MJPEG 928x616 a ~30 fps
no Pi e pixels visiveis. Usuario relatou tela preta/parada em seu navegador.
Diagnostico compara observedAt com Date HTTP do Pi, independente da data do PC.
Recuperar video alterna para JPEG sequencial desenhado em canvas sem POST,
com contador de quadros desenhados. Automatico em erro ou MJPEG sem dimensoes.
Fixtures de navegador, telemetria e assets passaram. Validacao no navegador
do usuario pendente. Sem movimentos, capturas ou reinicios. Backup verificado
no Pi backups/ekos-display-20261010-042937 (RTC).

20/12/2026 - Canon + OnStep conectadas no INDI, Ekos ativo, INDI global pendente.
O perfil PWA Camera USB nao possui montagem no trem ativo. Falha de coordenadas
no Ekos bloqueava a leitura da camera. Para INDI pendente, validar OnStep
diretamente pelo mesmo KStars, exigindo montagem unica parada e tracking Off.
Sem permissao adicional para GoTo. Anexacao somente leitura com camera habilitada
e ociosa. Conexao > Conectar camera do perfil ativo resolve trem atual, valida
driver CCD e acessorios, conecta somente essa camera e verifica Capture.
Sem trocar perfil, conectar dispositivos globalmente ou alterar o banco.
Testes isolados cobrem as duas ordens e recusas por movimento, driver e owner.
Para foco nativo ainda e necessario o trem com focador PWA OnStep GPS. Sem
validacao fisica do foco, sem autorizar movimento. Backup compartilhado verificado
no Pi backups/shared-camera-20261010-043659, RTC sem fix.

20/12/2026 - Painel Foco manual: posicao, menos/mais e Parar; inicial 1 passo.
Autofoco/analise e busca avancada recolhidos. Duplicar perfil de enquadramento
em Ajustes > Equipamentos preserva original, copia editavel no navegador.
Nao cria perfis de drivers Ekos nem salva limites de foco por distancia focal.
Sem calibracao: apenas 1..10 passos, watchdog 2s. Sem focador no trem ativo
Camera USB, manual verifica trem, widget, OnStep unica parada no mesmo owner,
modulos/INDI ociosos, sem captura ou video. Nao muda perfil. GPS continua com
guarda original. Leitura manual_idle real aprovada com Canon e OnStep, posicao
0 no controlador (nao e zero mecanico). Nenhum movimento, disparo ou calibracao.
Fixtures de foco, GPS, perfis, assets e navegador passaram. Primeiro movimento
fisico ainda requer autorizacao individual. Backup simple-focus-20261010-044304.

20/12/2026 - Conexao > Gerenciar perfis do Ekos. CRUD nativo para servidor
local do Pi e OnStep. Duplicar conjunto gera um perfil novo com um conjunto,
editar escolhe o conjunto principal e preserva os demais. Foco E0 e rotador Z
sao papeis do LX200 OnStep no trem, sem segundo driver. Perfis incompatíveis
ficam protegidos. Perfis locais de enquadramento seguem separados no navegador.
KStars instalado nao expoe CRUD de perfis via D-Bus. Confirmacao explicita para
fechar/reabrir somente kstars-ekos.service ocioso. Validacao em memoria,
backup privado do SQLite e integrity_check antes de commit. Sem INDI global.
Teste temporario autorizado no Pi: criar, renomear/editar e remover, getProfiles
confirmou as tres operacoes. Mesmo processo INDI, perfis originais comparados
com backup. Teste do OnstepX (6 conjuntos) apenas em copia. Original ja tem
focador nos seis, camera associada somente em 55 mm. Servidor gerenciado com
autoconnect no original. Ao salvar pelo editor passa para localhost:7624 sem
autoconnect; duplicar e recomendado para manter a configuracao anterior.
Reanexado PWA OnStep GPS com Canon e OnStep ja On, sem captura ou movimento.
Identificacao do perfil ativo pelo conjunto nativo, preparacao de troca com
confirmacao e inicio manual. Foco com INDI parcial exige Camera, Capture e
OnStep do conjunto primario, montagem e modulos ociosos. Primeiro movimento
fisico ainda pendente de autorizacao individual. Testes CRUD, API, navegador,
foco, assets, sessao passaram. Backups privados native-profiles-20261010-045217,
profile-focus-20261010-050111 e backups ekos-* antes das gravacoes.

20/12/2026 - Foco manual durante Live View. Apenas jog/nudge admitem receptor
proprio ativo, mesmo owner/camera/trem e JPEG recente. Guardas INDI mantem
CCD_EXPOSURE, outro video e outros movimentos bloqueados. Video Busy/On da
camera selecionada aceito apenas na verificacao de foco manual. Autofoco,
medicao e configuracao continuam separados. Painel estreito para nao cobrir
o centro do Live View. Testes de motor apenas simulados, inclusive lock nao
reentrante, passos nos dois sentidos, ownership, captura e video antigo.
Teste no Pi com video real: CCD_EXPOSURE Idle e CCD_VIDEO_STREAM Busy/On,
verificacao nativa passou com foco parado. Sem captura de foto ou movimento.
Backup verificado no Pi focus-live-20261010-051043.

22/12/2026 · Foco em micropassos. Backup no Pi em
backups/focus-steps-20261222-032100. OnStepX 10.30e confirmada pela placa.
Driver isolado compilado e aprovado no PTY em run/focus-check, recarregado
com o INDI original ativo. Bluetooth reconectado, rastreio desligado.
Leituras de 100 micropassos e 200 µm, campo lógico 0 a 25000, taxa 3.
NV de corrente e subdivisão indisponível. Config.h preservado. Não gravar
firmware ou mudar os outros eixos. Ver docs/FOCO.md.

PWA usa ASTROBERRY_FOCUS e ASTROBERRY_FOCUS_MOVE em AXIS4. Zero em memória,
1 a 300 micropassos por ação, Live View manual, dois estágios locais e
confirmação por FITS diurno/estelar. Testes isolados da interface, algoritmos,
API, watchdog, limites, desconexão, cancelamento e driver. Ao retomar,
validar primeiro o movimento físico manual, depois a busca com fotos.
Cada movimento do agente exige confirmação específica de sentido,
micropassos, velocidade e duração. Sem autorização para busca automática.

Na primeira consulta após iniciar a API, aguardar abertura do canal só na
leitura. Comandos não são enfileirados ou reenviados. Confirmado perfil
PWA OnStep GPS com focador LX200 OnStep e câmera Canon EOS 500D. USB
presente, conexão INDI da câmera inicialmente Off. Conexão individual
da câmera pelo perfil ativo bem-sucedida, sem troca de perfil.
Se necessário, usar Conectar câmera do perfil ativo na sessão Ekos.

Teste individual autorizado de foco OUT +40 na taxa 3, com destino limitado
de 100 a 140. PWA recebeu confirmação e parada, INDI convencional 280 µm.
Usuário não conseguiu observar o motor. Não repetir sem nova autorização.
O navegador enviava live-stop ao sair da aba. Em vídeo já iniciado, agora
suspende apenas o consumo local e retoma ao voltar se a transmissão própria
estiver ativa. Watchdog do Pi preservado em cerca de 15 s sem consumo.
Não envia live-start ao voltar, preserva painel de foco em troca rápida.

22/12/2026 · Usuário confirmou funcionamento manual. Com visor em −91,
coordenada interna 9 e limites 0 a 25000, um incremento 10 ficava bloqueado.
Painel mostra a margem restante. Recentralizar na OnStep exige confirmação
explícita na PWA e usa somente Mid da 1.26, FH maiúsculo na 10.30e. Validação
do comando no driver com PTY simulado e da nova leitura em 12500. Nenhuma
redefinição física enviada pelo agente. Backup focus-midpoint-20261222-035039.
O usuário autorizou encerrar o vídeo da PWA e recarregar a API sem alterar
a referência da controladora. O zero relativo em memória reinicia com a API.

## 23/12/2026 · Foco manual por pressão

Toque em −/+ desloca um micropasso. Segurar renova o gesto, com trechos
de até 150 micropassos e parada ao soltar, ocultar ou perder comunicação.
Sem renovação por 550 ms o Pi solicita parada. Ver docs/FOCO.md.
A referência da placa continua exclusivamente manual. Backup no Pi em
backups/focus-hold-20261223-030215. Testes isolados de foco e navegador
passaram, incluindo interrupção, limites e Live View. Falta validação física.
O INDI estava sem responder na porta 7624, com fila cheia. Com autorização,
o Web Manager reiniciou o perfil ativo chamado Simulators que carrega os
drivers GPSD, SkySafari, Canon DSLR e LX200 OnStep. A fila voltou a zero.
O perfil Ekos é separado. Nenhum comando de movimento enviado pelo agente.

Após o primeiro reinício houve novas tentativas repetidas de conexão via
indi_setprop pelo Web Manager e sobrecarga do INDI. Com autorização, salvei
o perfil, os drivers e a lista de remotos no mesmo backup privado do Pi.
No Web Manager desativei apenas Auto Connect desse perfil, mantendo Auto
Start, drivers e porta. Reiniciei astroberry-indiwebmanager.service.
Ao reproduzir em outra instalação, conferir esses dois campos no perfil
que fornece a LX200 OnStep e a câmera. O nome do perfil pode variar.
Pela PWA, conectar o Bluetooth da ONSTEPX e depois a câmera do perfil
compartilhado. No Pi, PWA OnStep GPS reconheceu a Canon e o foco no
Primary. O teste de prontidão manual passou sem giro. Os demais drivers
não são mais conectados automaticamente pelo Web Manager. Conferir após
o próximo boot. O gpsd do sistema é independente do driver GPSD do INDI.

## 23/12/2026 · Continuidade do foco manual

Atualização autorizada para substituir a exigência de recentralização
manual. Ao pedir − ou + na direção de uma extremidade a menos de 300
micropassos, a ponte usa Mid com o eixo parado e confirma o ponto médio.
Preserva o contador relativo e exige nova renovação após a mudança durante
uma pressão. A referência manual continua em Ajustes e autofoco. Respeitar
limites personalizados e bloqueios. Ver docs/FOCO.md. Backup verificado
no Pi em backups/focus-auto-mid-20261223-031950. Testes isolados no Pi
e Edge passaram. Nenhum giro ou ajuste de referência físico solicitado.
Falta verificar com a lente sob observação.

## 23/12/2026 · Incrementos manuais e pressão separados

Após o teste do usuário, leitura interna 12219, relativa −281. O último
destino de 12084 partiu de 12234 e terminou em Alert antes do destino.
Uma parada antecipada também produz esse estado. Sem encoder, não há
confirmação do deslocamento físico. O seletor de foco inicia em 1, permite
10, 100 ou 300 por toque e tem a opção Segurar para pressão contínua.
Removida a distinção por duração do toque. Preservada a recentralização
automática. Backup backups/focus-manual-20261223-033046. Teste no Edge
com a ponte interceptada, sem comandos reais. Conferir o acionamento
presencialmente antes de prosseguir com ajuste automático.

## 24/12/2026 · Foco, perfis e conexão

Driver isolado e API validados com OnStepX 10.30e e 10.30f em PTY.
A PWA voltou a ler o AXIS4 com a 10.30f. O teste físico de foco continua
pendente de confirmação individual. Manter o escopo no foco e nos indicadores.
Os seletores de conexão e edição exibem os perfis utilizáveis. Manter um
perfil compartilhado com a câmera e o foco, com os seis conjuntos ópticos.
As preferências e os backups do KStars e do Web Manager ficam somente no Pi.
Os estados do Pi, da câmera, da OnStep e do foco são independentes.
O diagnóstico continua mostrando o estado agregado do INDI.

## 24/12/2026 · Leitura de foco e indicador de conexão

Reproduzidos HTTP 429 durante consultas paralelas e falso alerta no fim
de um movimento em porta virtual. O driver relê posição e estado quando
a primeira leitura parada diverge do destino aceito. A API reserva consultas
e comandos manuais de foco, com parada e liberação prioritárias. O indicador
do Pi confere a saúde da ponte quando a leitura da montagem falha.
Testes isolados nas versões 10.30e e 10.30f, API, navegador e leituras
simultâneas passaram. Mantidos o perfil e os seis conjuntos. Sem teste
físico de movimento ou captura nesta correção. Falta a validação manual
com vídeo e a lente sob observação. Não movimentar sem autorização individual.

## 25/12/2026 · Leitura de foco após atualizar a OnStepX

O driver da PWA validava apenas 10.30e e 10.30f, deixando a propriedade
de foco sem escala na 10.30h. Agora verifica o eixo, a escala, os limites
em duas unidades, a posição e o estado lido. O painel conserva a leitura
se o Ekos perder os conjuntos ópticos e bloqueia os ajustes nessa condição.
Testes isolados com 10.30e, 10.30f, 10.30h e uma versão fictícia incluíram
respostas incompatíveis. O teste do navegador cobriu a recuperação do painel.

Após a recarga autorizada da API e do driver isolado, a ONSTEPX reconectou
por Bluetooth. Ekos ativo no perfil OnstepX, seis conjuntos preservados.
Seis consultas válidas ao foco e painel verificado no Edge apenas por GET.
Posição 0, taxa 3, escala 2 µm por micropasso e faixa de 0 a 25.000.
A escala difere do trecho de configuração apresentado. Ver docs/FOCO.md.
A câmera estava indisponível e o controle de apontamento não estava pronto.
O servidor INDI original foi preservado. Nenhum movimento, captura ou ajuste
de firmware nesta correção. Testes físicos exigem autorização individual.

## 26/12/2026 · Ajuste manual sem a Canon

O Ekos falhou ao iniciar o perfil OnstepX sem a DSLR e deixou o módulo
de foco indisponível. O ajuste manual agora usa o canal INDI da OnStep
com as verificações descritas em docs/FOCO.md. Medição por captura e
autofoco ainda exigem câmera e Ekos. Backup conferido no Pi em
`backups/foco-direto-20261226-031929-xu0Cvw`. Somente a API foi recarregada.
Seis testes Python, teste de navegador isolado e verificação de assets
passaram. Na PWA do Pi, Edge confirmou por GET a posição 0, os dois sentidos
habilitados e o autofoco desabilitado. Nenhum movimento ou disparo físico.

## 27/12/2026 · Renovar pareamento após atualizar a ONSTEPX

Painel Bluetooth com Esquecer dispositivo e Parear novamente. Desconectar
antes de confirmar. O Pi remove só a ONSTEPX selecionada. Na renovação
busca e pareia o mesmo endereço, sem conectar a montagem automaticamente.
Se a redescoberta falhar, usar Buscar e Parear. Backup verificado no Pi
em backups/bt-20261228-014445-SEQU1G. API e serviço astro-mount-link
recarregados ociosos. Vínculo preservado e API reassociada ao Ekos ativo.
Testes de seleção, HTTP, proteção de parada e Edge com dispositivos fictícios.
Validação de remoção física pelo painel pendente. Nenhum movimento enviado.
Foco com ACK Ok e posição relativa +150 antes da recarga. A escala de
2 µm por micropasso continua divergente do trecho do Config.h. Corrente
e subdivisão efetivas não disponíveis. A leitura não confirma giro da lente.

## 29/12/2026 — Preparação para o primeiro teste estelar

Usuário corrigiu a ordem dos fios do motor de foco e regravou a OnStepX.
Diagnóstico KY-040 separado da PWA. No Pi, Power Control com leitura real,
ONSTEPX pareada e SPP canal 1 anunciado, sem abrir conexão de controle.
O firmware pode iniciar rastreio ao conectar. Validar presencialmente.
Canon ausente do USB na preparação. Perfil OnstepX, conjunto 55 mm,
Canon EOS 500D e LX200 OnStep no foco e na montagem, sem autoconexão.
Unidade legada astro-pwa-backend sem uvicorn, separada da API atual.

Medição de HFR e FWHM com uma estrela, inclusive em arquivo salvo sem
acionar equipamento. Busca automática exige pelo menos três estrelas.
Testes isolados no Pi e Edge sem hardware. Ver docs/FOCO.md.
Pendentes conexão da sessão, escala de foco lida da E4, foto real e teste
manual supervisionado. Não mover motores sem confirmação individual.
