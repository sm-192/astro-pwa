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
- Botões “Usar localização GPS3D” em montagem e polar só copiam campos. Exigem
  fix3D recente e altitude elipsoidal. Não submetem formulários, armam dispositivos,
  capturam ou iniciam GoTo/PAH. A cópia não acompanha mudanças futuras: revisar
  antes de preparar/mover. Guardas de KStars/local/horário/limites continuam ativos.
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
