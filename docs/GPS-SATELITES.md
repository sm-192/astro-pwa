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
envia DEVICE, inicia/reinicia gpsd ou interfere no INDI. Guarda apenas contagens,
modo do fix e tempos monotônicos em memória; não armazena/publica coordenadas,
horário do GPS, identificadores de dispositivos ou relatórios brutos.

SKY fornece satélites e o indicador `used`; gnssid/svid (ou PRN legado) evitam
duplicar bandas do mesmo satélite. Se não houver lista, nSat/uSat podem fornecer
contagens. TPV fornece mode, sem usar status de posição simulada. Dados vencem
em 15 segundos, inclusive o fix, e somem ao perder conexão. Mais de um receptor
recente produz estado indisponível em vez de somar equipamentos diferentes.

Protocolo: [documentação oficial gpsd JSON](https://gpsd.gitlab.io/gpsd/gpsd_json.html).
Neste indicador, mode é somente estado informado; não certifica precisão ou hora
nem sincroniza automaticamente o observador do Stellarium/KStars ou a montagem.

## Autorização presencial pendente

O usuário condicionou testes/leitura reais à confirmação de que o GPS conectou.
Por isso, **nenhuma assinatura gpsd começa enquanto não existir**
`~/astro-pwa/run/gps-monitor.enabled`. O arquivo não foi criado nesta entrega.
A rota retorna `awaiting-authorization` sem abrir socket. Depois da confirmação,
o operador poderá criar esse arquivo no Pi e verificar os dados. Não é preciso
reiniciar a ponte para ativar; remover o arquivo interrompe a assinatura em até
cerca de dois segundos, limpa o estado e bloqueia novas leituras.

O arquivo é uma trava operacional local, não autenticação de usuários. Não há
botão HTTP para habilitá-lo, não é versionado e não deve ser criado por testes.
Ao habilitar, a contagem começa quando uma página visível consulta a rota.
Atualização visual a cada cinco segundos, sem consultas do navegador em segundo
plano. Sem dados válidos, nunca mostrar números fictícios.

## Verificação

`tests/verify-gps-status.py` testa autorização, contagens, duplicação de bandas,
expiração, desconexão e privacidade com transporte falso. `verify-gps-ui.cjs`
testa os estados DOM sem rede. `verify-readonly-api.py` usa monitor substituído,
HTTP loopback isolado e valida origem, caminho e ausência de comandos POST.
Esses testes não validam o GPS físico nem o sinal da antena.

Correção do esclarecimento anterior: o usuário informou **GPIO14/15**, equivalentes
aos pinos físicos **8/10**. A sugestão anterior de corrigir pinos físicos 14/15
foi baseada numa informação posteriormente corrigida; não prescrever troca de
fiação sem conferir TX/RX cruzados e GND. Diagnóstico real permanece pendente.
