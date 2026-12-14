# Astroberry Power Control V0.4

Fonte do modulo ATmega328P 3,3 V / oscilador interno de 8 MHz, mantida junto da PWA para versionar os dois lados do protocolo. Copia integral do projeto Power_Module_Astroberry confirmado pelo usuario; nenhum firmware novo foi gravado nesta integracao.

## Compilar e gravar

Com PlatformIO instalado, execute `pio run` neste diretorio para compilar. O upload e uma acao fisica separada: `pio run --target upload` grava a flash via USBasp e verifica o resultado. Nao configura fuses, EEPROM nem lock bits; pode apagar o bootloader da flash existente. O ATmega deve estar previamente configurado para os 8 MHz internos. No Windows, USBasp usa WinUSB com AVRDUDE 8.1. O projeto utiliza o AVRDUDE do PlatformIO, sem caminho absoluto do AVRDUDESS.

Nao gravar/resetar o controlador enquanto ele sustenta a alimentacao do Pi: interromper o selo pode cortar energia sem shutdown. Validar primeiro com Pi desligado e alimentacao de bancada apropriada. Compilar nao aciona o hardware.

## Pinagem confirmada nesta montagem

- Bateria A3; divisor 10 kOhm / 1 kOhm (fator11), referencia ADC3,3 V.
- GPS vermelho D3, verde D2: CORRECAO confirmada pelo usuario, prevalece sobre a tabela anterior D2/D3 do prompt.
- Montagem D4; LED do botao D5; rele activeLOW D6; botao com INPUT_PULLUP D7.
- SDA A4 -> GPIO2/fisico3 do Pi; SCL A5 -> GPIO3/fisico5; GND comum.
- Nao interligar as saidas de alimentacao3,3V dos dispositivos.

## Protocolo

Endereco I2C0x08. Leitura bruta exata5bytes: estadoPower, bateriaLSB, bateriaMSB, estadoGPS, estadoMontagem. Escrita de1byte, sem registradores. Comandos01 shutdown,02 autoriza corte30s depois; GPS10 semfix,11 fix2D,12 fix3D; montagem20 parada,21 tracking,22 GoTo. TelemetriaGPS usa0/1/2; nao confundir comfix0/2/3 do gpsd.

Botao longo2s solicita shutdown; pressionamento inicial de partida ignorado ate soltar. Bateria abaixo9600mV por10s tambem solicita. O rele so corta apos02; nunca antecipar esse comando pela PWA. Timer30s preservado. O Pi tem protecao adicional autorizada: host_shutdown_mv9600 inicia shutdown na primeira leitura valida <=9600, sem esperar10s. Este limiar e configuracao do Pi, nao alteracao do firmware.

## Comportamento de bancada

O setup assume o selo imediatamente ao receber alimentacao, inclusive via USBasp. Nao existe um modo de armamento separado. A3 sem bateria pode disparar LOW_BATTERY apos10s; POWER_LED pisca em shutdown solicitado/corteaguardando, fica fixo no funcionamento normal. GPSvermelho pisca semfix, amarelopiscante2D, verdefixo3D. Montagem apagado/parada, fixo/tracking, piscando/GoTo.

Serial9600 inclui diagnosticos e comandos destrutivos SHUTDOWN/CUT/OFF. OFF corta imediatamente e nao deve ser usado com o Pi ligado. Nao conectar serial/hardware sem conferir niveis3,3V e alimentacao.

## Limites de validacao

Fonte compila (7426bytesflash/470RAM). Comunicacao real5bytes e eco de todosindicadores confirmados no Pi14/12/2026. Firmware em execucao nao fornece versao/hash porI2C: sua igualdade binaria comesta fonte nao pode ser comprovada remotamente. CalibracaoADC e comportamentoeletrico/rele exigem validacao fisica. Nenhum teste de corte real realizado nesta entrega.

## Ajuste GPS2D por PWM - 14/12/2026

GPS2D agora pisca500msaceso/500msapagado. Ajustar GPS_2D_RED_LEVEL255 e GPS_2D_GREEN_LEVEL96 no inicio do main.cpp; se ainda ficar verde, reduzir GREEN_LEVEL. Valores sao0..255 com32niveis efetivos (~8unidades porpasso); cor depende dosLEDs/resistores e ainda nao validada fisicamente.

D2 nao temPWMhardware: Timer2 CTC geraPWMsoftware nosDOIScanaisD3vermelho/D2verde em~504Hz(8MHz/prescaler8/OCR2A61/32fases). ISR usaPORTD apenasbits2/3; Timer0/millis, D4montagem/D5POWER/D6rele permanecem comseucontrole original. Timer2 ficareservado: nao usar tone()/analogWriteTimer2 junto. O corte desabilitaTimer2 e zeraamboscanais paraimpedirreacendimento. GPSsemfix continua vermelho piscante;3D verdecontinuo. Protocolo/limiares/temporizadoresenergia intactos.

Validacao: compilacao AVR e tests/verify-power-firmware.py comg++/registradoresArduino falsos exercitam o firmwareREAL semhardware. Teste nao mede jitterCPU, cor/eletrica oulatenciaI2Cfisica. Fonte atualizada, NAOgravada; MCU ainda executa firmwareanterior ateupload presencial. Encerrar oPi antesdeprogramar/resetar o controlador que sustenta seu rele.
