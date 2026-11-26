# Câmera real pela PWA/Ekos — 26/11/2026

Continuação com sequência3×60 s, ISO, recuperação preset/Bulb e botão Live View: [validação de sequências e Live View](CAMERA-SEQUENCIAS-LIVE.md).

Validação presencial com Canon EOS 500D conectada por USB, **sem cartão**. O usuário autorizou captura com salvamento no Pi e configuração da câmera. Foco depende do OnStep e não foi testado, conectado ou movimentado. Também não houve comandos de montagem ou rotacionador.

## Uso

Abra `/pwa/?v=camera-ekos`. A câmera está conectada no perfil nativo **PWA Camera USB**. Se o Ekos estiver inativo, abra Conexão, selecione esse perfil e toque Iniciar e conectar perfil REAL. O perfil usa o INDI local já existente em localhost:7624, contém apenas Canon DSLR e mantém Auto Connect desligado. A ponte conecta somente o dispositivo correspondente ao executável declarado no XML de drivers instalado, sem chamar conexão global. O trem Primary usa a câmera, sem montagem, focador, rotador, roda, tampa ou light box. A lente previamente cadastrada no KStars foi preservada; não representa nova medição da focal.

Em Câmera, habilite o controle, escolha exposição, quantidade, ISO, formato e alvo. Dispare pelo botão circular ou Capturar e salvar no Pi. Pausa ocorre após o frame; retomar continua o lote. Interromper captura atua somente no trem da PWA. Limpar fila concluída remove apenas a fila própria, desabilita o controle e preserva todos os arquivos.

Arquivos ficam em `~/Astroberry-Capturas/alvo_ddmmaaaa/tipo/lote/`. O Ekos desta instalação acrescenta um sufixo de sequência, por exemplo `light-teste-pwa-26112026-0001_2.cr2`. A PWA usa esse sufixo como índice real do frame e só oferece preview dos frames confirmados. Arquivos permite visualizar e baixar originais; o histograma vem do preview real.

Live View exige câmera habilitada e ausência de captura. Usa o streaming do driver, sem gravar vídeo. Pare o Live View antes de disparar.

## Testes físicos concluídos

| Fluxo | Resultado |
|---|---|
| Captura API PWA → Ekos → INDI | RAW de 2 s, conclusão 1/1 |
| Sequência RAW | Dois frames de 2 s, conclusão 2/2 |
| FITS, pausa e retomada | Dois frames de 4 s; PausePending → Paused após o primeiro → Running → Complete |
| Arquivos FITS | 4752 × 3168, EXPTIME=4.0 confirmado nos dois cabeçalhos |
| Interromper captura | Lote de 8 s interrompido; Aborted, 0 frames confirmados, driver ocioso |
| Live View | Três frames JPEG reais, 928 × 616; parada confirmada, streaming desativado |
| Disparador no navegador | Formulário, habilitação e clique no botão circular produziram RAW de 1 s; contador 1/1 e arquivo associado |
| Bulb pela PWA/Ekos | RAW de 35 s; EXIF confirmou 35,0 s, conclusão 1/1 e câmera ociosa após finalizar |
| Reconexão pela PWA | Perfil câmera-only iniciou e preparou o trem; câmera pronta/desarmada, servidor INDI preservado durante esse teste |
| Limpeza da fila | Apenas fila concluída; arquivos originais preservados |

Resultados e arquivos permanecem nas pastas `teste-pwa*` e `teste-camera_26112026`, com relatórios de validação junto aos lotes. O teste de navegador usa Edge com viewport mobile emulado, não comprova um teste físico do Redmi. `tests/verify-real-camera-physical-browser.cjs` **aciona a câmera** e exige `ASTROBERRY_PHYSICAL_CAMERA_TEST=YES`; não faz parte das regressões automáticas sem hardware.

## Correções aplicadas

- Compatibilidade com `mainCameraDeviceName`, além da interface antiga `camera`. A chamada nativa sem câmera/trem inicializado causou falha do KStars; agora o adaptador verifica câmera conectada e trem persistido, usando `findCameraPosition(..., false)` antes do getter. A sessão explícita prepara somente o trem câmera-only e aguarda o INDI antes do módulo Capture.
- Tratamento do sufixo real `_N`, incluindo bloqueio do preview de frames ainda não confirmados e escolha do último frame correto.
- Destino RAM verificado quando o driver informa CCD_CAPTURE_TARGET. Seleção de cartão bloqueia o início pela PWA. Sem essa propriedade, câmeras dedicadas mantêm o fluxo de download normal pelo Ekos.
- Estado CCD_EXPOSURE Busy bloqueia novo disparo, Live View e limpeza de fila mesmo que a fila Ekos já esteja encerrada.
- Perfis compartilhados aceitam somente câmeras, localhost/127.0.0.1, porta7624 e Auto Connect desligado. Não encerram o servidor nem desconectam globalmente outros dispositivos.

## Limites e pendências

**Bulb validado pelo caminho PWA/Ekos/INDI.** A propriedade nativa Force BULB se chama `CCD_FORCE_BLOB`, apesar do nome, e estava ligada. O driver usa um caminho diferente do `gphoto2 --bulb` que travou nos testes USB diretos. Uma captura de 35 s pela PWA gerou RAW com ExposureTime=35,0 s no EXIF, conclusão 1/1 e estado ocioso confirmado. O limite provisório de 30 s foi retirado; a aplicação respeita o limite anunciado pelo driver, com teto de 3600 s. Isso não significa que todos os tempos até uma hora tenham sido testados.

O comando gphoto2 usado nos testes iniciais continua sem validação; não é fallback do produto. Não atribuir sua falha a firmware, cartão ou defeito físico sem investigação adicional. Não repetir automaticamente esse caminho. O relatório `validacao-bulb.json` e o RAW estão em `teste-pwa-bulb35_26112026/light/20261126-092701-bc3e97/`. Backup desta correção: `backups/camera-bulb-20261126-092614`.

Light foi validado fisicamente. Dark/Flat/Bias têm configuração e nomes suportados, mas a qualidade desses quadros depende de preparação manual; não há servo/tampa/luz automática. Não foram certificados todos os modelos, opções do driver ou tempos de exposição. Foco/autofocus, montagem, GPSd e rotacionador seguem fora desta validação.

## Preservação e incidente durante configuração

Backup inicial verificado: `backups/camera-ekos-20261126-085123`, incluindo snapshot SQLite e kstarsrc antes da configuração, código, testes e notas locais. Perfis antigos preservados; o novo perfil foi criado pela interface nativa, sem escrever SQL no banco ativo.

O caminho temporário `/tmp/indiFIFO` do servidor original havia sido removido e substituído por arquivo regular; a autenticação temporária Xvfb também havia desaparecido. Foi necessário recarregar KStars inativo para acessar a configuração. Uma tentativa de recarregar Canon pelo descritor antigo do FIFO fez o INDI reler o arquivo regular, repetir o comando e terminar por excesso de descritores. O incidente foi informado ao usuário. O arquivo regular foi preservado no backup, o FIFO foi recriado e o servidor foi restaurado pelo perfil existente. Nenhuma captura ou movimento ocorreu nesse incidente. Não repetir acesso ao FIFO apagado via `/proc`; conferir tipo e canal atual antes de administrar drivers.

Não houve instalação de pacotes, alteração de Caddy, firewall, rede, Bluetooth, serviços configurados ou registro de service worker. A ponte própria só foi recarregada sem operação física ativa. Não foi repetida limpeza de armazenamento.
