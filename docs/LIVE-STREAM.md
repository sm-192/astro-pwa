# Live View contínuo — 26/11/2026

A interface exibe um fluxo MJPEG diretamente no elemento de imagem do navegador. O Pi mantém uma conexão HTTP aberta, com partes JPEG sucessivas; não cria um vídeo em disco, não dispara fotos e não ocupa a câmera por outro programa. O caminho continua sendo PWA → Ekos/INDI → câmera.

## Mudanças

- Novo GET `/pwa/bridge/camera/live/stream`, somente para o receptor previamente iniciado por ação explícita. Abrir o endereço não habilita nem inicia a câmera.
- Uma conexão contínua substitui a requisição de JPEG a cada300ms e a dupla decodificação em JavaScript. O navegador decodifica o fluxo nativamente.
- Removido o descarte artificial de frames acima de aproximadamente5,5fps na ponte. A taxa efetiva depende do que o driver entrega e do processamento/rede.
- Cada consumidor recebe o frame mais recente, sem fila própria. Consumidor lento descarta os intermediários. Escritas têm timeout de3s e há limite de dois consumidores, separado dos slots de controle/download.
- GET `/pwa/bridge/camera/live/status` fornece sequência, horário do último frame e FPS medido no receptor. A tela consulta somente essa pequena telemetria uma vez por segundo; essa consulta não mantém o watchdog do vídeo vivo.
- Recepção sem quadros novos por5s encerra a conexão do vídeo. Desconexão/stop/segundo plano liberam a conexão. O watchdog existente encerra o streaming próprio após15s sem consumo, sem acionar outros equipamentos.
- JPEGs nativos continuam preservados; RGB/RAW8 mantém qualidade95 e dimensões originais. Nada é ampliado artificialmente para anunciar HD.
- Origem, caminhos sob `/pwa/`, cache desabilitado e rejeição de consumidor cross-site preservados. Sem alteração no Caddy, serviços originais ou rede.

O endpoint antigo `/live/frame` permanece disponível para diagnóstico, mas a interface não o usa para construir vídeo.

## Medições e testes

Canon EOS500D conectada por USB, sem cartão; somente Live View foi acionado nesta etapa. Nenhuma captura, foco, montagem ou rotacionador.

- Loopback no Pi:54 frames,8,22fps em cerca de8s. Maior idade do JPEG ao recebê-lo:4,6ms. Esse número mede somente o trecho após a geração do JPEG na ponte; **não é latência câmera→tela**.
- Edge com viewport mobile, pela rota publicada:1.223.098 bytes adicionais de MJPEG em1,8s, imagem decodificada928×616 e telemetria próxima de8fps. Ampliações5×/10×/1×, shutter bloqueado, parar/reabrir, planetário e segundo plano passaram. Não equivale a medir FPS renderizado ou latência no Redmi físico.
- Desconexão: navegador em offline viaCDP e conexão da imagem abortada explicitamente, sem evento de ocultar nem POST de parada. Backend confirmou `live-expired`; vídeo abriu novamente após recuperação. A rede real não foi alterada.
- Fixtures verificam10 frames INDI no mesmo lote sem throttle, JPEG nativo preservado e várias partes MJPEG em uma só conexão, limites de origem/query, stream ausente e liberação de slot.

Relatório privado no Pi: `run/maintenance/live-continuous-20261126.json`. Backup datado, conferido antes da edição: `backups/live-continuous-20261126-235424`, incluindo notas locais. Teste físico continua exigindo `ASTROBERRY_PHYSICAL_CAMERA_TEST=YES`; nunca executá-lo em regressão automática sem autorização.

O limite anterior da interface era no máximo3,33fps antes da rede/decodificação. O teste atual confirmou recepção de aproximadamente8fps; não promete30fps nem comprova fluidez no Redmi. Próximo diagnóstico, se necessário: medir atraso real por uma referência visual em movimento e comparar a taxa do driver com a taxa recebida. Não recompilar/trocar o driver original automaticamente.

## Fotos e resolução

Vídeo e foto são fluxos distintos. Os RAWs originais dos testes continuam completos, com4770×3178 pixels decodificados; FITS testados tinham4752×3168. Dimensões dependem do formato/área exportada pela câmera. Nenhum original foi reduzido por esta alteração.

A prévia exibida no navegador cabe em1600×1200 e pode usar processamento reduzido para FITS/Bayer. É uma imagem de visualização; baixar o RAW/FITS em Arquivos preserva o original. A resolução menor do Live View não limita a resolução da captura.
