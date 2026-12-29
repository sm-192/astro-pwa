# Diagnóstico do foco E0 na FYSETC E4

Projeto temporário de bancada para ESP32, independente da PWA e da OnStepX.
O controle é pelo monitor serial USB. Não precisa de encoder, câmera, GPS
ou Bluetooth. O programa não faz homing nem conhece os batentes da lente.

## Antes da gravação

1. Guarde o firmware OnStepX que funcionava e sua configuração, inclusive os
   parâmetros personalizados. A gravação substitui o programa da E4. O projeto
   não faz backup nem restauração de NVS. Não use a opção de apagar toda a flash.
2. Desconecte a montagem da PWA. Com a placa totalmente desenergizada,
   inclusive sem USB, deixe apenas o motor de foco em E0. X, Y, Z e E0
   compartilham a habilitação GPIO25. Nunca manuseie cabos de motor energizados.
3. Confira a revisão da placa e o jumper já usado pelo projeto entre o
   sinal Z-MIN (GPIO15) e PDN. Esse sinal deve estar livre de sensores.
   O diagnóstico tenta ler e escrever pelo mesmo fio em coletor aberto
   (open drain). Uma ligação que só permite escrita pode falhar no teste.
   Não use 5 V nos GPIOs. Use a alimentação prevista para a E4.
4. No VS Code, abra a pasta que contém este `platformio.ini`. Use o ambiente
   **e4-foco**, confira a porta USB da E4 e use **PlatformIO → Upload**.
   Feche outros programas que ocupem a porta. O upload pode reiniciar a
   placa. Abra **Monitor** a 115200, 8N1, fim de linha LF. Não envie macros.

## Primeiro teste sem movimento

Na versão que exibe **E4 E0 v2**, digite **STATUS** e pressione Enter.
Use apenas a palavra, sem aspas ou sequências de escape. STATUS e STOP
aceitam LF, CR ou CRLF, letras minúsculas, espaços externos e o marcador
UTF-8 inicial. Linhas vazias são ignoradas. Se surgir **RX invalido**,
guarde a linha HEX. O esperado para STATUS é **53 54 41 54 55 53**.
GO continua exigindo maiúsculas e LF ou CRLF.
A saída de habilitação fica desativada durante a consulta.
O código consulta IOIN, DRV_STATUS e IFCNT dos quatro drivers integrados.
Os endereços são X=1, Y=3, Z=0 e E0=2. O esperado é quatro linhas OK e
`UART OK / OFF`. Se aparecer `SEM UART` ou `BLOQUEADO`, salve a saída completa
e interrompa o teste. A ausência de resposta pode indicar problema de retorno
na linha compartilhada, alimentação, endereço ou jumper. Não comprova falha
no motor. Não há fallback para movimento sem comunicação confirmada.

## Controle digital

Cada linha terminada com Enter solicita no máximo um deslocamento. Use
maiúsculas. Comece com o menor valor e acompanhe a lente, longe dos batentes.
O sinal indica o nível de DIR e o sentido físico depende da ligação das bobinas.
Não há garantia de que o movimento inverso elimine a folga.

| Comando | Efeito |
|---|---|
| `STATUS` | Consulta os drivers com saídas desativadas |
| `GO +1` | Um micropasso no sentido positivo, 250 Hz, StealthChop |
| `GO -1` | Um micropasso no sentido oposto |
| `GO +10 250 QUIET` | Dez pulsos em StealthChop |
| `GO -10 250 SPREAD` | Dez pulsos em SpreadCycle |
| `STOP` | Mantém as saídas desativadas ou interrompe o movimento |

Durante o pulso, qualquer byte recebido interrompe a série. No monitor do
projeto, pressione espaço para interromper e Enter antes de digitar outra
linha. Se o terminal enviar apenas linhas completas, pressione Enter.
Um percurso curto pode terminar antes da reação humana. A perda do USB
não é detectada como parada. Há limite de 300 pulsos e janela de software
de 1,35 s por série. A habilitação é retirada ao fim, sem torque de retenção.
Não conte com isso como proteção mecânica. Interrompa se sentir aquecimento,
batida, vibração contínua ou esforço da lente.

A sintaxe completa é `GO <sinal><1..300> [250|1000|6250] [QUIET|SPREAD]`.
As frequências são alvos em pulsos por segundo. O tempo de execução do código
reduz a frequência efetiva. A opção 6250 reproduz os intervalos de 80 µs do
Nano. Para comparar modos, mantenha a quantidade, o sentido e a frequência
iguais quando houver curso disponível. Não aumente o curso às cegas.

## Interpretação

- Antes de habilitar, desativa X/Y/Z por TOFF=0, confere a leitura e verifica
  o incremento de IFCNT de cada escrita. STEP do E0 é GPIO16 e DIR é GPIO17.
- TMC2209 com 1/16, sem interpolação, PWM automático, TOFF 5, TBL 1, VSENSE 1,
  referência interna e resistores externos. IRUN 2 corresponde à quantização
  do pedido de 120 mA do Nano com R110, cerca de 92 mA RMS teóricos.
  IHOLD 0 é o código mínimo. A corrente real não é medida. Não há ajuste de
  corrente pelo terminal. Não se copia o IHOLD 50 do Nano.
- MSCNT é a fase elétrica módulo 1024. Com 1/16, cada pulso equivale a 16
  contagens. O programa compara o sinal esperado com DIR. Um sentido invertido
  pode inverter a diferença. Múltiplos de 64 pulsos podem voltar à mesma fase.
  Uma mudança comprova atividade do sequenciador, sem confirmar torque ou giro.
- Para retornar à PWA, regrave a OnStepX com a configuração correta e confira
  posição, rastreio automático, perfil e pareamento antes de reconectar motores.
  Desenergize a E4 antes de alterar a fiação.

## Verificação sem hardware

Compile com `pio run`. Em Linux com g++, execute
`g++ -std=c++17 -Wall -Wextra -Werror test/bench.cpp -o /tmp/e4-test && /tmp/e4-test`.
O teste substitui os pinos, o relógio e a UART por dispositivos em memória.
Ainda é necessário validar a placa real.

Fontes consultadas incluem [FYSETC E4](https://github.com/FYSETC/FYSETC-E4),
[mapeamento OnStepX 10.31a](https://github.com/hjd1964/OnStepX/blob/02f95e39a/src/pinmaps/Pins.FYSETC_E4.h),
[TMC2209](https://www.analog.com/media/en/technical-documentation/data-sheets/TMC2209_datasheet_rev1.08.pdf)
e [teste do Nano](https://github.com/sm-192/TMC2209_Arduino).
