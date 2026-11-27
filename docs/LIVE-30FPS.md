# Live View: cerca de30fps reais — 26/11/2026

Esta etapa substitui a conclusão provisória da etapa anterior de que receber8fps seria o resultado disponível. A câmera/driver foi medida perto de30fps; o teto da prévia do INDI estava em10fps e descartava quadros antes da PWA. A fonte anuncia esse limite separadamente da taxa medida, conforme o [StreamManager oficial](https://github.com/indilib/indi/blob/master/libs/indibase/stream/streammanager.cpp).

## Comparações físicas

Somente Live View, Canon EOS500D USB sem cartão. Nenhum disparo, foco, montagem ou rotacionador.

| Caminho | Recepção pela ponte/HTTP | FPS informado pelo driver |
| --- | ---: | ---: |
| RAW, teto de prévia10 | 8,37fps | 30,23fps |
| RAW, teto de prévia30 | 17,74fps | 29,99fps |
| RAW, teto de prévia60 | 24,39fps | 29,70fps |
| MJPEG, teto de prévia60, versão integrada | 30,1fps medidos na ponte | fonte próxima de30fps |

Um teto igual à taxa nominal ainda descartou quadros por temporização.60 é um teto de passagem, não uma promessa de gerar60fps. A seleção MJPEG no driver evita enviar grandes blocos RGB por XML/base64 e recodificá-los em Python. O stream JPEG continua contínuo e o navegador o decodifica nativamente.

No Edge com viewport mobile, pela rota publicada:827.570 bytes novos em1,8s, imagem928×616 decodificada, interface informando29,9fps e critério de teste `ASTROBERRY_MIN_LIVE_FPS=24` aprovado com30,1fps. Isso mede o fluxo recebido, não a contagem de quadros efetivamente desenhados no Redmi físico ou a latência câmera→tela.

Zoom5× mostrou30fps. Imediatamente após a transição para10×, a média móvel mostrou21,5fps; o controle de zoom pode pausar quadros e sua janela de120 frames inclui a pausa. Não prometer mínimo24fps durante todas as transições. A configuração principal foi validada no campo completo, sem ampliar/repetir frames artificialmente.

## Ajustes automáticos e restauração

Somente ao iniciar Live View explicitamente, após as guardas existentes de câmera habilitada, proprietário, fila ociosa e montagem:

1. Se o driver anuncia `LIMITS.LIMITS_PREVIEW_FPS` gravável, aumentar até60, respeitando o máximo anunciado. Valores prévios maiores são preservados. Não alterar o tamanho do buffer nem a exposição.
2. Se anuncia RAW/MJPEG gravável, selecionar MJPEG, confirmar e aguardar estabilizar antes de iniciar frames. Sem o controle anunciado, manter o comportamento existente.
3. Ao parar ou expirar o stream próprio, restaurar os valores anteriores, confirmando o mesmo KStars/câmera e streaming parado. Se outro controlador alterou a propriedade, preservar sua alteração. Uma restauração com falha não envia nova captura ou reinicia serviços; o erro exige conferir o estado.

As escritas são fixas: somente teto da prévia e encoder da câmera selecionada, sem RPC genérico, salvar configuração no driver ou alterar arquivos do Astroberry original. JPEG nativo recebido permanece sem recodificação pela ponte. A qualidade da codificação MJPEG é a fornecida pelo driver; originais RAW/FITS e exposição de foto permanecem independentes.

Fixtures em `verify-camera-live-fps.py` verificam ausência de escritas ao abrir/habilitar, capacidades, teto, restauração, alterações externas e limpeza após erro. O teste físico separado exige consentimento e pode exigir taxa mínima por `ASTROBERRY_MIN_LIVE_FPS`; nunca executar automaticamente.

Um ensaio inicial alternando encoder mostrou recepção interrompida; após aguardar confirmação/estabilização, foram confirmados `.stream_jpg` válidos e o teste integrado chegou a30fps. Resultados incompletos não são apresentados como sucesso. Relatórios privados: `run/maintenance/live-fps-encoders-20261126.json`, `live-fps-limit30-20261126.json` e `live-fps-limit60-20261126.json`.

Backup verificado antes das mudanças: `backups/live-fps-20261127-000322`, timestamp UTC, ainda26/11 no fuso do usuário. Inclui configuração da câmera, fontes e notas locais. Sem mudanças em Caddy, rede, pacotes, binários ou serviços originais; somente ponte da PWA recarregada ociosa.
