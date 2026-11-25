# Câmera, montagem, GoTo e polar — 25/11/2026

## Estado da entrega

Implementados comandos reais fixos pelo Ekos/INDI, com habilitação explícita
na PWA. A implementação foi validada com barramentos/equipamentos fictícios
e navegador interceptado. **Não houve disparo físico, giro, estacionamento,
pareamento ou conexão de driver nos testes.** Validação presencial continua
pendente. Software implementado não equivale a compatibilidade física comprovada.

## Preparação

No Ekos, os equipamentos devem estar previamente conectados: uma única
montagem para GoTo simples, e também a câmera principal para centralização
por imagem. A PWA ainda não cria/inicia perfis ou configura transporte.
O OnStepX usa a conexão Bluetooth administrada pelo driver existente no Pi;
não há Web Bluetooth, conexão concorrente ou pareamento automático. Confirmar
Classic/serial versus BLE no equipamento. Outros dispositivos independentes,
como focador/rotador, continuam sem comandos reais nesta entrega.

No painel habitual da montagem, abra **Montagem real · Ekos** e habilite.
Isso não movimenta. Depois habilite a câmera no seu painel. Um perfil somente
câmera continua funcionando; câmera com montagem conectada exige que a PWA
reconheça e habilite essa montagem, com o mesmo proprietário D-Bus do KStars.

## Montagem e GoTo simples

Informe a localização REAL do equipamento. O Pi e KStars precisam estar com
hora/localização coerentes; GPSd ainda não preenche os campos. A preflight
compara altitude/ângulo horário calculados com as leituras do KStars e recusa
divergências. Não substitui uma conferência do relógio e do local pelo operador.

**Aplicar e ativar limites no Ekos** altera exclusivamente os dois valores
de altitude e sua habilitação nativa, por ação explícita. Faixa permitida
15–85°, separação mínima5°; padrão sugerido20–85°. Destinos também limitados
a ângulo horário ±5h. Nenhuma configuração é alterada apenas ao abrir o painel.

Selecione um objeto ou região planejada e execute **GoTo REAL**. Os botões
GoTo existentes, quando modo real escolhido, abrem o painel de conferência;
não movimentam ao selecionar/inspecionar/arrastar um alvo. Setas e velocidade
simuladas ficam desabilitadas nesse modo. Coordenadas observadas têm rótulo EOD.

**Estacionar/Desestacionar · REAL** delega ao Park/Unpark nativo e usa a posição
de estacionamento já configurada no driver. Não define posição de park ou
home. Conferir equipamento e espaço livre antes de executar. Capturas ficam
bloqueadas enquanto há estacionamento/movimento informado. Park não tem um
temporizador próprio da PWA: acompanha estado nativo e oferece cancelamento.

Os limites verificam destino e configuração nativa; não verificam obstáculos,
cabos ou colisões de tubo/tripé. Meridian flip e o comportamento físico do
driver precisam de validação presencial. Não operar outro controlador/VNC
simultaneamente: o protocolo não oferece identificação de cada GoTo externo.

## GoTo com centralização

No Plate Solve, configure exposição, campo e tolerância e use **GoTo e
centralizar · REAL**. Requer câmera e montagem habilitadas, Live View parado,
fila de captura ociosa, localização e limites válidos.

O Pi executa GoTo, aguarda posição e estado estabilizarem, captura um Light
FITS, resolve e compara com o alvo. Se necessário, faz novo apontamento
diferencial e repete, até três tentativas na interface (máximo5 no contrato).
Não envia Sync e não modifica/cria modelo de apontamento multiponto.

Alvos J2000/FK5 ou ICRS são convertidos para o referencial aparente de data
TETE antes do `Mount.slew`, que recebe AR em horas e DEC em graus de data.
Comparação astrométrica permanece ICRS. Correção por rotação esférica evita
subtração ingênua de AR na passagem0h. Erros maiores que5° e alvos a menos
de10° dos polos interrompem a centralização para revisão. GoTo simples é
separado dessa restrição de centralização.

Alvo, configurações e tolerância são fixados no início. Cada FITS fica salvo
na organização normal; a configuração da sessão comum é preservada. Se não
convergir, o último erro e as tentativas permanecem disponíveis. Não confundir
esse resultado com o erro polar ou com posição indefinidamente atual.

Uma trava compartilhada impede operações concorrentes da PWA entre captura,
Live View, GoTo e polar. Fila externa de câmera é preservada; movimento é
recusado com captura externa ativa, mesmo que não pertença à PWA.

Cancelar interrompe apenas o lote/processo/movimento iniciado pela PWA e
identificado pelo proprietário/dispositivo. Resposta incerta não é repetida
automaticamente. Se não houver confirmação de estado/parada, conferir o
controle da montagem/Ekos. Perder Wi-Fi não cancela o GoTo/captura/solver
iniciado no Pi; não reiniciar a ponte durante operação. Não há persistência
de propriedade após reboot/reinício do backend.

## Alinhamento polar e correção visual

As três medidas iniciais continuam com **giro manual somente em AR**, no
mesmo sentido, aproximadamente20–30° entre elas. DEC, câmera e tripé fixos.
Agora **Capturar e medir** executa exposição e solução no Pi em uma operação,
sem modificar as configurações da sessão ou depender do celular para selecionar
o arquivo depois da captura. Também aceita FITS já salvos.

Após as três posições, o painel permite novas fotos de correção. Usa orientação
WCS e o eixo estimado inicialmente para avaliar ajustes manuais de altitude e
azimute, informando erro atualizado. O estado real de tracking precisa ser
informado: sideral ou parado, mantendo-o constante desde a terceira imagem.
Quando a montagem está habilitada, o backend confere o tracking observado.

**Ver indicação sobre a imagem** desenha centro atual, destino estimado após
correção e linha entre eles. O ponto verde não é uma estrela rastreada. A
posição vem do WCS do FITS e acompanha a escala da imagem preservando proporção.
Destino fora do campo é informado, sem inventar um marcador dentro da foto.

**Iniciar fotos de correção · REAL** repete exposições/soluções enquanto esta
página estiver visível e conectada. Cada FITS é preservado. Parar, erro, perda
de resposta, segundo plano, voltar ao planetário ou iniciar outra operação
impedem novas exposições; o frame já iniciado
pode terminar. Parar solicita cancelamento da operação própria. Não é streaming
Live View e não é guiagem.

A referência de correção vale15min; trocar tracking, AR/DEC, acoplamento/rotação
da câmera ou dados de referência exige refazer as três imagens. O ajuste dos
parafusos é sempre manual. Para confirmação independente da precisão, refazer
as três medidas depois da correção. Não foi implementado giro automático do
eixo RA, refresh nativo do PAH ou controle dos parafusos.

O cálculo de refresh é próprio, com orientação de fotos resolvidas e modelo de
rotação sideral; não é o PAH nativo nem cópia de seu rastreador de estrelas.
Resultados continuam experimentais, com precisão física a validar. Refração,
flexão, hora incorreta e tabelas IERS antigas afetam o resultado. Internet não
é consultada durante a operação; índices locais ainda priorizam campos amplos.

## Contratos e verificações

- `/pwa/bridge/mount`: GET e POST arm/release/limits/park/unpark/goto/cancel.
- `/pwa/bridge/alignment`: inclui goto corretivo além de solve/capture/cancel.
- `/pwa/bridge/polar`: inclui capture/refresh/capture-refresh além das medidas.
- Todos os POST exigem mesma origem, CSRF e IDs; não há RPC genérico. Mount usa
  destino D-Bus único e somente slew/abort/park/unpark; limites têm Set tipado
  e nomes fixos. Introspecção valida as assinaturas fundamentais.
- Sem mudança de Caddy/rede/serviços originais, pacotes ou registro de SW.
  Somente a ponte do projeto é recarregada quando está inativa.

Fixtures verificam hemisférios/tracking/correção e pixels, GoTo convergente e
limite de tentativas, cancelamento, propriedade, estado de park, limites/hora,
ausência de repetição após resposta incerta, travas e marshalling D-Bus ssv.
Navegador mobile intercepta todos os comandos e verifica habilitação, GoTo,
centralização, overlay e parada das fotos repetidas. Regressões de câmera,
Live View, arquivos e publicação permanecem. Não substituem teste físico.

Backup: `backups/mount-goto-polar-20261125-031023` no Pi.

Referências oficiais conferidas na geração3.8, commit
`596aa14152a329996c49765baf941ea70cee4157`:
[Mount D-Bus](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/org.kde.kstars.Ekos.Mount.xml),
[Mount.slew e coordenadas](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/ekos/mount/mount.cpp),
[Align D-Bus](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/org.kde.kstars.Ekos.Align.xml),
[variantes D-Bus](https://dbus.freedesktop.org/doc/dbus-python/doc/tutorial.html).

Leituras Mount de arrays usam D-Bus tipado porque o qdbus6 instalado nao
exibe ad diretamente. verify-mount-dbus-fixture.py confirmou leitura,
assinaturas e Set contra objeto privado temporario, nunca contra KStars.
WCS gerado pelo solver real sobre APOD4 oficial de QA passou serializacao
JSON e reprojecao do centro; UTC de teste sintetico, nenhuma captura real.
