# Câmera: progresso, arquivos e presets — 26/11/2026

## Telemetria parcial

A consulta das opções de exposição do driver pode falhar temporariamente durante transferência. Agora essa falha é separada da consulta do proprietário, da fila e do progresso no Ekos:

- `capabilitiesPending=true` e `warning` identificam indisponibilidade das opções, sem preencher capacidades antigas como atuais.
- Se as consultas nativas de câmera, proprietário e fila continuam válidas, a resposta mantém o progresso recém-lido. Falha de proprietário/conexão continua bloqueando o controle e não reapresenta progresso antigo como atual.
- A interface avisa e bloqueia configurações, habilitação e início de lote. Pausa/retomada/interrupção da fila própria continuam disponíveis quando o estado da fila foi confirmado.
- O backend continua exigindo capacidades novas para iniciar cada captura. Não repete disparos nem usa capacidades em cache para contornar uma falha.
- A pasta ativa só deixa de ser bloqueada para download em lote quando a fila terminou, não há comando pendente, as capacidades foram lidas e o driver não informa exposição ocupada.

Isso não transforma falta de comunicação com o equipamento em confirmação de estado físico. Uma resposta incerta continua exigindo conferir o Ekos; não há reinício automático de drivers/serviços.

## Frames informados e arquivos presentes

O painel mostra separadamente o contador do Ekos e quantos frames da sequência foram encontrados no Pi. São contados apenas arquivos regulares não vazios, na pasta própria, com nome/índice nativo e formato esperado, até o índice concluído informado pelo Ekos. Arquivos futuros, vazios, symlinks e formatos inesperados ficam de fora; números duplicados não aumentam a contagem de frames.

A resposta inclui `saved`, `savedFileCount` e `savedBytes`. O preview usa o último arquivo elegível. Se a fila terminou mas faltam arquivos, aparece aviso mesmo quando um dos frames está presente. Isso confirma presença no sistema de arquivos associada ao contador nativo; não equivale a auditoria de integridade de todos os formatos, hash ou garantia contra perda de energia. Nenhum arquivo é apagado ou sobrescrito.

## RAW e FITS

Na primeira seleção, se o driver já está configurado em RAW e anuncia saída Native, a PWA prefere Original da câmera. Outros casos preferem FITS quando disponível. Uma escolha explícita continua preservada durante a sessão e após recuperação de uma consulta parcial. Isso não altera automaticamente o modo de captura no hardware.

O painel explica que a imagem da tela é uma prévia reduzida e que o arquivo original não é reduzido. Plate Solve e alinhamento polar continuam criando uma configuração separada de Light/FITS, sem substituir a preferência do formulário.

## Correção de tempos curtos

A validação desta etapa pediu2×2s por Bulb e recebeu dois RAWs cujo EXIF informou1s. Esses arquivos e `diagnostico-duracao.json` foram preservados em `teste-confiabilidade-native_27112026/light/20261127-004655-e7850f`. A contagem e o salvamento passaram, mas **a duração desse ensaio não passou**. A causa interna exata do Bulb/quantização de EXIF não foi comprovada.

Um teste usando o preset nativo de2s, com Force BULB temporariamente desligado, confirmou2,0s no EXIF. A ponte agora usa os presets numéricos anunciados quando correspondem ao tempo solicitado e respeitam os limites de exposição. Na500D validada, os presets chegam a30s; não há esse teto fixo para outros modelos. Expande o tratamento já existente para subsegundo e não inventa presets. Tempos fora da lista mantêm o caminho do driver/Bulb. A lista aparece no campo de exposição; é recomendada para tempos curtos.

A preferência original de Force BULB continua guardada e restaurada com reconexão somente da câmera ociosa e reaplicação do ajuste antes de voltar a Bulb, ou ao limpar/liberar a fila. A recuperação não toca montagem, foco, rotacionador, INDI global ou KStars. Não há fallback `gphoto2 --bulb`. Tempos não anunciados e outros modelos continuam exigindo validação de precisão; não declarar equivalência universal entre tempo solicitado e EXIF.

## Validação

- Fixtures novas: `verify-camera-reliability.py` e `verify-camera-native-presets.py`, cobrindo telemetria parcial, proprietário, comandos próprios, arquivos ausentes/vazios/formato errado, duplicação de índices, presets2s/30s e transição para Bulb60s.
- Navegador mobile com todos os comandos interceptados: preferência Native em câmera RAW, escolha FITS preservada, progresso/abort disponíveis durante leitura parcial, novo lote bloqueado e aviso de arquivos faltantes. Live View e ampliação continuaram passando.
- Físico pela PWA, somente câmera: sequência2×2s Native, ambos com EXIF2,0s ISO400; FITS1×2s com EXPTIME2 e4752×3168. Contadores de presença acompanharam2/2 e1/1. Relatórios `validacao-confiabilidade.json` nas pastas `teste-confiabilidade-final-native_27112026/light/20261127-005106-ca2aa3` e `teste-confiabilidade-final-fits_27112026/light/20261127-005127-7ac455`.
- Os nomes refletem a data local configurada no Pi, que já marcava27/11 UTC; a sessão do usuário ainda era26/11 em São Paulo. Não foi alterado o fuso do sistema nesta etapa.
- Estado final: câmera pronta, desarmada, sem fila/Live View, Force BULB original restaurado. Nenhum foco, montagem, rotacionador ou cartão.

Backup datado e conferido antes da edição: `backups/camera-reliability-20261127-004213`, incluindo fontes e notas Windows. Somente ponte própria recarregada ociosa. Rede, Caddy, firewall, pacotes, binários, serviços originais, install.sh e service worker preservados. Próximos pontos: validação no Redmi físico, persistência/recuperação após reboot e testes presenciais de montagem/foco/polar; não declarar tudo concluído.
