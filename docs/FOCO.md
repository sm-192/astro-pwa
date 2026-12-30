# Foco pela PWA · AXIS4

## Primeira foto de uma estrela

No conjunto de 55 mm, enquadre a estrela no centro. Como ponto de partida,
use uma foto Light em FITS, modo M, 1 s, ISO 3200 e destino no Pi.
Em Foco → Ajustes e autofoco → Estrelas, abra **Analisar foto salva**
e confira o caminho relativo à pasta de capturas. Essa análise não usa
o motor nem requer a câmera conectada. **Medir foco** solicita uma
nova foto e exige configuração de foco válida e câmera pronta.

Com uma ou duas fontes isoladas, ajuste o foco manualmente e compare
fotos com a mesma exposição, enquadramento e região central. Prefira
HFR menor. A FWHM é estimada pela média geométrica das larguras
horizontal e vertical à meia altura acima do fundo. Os dois valores
usam pixels de análise, equivalentes a células 2×2 no Bayer.
Se o pico saturar, diminua a exposição. Um único valor não comprova
o melhor foco. A busca automática ainda requer três estrelas comparáveis.

## Operação manual

1. Conecte a OnStep pelo Bluetooth do Pi. Na FYSETC E4, o focador 1
   corresponde ao eixo 4, saída E0. Com o indicador **Foco manual · OnStep**,
   os botões funcionam pelo INDI mesmo sem a câmera e sem iniciar o Ekos.
   Para autofoco, use o perfil Ekos com LX200 OnStep como focador e a câmera.
2. Para acompanhar a imagem, prepare a câmera e abra o Live View da PWA.
   O ajuste manual aceita vídeo recente dessa câmera e desse perfil.
   Também funciona no perfil compartilhado com a câmera desligada e a
   montagem parada. Captura, troca de sessão e movimentos concorrentes bloqueiam o foco.
3. Abra **Foco** e escolha 1, 10, 100 ou 300 micropassos entre − (IN) e
   + (OUT). Comece com o menor ajuste. Cada toque completo solicita um
   único deslocamento ao soltar, mesmo se o botão ficar pressionado.
   Para mover enquanto pressiona, selecione **Segurar**. Nesse modo,
   solte para parar. **Parar** também interrompe o foco. Observe a lente
   e pare antes do batente.
4. **Zerar posição** grava na memória da API a coordenada atual como
   referência da sessão, compartilhada pelas abas. O visor mostra posição
   interna menos referência e pode ficar negativo. Reiniciar a API, reconectar
   a OnStep, trocar a resolução ou os limites inicia uma nova referência.
   Não há gravação de zero na placa.

O contador é uma coordenada lógica. Sem encoder, a posição lida não comprova
deslocamento. Não há busca dos extremos ou homing automático. Os limites
numéricos não protegem a lente de encostar em um batente mecânico.

## Pressão contínua

O Pi aguarda a primeira renovação do gesto após aceitar o pedido. Cada
renovação tem uma sequência crescente e só vale para o mesmo gesto. A PWA
renova a cada 120 ms após a resposta anterior. Soltar, sair do botão, cancelar
o toque, perder o foco da janela ou ocultar o painel solicita a parada.
Se o Pi passar 550 ms sem renovação, ele cancela o gesto e solicita parada.
Uma nova conexão exige um novo gesto.

O foco avança em trechos de até 150 micropassos, limitados à margem disponível.
Para emitir o próximo destino, a ponte exige confirmação do anterior. Pode
haver pequenas pausas. O watchdog por trecho e o bloqueio após parada incerta
continuam ativos. O prazo de 550 ms vale para solicitar a parada. Se o Bluetooth
cair, o motor pode completar o trecho em curso. Não deixe a lente sem supervisão.

## Referência automática no foco manual

Quando faltam menos de 300 micropassos no sentido solicitado, o Pi pode
recentralizar a coordenada interna para continuar o ajuste. Isso vale para
toque e pressão, inclusive em 0 ou 25.000. No sentido oposto, a referência
fica intacta. Abrir o painel, ler a posição ou usar o autofoco nunca inicia
essa operação. O contador relativo continua acumulando o deslocamento na
mesma sessão. Por exemplo, com posição interna 9 e relativa −91, um toque
em − leva a posição interna a 12.499 e a relativa a −92.

O Pi confirma a nova posição antes de mandar o movimento. Durante uma
pressão, exige também uma nova renovação após a confirmação. Soltar durante
a mudança de referência impede o movimento seguinte. Pode haver uma pausa.
Limites personalizados são respeitados. Se a OnStep não permitir a troca
de referência, permanece o bloqueio na extremidade numérica.

**Zerar posição** altera somente o visor. Para redefinir também a referência
interna por iniciativa própria, perto de um extremo abra **Ajustes e autofoco**,
use **Recentralizar na OnStep** e confirme. Essa opção manual zera o contador.
O driver INDI 1.26 envia uma única vez Foc1Rate
com Focus1_2 ligado (Mid). Na 10.30e isso corresponde a `:FH#`, que usa
resetTarget. O comando de movimento `:Fh#` não é usado. A PWA exige
focador 1, sessão e posição inalteradas, motor parado, rastreio e compensação
térmica desligados e ausência de limites personalizados. O Live View
próprio pode continuar aberto. Cancelar o diálogo não envia comandos.

AXIS4_HOME_DEFAULT normalmente é MIDDLE. Para o intervalo 0 a 25.000,
a PWA exige nova leitura de 12.500 e estado parado antes de confirmar.
A curva da medição anterior é descartada.
Se o firmware usar outra referência ou a leitura falhar, confira a
posição antes de prosseguir. Não há reenvio automático ou deslocamento
compensatório. Recentralizar não aumenta o curso físico da lente.

## Autofoco fino

Valide primeiro a direção e o efeito do controle manual. Com a imagem
visualmente próxima do foco, encerre o vídeo e mantenha a câmera preparada.
Em **Ajustes e autofoco**, selecione o modo, exposição e região central
(25%, 50% ou 80%). Em **Configurar busca automática**, salve o conjunto
óptico, câmera, limites numéricos e incrementos. Os limites iniciais vêm da
OnStep e podem ser reduzidos. A escala das configurações antigas em µm
não é reutilizada. Se a resolução mudar, revise e salve novamente.

- **Medir foco** captura uma imagem na posição atual. No modo diurno,
  **Analisar foto** também lê uma imagem já salva, sem acionar equipamento.
- **Autofoco fino** usa o mesmo controlador de captura Ekos e o mesmo
  conjunto de parâmetros a cada foto, em FITS LIGHT. Isso inclui exposição,
  ISO selecionado, formato e ROI. Cada exposição é limitada a 10 s.
  As imagens ficam nas capturas, por alvo foco-diurno ou foco-estelar.
- O incremento inicial aceita 2 a 25 micropassos, o raio corresponde a 2,
  3 ou 4 incrementos por lado (máximo 100). O fino aceita 1 até metade
  do inicial. A busca registra a posição de partida e exige margem
  para ambos os lados. São 5 a 9 fotos iniciais, 5 refinadas e uma
  confirmação, no máximo 15. Não se chama o autofoco nativo do Ekos.
- Depois de cada deslocamento confirmado, aguarda 0,5 s. A aproximação
  final parte de um incremento fino abaixo do candidato, ainda na janela.
  A nova foto deve confirmar o escore dentro da tolerância configurada.
- No modo diurno, maior energia de gradientes suavizados indica mais detalhe.
  Na busca automática estelar, o Pi mede o raio de meia luz (HFR) em pelo menos três fontes
  isoladas e não saturadas. Usa a mediana em pixels de análise e maximiza
  1/HFR. Para Bayer, cada célula 2×2 gera um pixel de análise. A população,
  a posição das estrelas, o brilho e as dimensões devem ser comparáveis.
- Sem pico interno destacado, ou se a confirmação falhar, a busca é
  inconclusiva. O retorno ao centro só ocorre com sessão, posição, câmera
  e estado ocioso reconfirmados. Cancelamento, desconexão, posição incerta
  ou desligamento interrompem sem retorno automático. A janela nunca aumenta.

## Protocolo e configuração

Desde 25/12/2026 o driver valida o protocolo por leitura, sem exigir uma
versão específica do firmware. A escala e os limites vêm da controladora
após cada conexão. O driver compara o limite em micropassos de `:Fm#`
com o limite em µm de `:FM#` usando a escala de `:Fu#` e tolerância de
arredondamento. Uma resposta inválida impede o uso da amostra. A
recentralização também requer a opção Mid, compensação de temperatura
e rastreio desligados, além das verificações de sessão, limites e parada.

Quando o INDI fornece uma posição válida e o Ekos não fornece os conjuntos
ópticos, a API conserva a posição e sinaliza `trainError`. Desde 26/12/2026
`hardware.directManual` permite o ajuste manual quando o KStars está ausente
ou o Ekos está parado ou falhou ao iniciar e o agendador está ocioso.
O servidor verifica o estado da montagem, rastreio desligado, foco parado
e ausência de vídeo e captura. Repete a verificação a cada trecho do gesto.
Sem essas condições, o painel mantém a leitura e a parada. Uma sessão ativa
continua usando as verificações do perfil, inclusive no Live View.

Na verificação com a 10.30h a placa informou 2 µm por micropasso e
limites de 0 a 25.000. O trecho de configuração com 0,125 micropasso/µm
e curso de 50 mm corresponderia a 8 µm por micropasso e limite de 6.250.
Confirmar a configuração efetiva antes de usar distâncias em µm para
calibrar a lente. A PWA usa os valores lidos na conexão.

A taxa de 1 a 5 indica uma faixa relativa. A leitura de `:FW#`
em µm/s dividida pela de `:Fu#` em µm por micropasso dá a taxa nominal
em micropassos por segundo. O contador não mede o deslocamento da lente.

Versão informada pela placa em 22/12/2026 e fonte consultada
[OnStepX 10.30e](https://github.com/hjd1964/OnStepX/tree/6d8399e2cce233cb4dd018b0799856d74b9b7a33).
Ver [comandos do focador](https://github.com/hjd1964/OnStepX/blob/6d8399e2cce233cb4dd018b0799856d74b9b7a33/src/telescope/focuser/local/Focuser.command.cpp),
[controle do TMC2209](https://github.com/hjd1964/OnStepX/blob/6d8399e2cce233cb4dd018b0799856d74b9b7a33/src/lib/tmc/drivers/tmc2209/Tmc2209.cpp)
e [teste Nano](https://github.com/sm-192/TMC2209_Arduino/blob/HEAD/TMC2209_Arduino.ino).

O driver isolado 1.26 mantém ABS_FOCUS_POSITION e `:FG#` / `:FSn#` em µm
para o Ekos. Para a PWA, ASTROBERRY_FOCUS consulta `:FA#` (deve ser 1),
`:Fu#` (µm por micropasso), `:Fi#`, `:Fm#`, `:Fg#` e `:FT#`. A propriedade
ASTROBERRY_FOCUS_MOVE recebe FROM, TARGET, SESSION e TOKEN, reconfere a
origem e envia `:Fsn#` em micropassos. Exige ACK 1, posição exata e parada.
`:Frn#` soma ao alvo anterior sem ACK e por isso não é usado. A resolução já
inclui a subdivisão. Conversão para µm apenas para comparação, sem arredondar
o destino. Driver sem suporte, unidades inconsistentes, posição fracionária,
escala inválida ou telemetria antiga bloqueiam movimentos da PWA.

Leitura em 22/12/2026 com motor parado — 100 micropassos, 200 µm, escala
2 µm por micropasso, intervalo 0 a 25.000 e taxa 3 (base). FOCUS_MAX genérico
indicava 100.000, portanto não é usado como limite. As consultas de parâmetros
NV em GXA4 não retornaram dados utilizáveis. Zero nesses campos opcionais do
driver significa indisponível. A versão pode ignorar NV quando revert.all está
ativo. Não foi gravado nenhum parâmetro. Os valores seguintes são nominais.

| Parâmetro | Config.h fornecido | Teste Nano |
|---|---|---|
| Subdivisão | 1/64 | 1/16 |
| Frequência | 100 pulsos/s na base, mínima de 10 | até 6.250 pulsos/s antes do overhead |
| Corrente | 150 mA de pico, cerca de 106 mA RMS | 120 mA RMS |
| Retenção | padrão de 50% do pico | registrador específico do teste |
| Modo | padrão StealthChop e SpreadCycle em deslocamento rápido | PWM automático, toff 5, blank 24 |

Com o mesmo motor, a diferença angular nominal de velocidade é de 250 vezes.
Dez unidades antigas eram cinco micropassos a 1/64. O equivalente angular
a dez micropassos do Nano é 40 a 1/64. A quantização do driver e o resistor
de sense afetam a corrente efetiva. A placa não mede torque nem giro.

**Recomendação inicial** — manter o firmware atual durante a verificação
manual. Se depois for necessário comparar em 1/16, revisar somente
AXIS4_DRIVER_MICROSTEPS para 16 e AXIS4_STEPS_PER_MICRON para 0,125
(literal C++ `0.125`). Isso preservaria a velocidade angular nominal com
200 µm/s, resultando em 25 pulsos/s, 8 µm por pulso e 0 a 6.250 micropassos.
Exige nova leitura de escala e limites, nova referência e revisão da busca.
Não copiar ihold bruto, aumentar corrente ou acelerar sem validação específica.

## Segurança e testes

Se a posição lida ainda divergir do destino quando a OnStep informar parada,
o driver consulta novamente a posição e o estado antes de concluir o comando
aceito. A confirmação requer posição exata, parada e resposta válida.
Nenhum movimento é repetido automaticamente. Uma resposta de erro continua
bloqueando a conclusão mesmo quando o contador coincide com o destino.
O teste PTY injeta um último passo entre as leituras de posição e parada.
O teste da API cobre consultas simultâneas da câmera, montagem e foco.

O controlador usa exclusão de operações, identificação de sessão, cancelamento
e watchdog independente. Perda da ponte ou prazo excedido solicita parada
por FOCUS_ABORT_MOTION (`:FQ#`). A proteção de desligamento do Pi continua
ativa. Uma falha de rádio pode impedir a parada. O arquivo focus-active.flag
mantém o bloqueio até verificar a parada em caso de falha.

Testes em tests/verify-focus*.py, verify-focus-browser.cjs e controlador
virtual em verify-onstep-driver-pty.py. A validação física do agente exige
confirmação individual prévia de quantidade, sentido, velocidade e duração.
