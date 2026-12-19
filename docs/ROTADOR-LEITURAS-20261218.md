# Rotacionador: diagnóstico real por consultas — 18/12/2026

Pi confirmado por SSH direto. Driver INDI desconectado e sem descritor aberto em
`/dev/rfcomm0`. Consultas feitas diretamente pelo Bluetooth em porta exclusiva,
sem inicialização pelo driver, comandos de movimento, enable, Home, zero,
calibração, corrente ou gravação de firmware. Descritor fechado ao terminar.

## Respostas observadas

| Consulta | Resposta | Interpretação limitada |
|---|---|---|
| GVP | On-Step | Identificação do controlador |
| GVN | 10.29f | Versão anunciada |
| GX98 | R | Rotacionador anunciado pelo firmware |
| rG | +000*00 | Posição informada 0°, não medição por encoder |
| rI / rM | -90 / 90 | Limites anunciados |
| rT | S3 | Parado; seleção de velocidade informada pelo firmware |
| rD | 0.50625 | Graus por passo informados, calibração a conferir |
| rW | 10.0 | Velocidade de GoTo anunciada em graus/s |
| rb | 0 | Compensação de folga anunciada |
| GXA3,M | Step/Dir, TMC2209 (UART) | Modelo declarado do eixo 3 |
| GXU3 | 0 | Consulta sem telemetria útil; não comprova falha elétrica |
| GXA3,0 até GXA3,6 | 0 | Parâmetros detalhados indisponíveis por esse protocolo/estado |

0,50625°/passo equivale aproximadamente a 1,9753 passos por grau. Não inferir erro
sem conhecer motor, microsteps e transmissão. Não houve alteração desse valor.
Ausência de retorno detalhado não significa corrente zero. Reconhecimento do
modelo também não comprova comunicação elétrica saudável com o TMC2209.

Usuário confirmou ligação no conector Z. O pinmap público FYSETC E4 associa
AXIS3/rotacionador a Z (STEP GPIO14, DIR GPIO12; endereço TMC mapeado 0) e
AXIS4/foco a E0. A configuração efetivamente compilada ainda não foi fornecida;
não afirmar que não há personalizações ou conflito com outro eixo.

As correções anteriores de ACK e sinal estão implantadas e passaram em PTY.
O formato com separadores ':' é aceito pelo parser público OnStepX, assim como
'*'; trocar o separador sem evidência não constitui correção.

## Próximo diagnóstico

Teste físico individual somente após confirmação: conectar OnStep, confirmar
parada dos eixos, comparar alvo/ACK/posição/estado com observação do rotacionador.
Se houver rejeição, investigar estado/protocolo. Se a posição avançar sem motor,
conferir STEP/DIR/enable, configuração e corrente do driver, alimentação e saída
Z. Se houver movimento desproporcional, calibrar passos por grau com medidas.
Não modificar corrente ou firmware por tentativa sem dados do conjunto.

Backup dos registros no Pi: `backups/rotator-readonly-20261010-042118`.
Nome usa RTC sem sincronismo; a sessão é de 18/12/2026.

Fontes públicas consultadas:
[pinmap FYSETC E4](https://github.com/hjd1964/OnStepX/blob/main/src/pinmaps/Pins.FYSETC_E4.h),
[comandos do rotacionador](https://github.com/hjd1964/OnStepX/blob/main/src/telescope/rotator/local/Rotator.command.cpp).
Estas fontes atuais não substituem a configuração compilada da versão instalada.


## Teste fisico autorizado e causa identificada
Usuario autorizou teste unico +30graus e repeticao instrumentada, cada qual precedida de aviso. Ambas as solicitacoes foram rejeitadas, posicao0; usuario relatou sem movimento/ruido, motor energizado. STOPfinal confirmouRA/DECparados/rastreioOff. Instrumentacao nova ASTROBERRY_ROTATOR_COMMAND captura resultado/transporte e GE imediatamente apos rejeicao. Codigo real09=CE_PARKED: rotacionador estacionado, independente de RA/DECdesestacionados. Desestacionamento INDIpadrao e ignorado quando montagemja esta desestacionada; comandoOnStephRglobalpodeatingiroutroseixos. NenhumhRglobalnemresetzeroenviado. ReferenciaespecificarZsomente aposconfirmacaoindividual; aguardandoresposta. Instrumentacao compilada/PTYvalidada(17.86ms) eimplantada; GUIexplicacodigo09. BackupPi rotator-command-error-20261010-042433.


## 18/12/2026 - Referencia zero do rotador confirmada pelo usuario
Usuario confirmou posicao fisica atual0graus e autorizou referencia especifica. AposSTOPe desconexaoINDI, portaBluetoothexclusiva; antesrG+000*00/rTS3. Enviado rZ umaunica vez, sem pedido de giro e semhRglobal. DepoisGE00/rG+000*00/rTS3: comando aceito, parado. Nenhuma alteracaoRA/DEC/limites/firmware/calibracao de passos. Novo teste+30solicitado separadamente; aguardarconfirmacao. BackupPi rotator-zero-20261219-023029 (UTC).


## 18/12/2026 - Teste apos referencia; polling e calibracao investigados
Teste unico +30 autorizado e avisado. OnStep aceitou o alvo, mas usuario nao percebeu giro/ruido. INDI manteve0 e operacao expirou; STOPfinal adicional confirmou parado/semrastreio. Leitura direta apos desconexao: rG+029*52/rTS3. Isso e posicao calculada pela controladora, nao encoder ou prova de movimento mecanico.
Trace passivo: nenhuma consulta rG/rT durante7s apesar de POLLING_PERIOD1000. Fonte INDI permitia restaurar m_RememberPollingPeriod0 nos STOPs. Corrigidos fallback para periodo configurado e reinicio do timer. Driver agora publica resolucao rD somenteleitura; conclusao considera meiaetapa+precisao do protocolo, limitada0.5grau, evitando falso timeout por quantizacao. Drivercompilado ePTYpassaram, incluindo STOPsrepetidos, resolucao, ACK/sinal e erros. ACKsintetico26.17ms. Implantado ocioso; leitura realPWA29.8666667/step0.50625, igual firmware; estadoidle, erroNone, rastreioOff/eixosparados aposSTOP.
Config real encontrado em Documents/PlatformIO/Projects/Power_Module_Astroberry/config.h, somente leitura sanitizada: FYSETCE4, AXIS3TMC2209, velocidade10, steps1.9753, microsteps32, IRUN1000mA, statusOFF, limites-90/+90; AXIS4focoTMC2209, AXIS5naodefinido. Nao copiar arquivo completo nem alterar/uploadar firmware. Usuario informou motor200passos e polia16T no motor; falta dentes da outra polia. Formula correta: steps/grau=(200*32*dentesSaida)/(360*16)=1.111111*dentesSaida. Valor atual equivale a polia1.78dentes, incompatível com conjunto informado; teste30gera~59pulsos/~3.32graus no eixo motor a32microsteps efetivos. Movimento pequeno pode nao ter sido percebido; falha eletrica nao excluida. Nao escolher calibracao por tentativa. Proximo passo: numero de dentes e validacao visual individual, sem novos movimentos sem confirmacao.
BackupPi rotator-polling-20261219-024305. Nenhum parametro/corrente/firmware OnStep alterado nesta etapa.


## 19/12/2026 - Teste maior equivalente a 200 pulsos
Usuario autorizou individualmente rotador negativo, +29.8667 para -71.3833graus, avelocidadeconfigurada10graus/s, watchdog30s. Resolucao lida0.50625grau/passo, limite-90/+90; 400pulsos nao caberiam na faixa. Alvo aceito, telemetria atualizou progressivamente29.8667/27.8333/7.5833/-12.15/-33.9167/-54.1667/-71.3667, finalOk/idle/erroNone. STOPfinal confirmado; RADECparados e trackingOff. Usuario confirmou nenhumgiro/ruido. Deslocamento esperado no motor200passos/32microsteps ~11.25graus. Isso confirma processamento e posicao logica, nao sinal STEP medido nem giro mecanico.
Nao repetir movimento sem nova confirmacao. Investigar firmware/saidaZ STEP/DIR, UART/TMC2209 e potencia; nao atribuir ausencia apenas a calibracao. Arquivo fornecido tem AXIS3_DRIVER_STATUSOFF, semtelemetriaeletrica util viaGXU3. Nenhuma alteracao de status/corrente/firmware executada neste teste. Config121preparado continua pendente de compilacao/gravação. BackupPi rotator-200-pulses-20261219-031623.
