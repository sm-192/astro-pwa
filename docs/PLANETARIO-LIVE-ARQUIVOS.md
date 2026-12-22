# Planetário, Live View e capturas — 24/11/2026

## Home e gestos

Stellarium é a tela inicial, ocupa o viewport inteiro e fica atrás da barra
superior translúcida. Abrir câmera, foco, rotador ou arquivos não substitui o
planetário. Fora dos controles, um dedo arrasta e pinça amplia somente o céu.
Iniciar captura também não troca o céu pelo JPEG. A demonstração local fica
como alternativa explícita, sem ser apresentada como exposição da câmera.

Abrir o rotador não ativa mais uma camada de eventos sobre a tela inteira.
Girar campo com dois dedos habilita somente o retângulo; tocar na borda do
campo também ativa essa edição. Fora dele, o céu continua recebendo toques.
Desative o botão para navegar também dentro do retângulo. Os modos explícitos
Posicionar campo/grade continuam reservados à edição do planejamento.
Rotação permanece limitada a −90°…+90°, simulada e separada do céu.

O obturador voltou à geometria anterior (viewBox 60, aro r27 e miolo CSS),
com o mesmo estado play/pausa e progresso da exposição. O documento local
de ícones e sua cópia versionada foram atualizados com essa geometria;
o símbolo FTP foi importado do documento fornecido pelo usuário.

## Live View

Em Câmera > Usar câmera real · Ekos, habilite a câmera e toque Iniciar Live
View. Só aparece disponível quando o driver informa `CCD_VIDEO_STREAM`,
STREAM_ON/OFF graváveis. A ponte confere a assinatura nativa toggleVideo e
usa o mesmo proprietário único e a câmera principal já selecionada no Ekos.
Não inicia drivers, perfis ou uma sequência de exposições para simular vídeo.

Um receptor separado recebe BLOBs CCD1 do INDI local. Aceita JPEG de streaming
(`.stream_jpg`, `.jpg`, `.jpeg`), RAW cinza/RGB de 8 bits (`.stream`) e zlib
(`.stream.z`). O Pillow já instalado no Pi converte para JPEG de até 1600×1200,
sem deformar a proporção e sem salvar frames em disco. Conversão limitada a
aproximadamente 5 fps; memória, dimensões e XML são limitados. Não aceita
FITS de exposição como vídeo, formato desconhecido ou frames antigos.
Bayer bruto pode aparecer monocromático; RAW16 e demosaico não foram
implementados. Isso não garante compatibilidade com todo driver INDI.

Uma sequência regular e streaming não podem usar CCD1 ao mesmo tempo. A
interface e a ponte bloqueiam captura durante Live View. Parar Live View ou
voltar ao planetário envia a parada para a câmera de propriedade da PWA.
Ao ocultar uma transmissão já aberta, o navegador libera o vídeo local.
Ao voltar, consulta a câmera e retoma a exibição somente se a transmissão
da PWA continuar ativa. O Pi encerra o streaming após cerca de 15 segundos
sem solicitações de quadro. O retorno não aciona a câmera automaticamente.
Se a câmera/proprietário mudar no Ekos, não envia a parada à nova câmera;
é necessário conferir o streaming antigo no Ekos. Reinício da ponte durante
streaming também exige conferência manual. Não reiniciar em uso físico.

Sem frames confirmados, mostra aguardando/indisponível, nunca o JPEG de
demonstração. Montagem, foco e rotador continuam MockBridge. Validação com
câmera física ainda está pendente; nenhum streaming real foi iniciado nos testes.

## Pastas e transferências

Novas sequências usam:

```text
~/Astroberry-Capturas/
  m42_24112026/
    light/<lote-exclusivo>/light-m42-24112026-0001.fits
    dark/<lote-exclusivo>/dark-m42-24112026-0001.fits
    flat/<lote-exclusivo>/flat-m42-24112026-0001.fits
    bias/<lote-exclusivo>/bias-m42-24112026-0001.fits
```

Alvo e data formam a raiz, com underscore. Data/fuso do Pi no início do
lote; arquivos têm extensão real do driver. Sem alvo usa sem-alvo.
Separação por tipo continua habilitada por padrão e opcional. Lotes exclusivos
preservam nomes, ESQ e metadados sem sobrescrever sessões anteriores.
Nenhum diretório antigo foi movido, renomeado ou apagado.

O ícone de pasta da barra superior abre navegação e downloads pelo navegador.
No computador, basta abrir a mesma PWA pelo endereço do Pi. Não é um daemon
FTP: usa HTTP na ponte existente, sem nova porta, pacote ou regra de firewall.
Há download individual com Range para retomada e ZIP de pasta/selecionados.
ZIP/ZIP64 é transmitido sem arquivo temporário e sem recomprimir capturas;
duas transferências simultâneas, até 20 mil entradas por seleção. Downloads
têm limite de concorrência separado dos comandos de câmera.

Escopo somente `~/Astroberry-Capturas`, em leitura. Acesso por descritores
com O_NOFOLLOW rejeita travessia, symlinks e arquivos especiais; nomes são
tratados como texto na interface. Não permite upload/exclusão nem navegar
em /etc, diretórios de credenciais ou restante do sistema. O lote identificado
como ativo pela ponte fica excluído do ZIP/download; atualize o estado da
câmera após concluir para liberá-lo. Não editar arquivos simultaneamente
por outro aplicativo. A rede local/AP continua sendo o limite de confiança;
não há autenticação de usuários adicional nesta etapa.

Tudo fica sob `/pwa/bridge/`. Caddy, serviços originais, rede, Bluetooth e
montagem não foram alterados. Service worker continua sem registro automático
e sua allowlist não inclui APIs, Live View ou arquivos privados de captura.

## Verificações

- `verify-live-and-files.py`: socket INDI falso, decodificação de frames,
  stream/exposição mutuamente exclusivos, pastas, symlinks/travessia, ZIP
  com captura ativa excluída e download parcial HTTP em loopback, sem hardware.
- `verify-home-browser.cjs`: toque CDP confiável, pan/pinça com rotador e
  foco abertos, viewport sem zoom, ângulo preservado e arquivos na home.
- `verify-real-camera-browser.cjs`: todos os comandos e frames interceptados;
  JPEG de teste exibido no Live View, bloqueio da exposição durante streaming,
  parada e retorno ao planetário. Não equivale a teste físico no Redmi.

Backup verificado somente no Pi:
`backups/home-live-files-20261124-041154`. Código e documentos no GitHub;
catálogos e dados volumosos continuam somente no Pi.

Referências oficiais: [streaming CCD1 e propriedades](https://docs.indilib.org/drivers/standard-properties/),
[formatos de StreamManager](https://indilib.org/api/classStreamManager.html).


## Estrutura expansivel das capturas - 24/11/2026
- Usuario pediu abrir a estrutura de pastas para visualizar arquivos. Adicionada arvore de diretorios expansivel, com carregamento sob demanda, mantendo lista de arquivos da pasta selecionada. Toque no arquivo abre nome/caminho/tamanho/data; download agora exige o botao Baixar arquivo original. ZIP e selecionados preservados.
- Somente frontend; mesmo escopo readonly de capturas, sem pastas ficticias em producao, backend/rede/servicos/camera alterados. Sem arquivos reais, mostra que ainda nao ha pasta criada.
- Backup verificado Pi: backups/files-tree-20261124-093557. Teste verify-files-tree-browser.cjs com respostas interceptadas validou arvore alvo/tipo/arquivo, detalhes sem download automatico, cache de leituras e planetario preservado. Sintaxe/assets/publicacao e diff validados; hardware nao utilizado.
- Link /pwa/?v=files-tree . Preview visual de FITS/RAW continua etapa separada; esta entrega mostra estrutura/lista/detalhes e permite baixar o original.


## Preview real e alinhamento polar - 24/11/2026

A etapa anterior foi complementada com preview FITS/RAW/JPEG, histograma e
auto-stretch preservando originais. Arquivos pode abrir o preview ou enviar
um FITS ao novo assistente de alinhamento polar de tres solucoes. A home
continua Stellarium e Live View continua sendo streaming nativo separado.
Giro de AR e ajustes polares sao manuais; nao ha movimentos da montagem.
Veja [procedimento, limites e validacao](ALINHAMENTO-POLAR.md).
