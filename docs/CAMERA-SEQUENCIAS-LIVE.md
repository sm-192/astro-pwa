# Sequências longas, ISO e Live View — 26/11/2026

Continuação da validação real com Canon EOS 500D por USB, sem cartão. Todos os arquivos de teste foram preservados no Pi. Nenhum comando de foco, montagem ou rotacionador foi enviado.

## Capturas verificadas

- **3 × 60 s, ISO 800:** três RAWs, todos com ExposureTime=60,0 s e ISO=800 no EXIF. Contador 0/3 → 1/3 → 2/3 → 3/3, preview do último frame confirmado e finalização ociosa. Cerca de193,5 s incluindo transferência. Pasta `teste-pwa-3x60-iso800_26112026/light/20261126-093133-a09270` e relatório `validacao-3x60.json`.
- **ISO 100 e 1600:** capturas de0,5 s confirmadas no EXIF após a correção subsegundo. Os primeiros testes com Force BULB ligado registraram1 s; foram preservados como diagnóstico, não como teste aprovado.
- **90 s, ISO 1600:** RAW com90,0 s no EXIF após reconexão câmera-only; o usuário observou obturador aberto, fechamento e visor normal. Pasta `teste-bulb90-acompanhado_26112026/light/20261126-100239-d43579`, relatório `validacao-observada.json`.
- **Transição automática0,5→60 s:** ISO100 no curto e1600 no longo, RAWs com0,5 s e60,0 s no EXIF. Restauração, reconexão e reaplicação do modo executadas pela ponte, sem intervenção manual. Pastas `teste-restauracao-final-05s_26112026` e `teste-restauracao-final-60s_26112026`.
- **Foto depois do Live View:** RAW de0,5 s e ISO1600 confirmados no EXIF; leitura Rawpy4770×3178, preservando resolução completa.

O driver desta instalação mantém estado interno que pode não acompanhar a propriedade exibida ao alternar preset e Bulb. Testes intermediários de90 s não entregaram o RAW esperado; um deles acabou recebendo FITS928×616 após longa espera. Esses artefatos e os relatórios de falha foram preservados. Não aceitar esse FITS como prova de uma captura RAW de90 s. A causa interna exata do binário instalado não foi comprovada; a recuperação câmera-only foi observada e testada.

## Ajuste de exposição e recuperação

Quando o driver oferece `CCD_FORCE_BLOB` e presets, exposições menores que1 s usam exclusivamente os tempos anunciados. A PWA fornece sugestões no campo e rejeita tempos não oferecidos, para não apresentar uma duração que a câmera arredondará silenciosamente. Câmeras sem esse controle mantêm seu fluxo normal.

A ponte desliga Force BULB antes do lote curto, guarda a preferência original e aguarda confirmação, sem repetir o comando. Ao limpar/liberar o lote, ou antes de passar a uma exposição longa, restaura a preferência, reconecta **somente a câmera** e reaplica o ajuste ao novo contexto gphoto. Essa recuperação exige fila inativa, driver ocioso e Live View parado; é bloqueada se houver captura ou streaming. Não reinicia INDI, KStars ou os outros equipamentos.

A seleção usa `setSwitch(elementoDesejado, "On")` e `sendProperty`, respeitando OneOfMany. KStars pode rejeitar a tentativa de colocar explicitamente o outro elemento em Off. A propriedade é lida novamente por até2 s; sem confirmação, não há disparo.

Preview automático também confere o formato esperado: um lote Native/RAW não usa um FITS inesperado como foto confirmada. O contador continua identificado como leitura do Ekos; a interface avisa quando o arquivo esperado não foi confirmado.

## Botão Live View

O botão fica na lateral direita, no lugar do antigo rótulo EKOS/Preview. Sem câmera habilitada, abre o painel e pede habilitação; não arma automaticamente. Durante captura fica indisponível. Ao exibir o vídeo, passa a Parar Live, e o disparador permanece bloqueado.

O acesso dentro do painel Câmera foi mantido. Trocar de uma foto para Live View limpa o preview anterior, preservando a proporção da imagem. Parar, voltar ao planetário ou ocultar a página encerra o streaming próprio. Se a página for ocultada enquanto o início ainda está em andamento, a parada aguarda o comando terminar e cancela a exibição pendente. Não assume nem interrompe um streaming iniciado por outro controlador.

O Pi mantém watchdog por ausência de solicitações de frames. Encerramento por inatividade é explicado no painel. Não há vídeo simulado nem gravação de vídeo em disco.

Validação física no navegador Edge mobile emulado: botão da lateral, habilitação explícita, frames reais928×616 com contador avançando, disparador bloqueado durante vídeo, parada/reinício, retorno ao planetário, ocultação da página e passagem de foto real para vídeo. Frames são decodificados antes de substituir a imagem visível, evitando apresentar uma imagem ainda não carregada.

A perda de rede foi simulada **somente nesse navegador por CDP**, sem alterar Windows, Wi-Fi ou Pi. O backend encerrou o streaming com `live-expired`; depois da restauração da rede do navegador, o Live View abriu novamente e foi parado. O primeiro ensaio usando navegação para about:blank encerrava pelo evento de saída e não comprovava o watchdog; foi substituído por esse teste de rede. O Redmi físico ainda exige revisão manual.

## Verificações e preservação

Fixtures: `verify-camera-short-exposure.py` verifica presets, seleção OneOfMany, confirmação, restauração e reconexão; `verify-camera-native-compat.py` verifica formato e frames confirmados; `verify-live-controls-browser.cjs` cobre habilitação explícita, exclusão durante captura, foto→Live, parada/reinício, planetário, segundo plano e streaming externo/sem suporte, com todos os comandos interceptados.

`verify-live-physical-browser.cjs` aciona Live View real e exige `ASTROBERRY_PHYSICAL_CAMERA_TEST=YES`. O teste pode receber `ASTROBERRY_PHYSICAL_PREVIEW_PATH` para verificar a transição de uma foto real. Nunca incluir esses testes físicos em regressão automática sem autorização presencial.

Backup verificado no Pi: `backups/camera-long-live-20261126-093047`, incluindo fontes, notas e configuração original da câmera. Nenhum pacote, binário de driver, Caddy, firewall, rede, serviço original ou service worker foi alterado. A configuração Force BULB da câmera pode ser temporariamente ajustada e restaurada pelo fluxo descrito. Arquivos, backups e resultados anteriores foram preservados.

## Qualidade nativa e ampliação eletrônica

A ponte não reduz mais o vídeo para1600×1200 nem recomprime um JPEG recebido da câmera. JPEGs válidos são encaminhados com seus bytes originais; streams RGB/RAW8 usam JPEG qualidade95 sem subamostragem de cor, preservando dimensões. Permanecem os limites de segurança de8 megapixels e24MiB por frame. A resolução recebida aparece ao lado do contador de frames.

Na EOS500D conectada, o driver oferece somente uma opção de tamanho do Live View, Large. O campo completo foi medido em928×616; também foram recebidos frames944×632 durante os ensaios de ampliação. Isso não oferece vídeo HD do campo inteiro. Capturas RAW mantêm sua resolução completa. A PWA pode receber streams maiores de outras câmeras dentro dos limites, mas esses modelos ainda precisam de validação física.

Quando o driver anuncia `eoszoom` gravável, a barra Live View oferece1×,5× e10×. Isso amplia eletronicamente uma região na câmera, sem comandar o motor de foco. O endpoint fixo `/pwa/bridge/camera/live-zoom` aceita somente esses três inteiros, exige câmera habilitada, stream próprio e fila inativa, com origem/CSRF/idempotência. A seleção só aparece confirmada quando o driver informa Ok e o valor desejado. Sem confirmação em5s, mostra erro e não repete a escrita.

Ao parar ou expirar um Live View em que o zoom foi alterado, a ponte tenta voltar a1× antes de encerrar. Falha nesse retorno não impede a tentativa de parar o vídeo. Streams externos não são assumidos. Não existe RPC genérico de propriedades, movimento do sensor ou comando de lente.

O teste interceptado verifica seleção1×/5×/10× e repasse do parâmetro pelos adaptadores de preview e polar. O teste físico separado exige consentimento explícito e verifica novos frames decodificados após as transições. Os ensaios privados ficam em `run/maintenance/live-resolution*-20261126.json` no Pi. Um frame imediatamente após o comando pode pertencer ao modo anterior; não usar sua resolução isolada como prova da transição.

Backup adicional datado e verificado: `backups/camera-live-resolution-20261126-231844`, inclusive adaptadores de preview/polar e notas locais. Uma perda temporária de SSH foi recuperada; a consulta posterior confirmou câmera desarmada, vídeo parado e fila ausente. Durante o ensaio do watchdog, uma resposta transitória sem snapshot revelou uma falha no próprio teste; a consulta posterior confirmou `live-expired`. O teste passou a aguardar um snapshot válido, sem interpretar erro HTTP como vídeo encerrado.

Validação final pela interface publicada: frames avançando em1×/5×/10×, retorno ao planetário, parar/reiniciar, segundo plano e perda de rede passaram. O watchdog encerrou com `live-expired`; a interface voltou a abrir o vídeo após recuperar a conexão. Nenhum foco foi acionado.

Depois do vídeo, uma sequência2×2s ISO400 terminou com dois RAWs, ambos confirmados por EXIF. Pasta `teste-pos-live-nativo_26112026/light/20261126-233425-b04263`, relatório `validacao-apos-live-nativo.json`. Houve uma leitura transitória `camera-capabilities-unavailable` durante a monitoração: o script de teste parou de acompanhar, mas não reenviou nem abortou o disparo. A consulta posterior encontrou Complete2/2, verificou os arquivos e limpou somente a fila própria. A disponibilidade contínua da telemetria durante transferências permanece um ponto a acompanhar; erro de leitura não significa captura falhou.
