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
3. Use como referência a **primeira figura do [manual OnStepX para E4](https://onstep.groups.io/g/main/wiki/32747)**.
   Na orientação da figura, o fio verde sai do pino superior do par preto
   ZDIAG_EN (JP3, lado lógico Z_MIN, GPIO15) e chega ao TXD (M-TX).
   O conector branco P12 passa pelo optoacoplador U10. Deixe os pinos
   GPIO21 e GPIO22 livres para o uso previsto pela OnStepX. Não ligue
   o GPIO15 diretamente ao RXD nem a um pino de alimentação. Confira a
   revisão e o [esquema da V1.0](https://github.com/FYSETC/FYSETC-E4/blob/main/hardware/FYSETC%20E4_V1.0%20SCH.pdf)
   antes de qualquer alteração. Use a alimentação prevista para a placa.
4. No VS Code, abra a pasta que contém este `platformio.ini`. Use o ambiente
   **e4-foco**, confira a porta USB da E4 e use **PlatformIO → Upload**.
   Feche outros programas que ocupem a porta. O upload pode reiniciar a
   placa. Abra **Monitor** a 115200, 8N1, fim de linha LF. Não envie macros.

## Primeiro teste sem movimento

Na versão que exibe **E4 E0 v10**, digite **STATUS** e pressione Enter.
Use apenas a palavra, sem aspas ou sequências de escape. STATUS e STOP
aceitam LF, CR ou CRLF, letras minúsculas, espaços externos e o marcador
UTF-8 inicial. Linhas vazias são ignoradas. Se surgir **RX invalido**,
guarde a linha HEX. O esperado para STATUS é **53 54 41 54 55 53**.
GO continua exigindo maiúsculas e LF ou CRLF.
A saída de habilitação fica desativada durante a consulta. Com o único fio
do manual, a resposta esperada é **TX15 ECO LOCAL OK** e **BLOQUEADO / OFF**.
Isso confirma apenas o eco no próprio ESP32, mesmo se o jumper estiver ausente.
O mapa OnStepX com Serial A ativa deixa a recepção dos drivers desligada.
Não é possível confirmar os registradores pelo eco.

### Retorno opcional exclusivo do diagnóstico

Este passo adicional não faz parte do manual. Apenas na V1.0 com SDA livre,
sem periféricos I²C e após identificar os sinais no esquema, pode-se usar
um retorno temporário de **M-RX (RXD, P18.2)** para **SDA (GPIO21, P17.2)**.
Mantenha o fio verde original. Faça qualquer mudança com a alimentação e o
USB desligados. Não conecte os pinos de alimentação. Em caso de dúvida
quanto aos conectores ou à revisão, interrompa o teste. Retire o retorno
antes de voltar à OnStepX para não misturar a UART com o barramento I²C.

Com esse retorno, **STATUS RX** primeiro verifica o eco local de TX15
e só então usa GPIO21 como entrada. O esperado na primeira linha é
`TX15 ECO LOCAL OK RX(4) 05 02 06 34`. Se o eco falhar, a consulta
externa é interrompida. Repita STATUS RX após corrigir a causa.
O código consulta IOIN, DRV_STATUS e IFCNT dos quatro drivers integrados.
Os endereços são X=1, Y=3, Z=0 e E0=2. O esperado é quatro linhas OK e
`UART OK / OFF`. Se aparecer `SEM UART` ou `BLOQUEADO`, salve a saída completa
e interrompa o teste. A ausência de resposta pode indicar problema de retorno
na linha compartilhada, alimentação, endereço ou jumper. Não comprova falha
no motor. Não há fallback para movimento sem comunicação confirmada.

### Teste exclusivo do E0

Use **GO E0** somente com X, Y e Z fisicamente desconectados. A placa
compartilha a habilitação e o firmware não detecta motores conectados.
Com o retorno RX21 instalado, envie **STATUS E0**. Essa consulta verifica
somente o endereço 2, sem escritas, e deve terminar em **E0 OK / OFF**.
Se a lente estiver livre, longe dos batentes, **GO E0 +1** pede um único
micropasso. A sintaxe dos demais parâmetros é a mesma de **GO**.

O programa ainda tenta desativar cada saída vazia por TOFF=0. Se não
conseguir confirmar, informa o endereço e prossegue apenas em **GO E0**.
Os drivers sem confirmação podem ficar habilitados durante o pulso.
As verificações do E0 continuam obrigatórias. A exceção vale só para
aquele comando. **STATUS RX** e **GO** mantêm a verificação completa.

### Como interpretar o retorno

Na v6, o diagnóstico detalhado também aparece durante o comando **GO**.
Se a resposta estiver ausente ou inválida, o programa espera 15 ms e
consulta o mesmo registrador mais uma vez. **RELEITURA OK** indica
recuperação. **RELEITURA FALHOU** em um driver obrigatório antes dos pulsos bloqueia o movimento.
Uma falha na verificação final ocorre com as saídas já desligadas.
Escritas e movimentos nunca são reenviados. Uma resposta válida que
indique falha do driver continua bloqueando o teste.

Na v4, uma leitura válida de IOIN seguida de RX(3) em DRV_STATUS (6F)
pode indicar que a nova consulta começou antes da liberação da linha.
O [TMC2209, seção 4.1.2](https://www.analog.com/media/en/technical-documentation/data-sheets/TMC2209_datasheet_rev1.08.pdf#page=19)
mantém a saída ativa por quatro tempos de bit após a resposta.
A v5 aguarda 1250 µs (24 tempos de bit a 19200 baud) após cada leitura.
Use **STATUS RX** para conferir os quatro endereços com as saídas desligadas.
Uma leitura incompleta persistente continua bloqueando o movimento.

Na v3, configurar o sentido do GPIO15 após associá-lo à UART1 desfazia
a associação no ESP-IDF 4.4.7. A v4 configura o sentido primeiro, verifica
o roteamento da matriz GPIO e testa o eco antes de consultar os drivers.
Uma falha com RX(0) na v3 não permite concluir que algum driver falhou.

O monitor USB continua em 115200 baud. A UART dos drivers opera em 19200.
Com o retorno opcional, o primeiro campo informa o repouso no GPIO21. Um zero
persistente sugere que a linha não retorna ao nível alto. A seguir, em caso
de falha, aparecem endereço, registrador, pedido TX e bytes efetivamente
recebidos. TX mostra os bytes solicitados ao periférico, sem comprovar
que chegaram fisicamente ao driver.

- **SEM RX** indica ausência de bytes, inclusive de eco local.
- **SO ECO** indica que o ESP32 recebeu apenas os quatro bytes da consulta.
- **CRC INVALIDO**, **CABECALHO INVALIDO** ou quadro incompleto exigem
  conferir o caminho elétrico e a qualidade do sinal.
- A resposta de oito bytes é aceita com ou sem eco exato do pedido.
  Endereço de resposta, registrador e CRC são obrigatórios. Registros
  sem leitura válida não são exibidos como se tivessem valor zero.

## Controle temporário com KY-040 na v10

O encoder é um comando manual e não mede o eixo da lente. Para E4 V1.0,
confira o esquema e as marcações antes de conectar. Com toda a alimentação
removida, inclusive USB, verifique se X-MIN e Y-MIN estão livres, sem Hall
e sem pontes de DIAG em JP1 e JP2. Preserve a UART em GPIO15 e GPIO21.
Use CLK no sinal X-MIN (P5.1, GPIO34), DT no sinal Y-MIN (P6.1, GPIO35)
e GND no terra de um desses conectores (pino 2). Deixe SW isolado.
Use somente um ponto confirmado de 3,3 V para o + do módulo com pull-ups.
Não use o 5 V do conector de expansão. Se houver dúvida, pare antes de ligar.

1. Envie **ENC TEST** com LF ou CRLF e gire devagar nos dois sentidos.
   O monitor deve mostrar **ENC +** e **ENC -** por ciclos completos.
   As saídas ficam desligadas. Envie **STOP** e aguarde **ENC OFF**.
2. Com apenas E0 conectado e a lente livre nos dois sentidos, confira
   **STATUS E0**. Envie **ENC E0** e espere **ENC E0 LIVRE**.
   O programa configura o driver uma vez, em QUIET. O primeiro ciclo
   completo e cada inversão comandam 10 micropassos. Abaixo de 50 ms
   entre ciclos no mesmo sentido, a quantidade sobe para 20 e depois 40.
   Com 50 ms ou mais entre ciclos, volta a 10. Cada pulso usa 80 µs em
   nível alto e 80 µs em nível baixo, como no Nano.
3. Não há limite de ciclos nem detecção de batentes. Comece devagar e
   acompanhe a lente. Ao parar o giro, termina apenas a série em curso.
   Não há fila. Giros muito rápidos podem se perder durante os pulsos
   ou as verificações de UART. O motor perde a retenção após 500 ms
   sem giro. Após 30 s de inatividade o modo encerra. Para sair antes,
   envie **STOP**. Qualquer entrada serial encerra a sessão e descarta
   comandos pendentes. Espere **ENC OFF** antes de outro comando.
4. A cada 250 ms enquanto habilitado, o firmware verifica falhas e
   compara MSCNT com o saldo de pulsos desde a última conferência.
   Falha do E0 ou divergência desarma a sessão. O encoder é manual,
   portanto a conferência não detecta travamento mecânico da lente.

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

- Antes de habilitar, tenta desativar X/Y/Z por TOFF=0, confere a leitura e verifica
  o incremento de IFCNT de cada escrita. STEP do E0 é GPIO16 e DIR é GPIO17.
- TMC2209 com 1/16, sem interpolação, PWM automático, TOFF 5, TBL 1, VSENSE 1,
  referência interna e resistores externos. IRUN 2 corresponde à quantização
  do pedido de 120 mA do Nano com R110, cerca de 92 mA RMS teóricos.
  IHOLD 0 é o código mínimo. A corrente real não é medida. Não há ajuste de
  corrente pelo terminal. Não se copia o IHOLD 50 do Nano.
- MSCNT é a fase elétrica módulo 1024. Com 1/16, cada pulso equivale a 16
  contagens. Com GCONF.shaft=0, o comando positivo coloca DIR em nível alto
  e diminui MSCNT. A v8 reconhece 8 → 1016 como um pulso positivo e
  1016 → 8 como um negativo. A correção preserva o sentido dos comandos.
  Múltiplos de 64 pulsos podem voltar à mesma fase.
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
