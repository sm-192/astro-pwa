# Diagnóstico de latência — 16/12/2026

## Resultado

O atraso foi reproduzido sem iniciar motores: reaplicar a velocidade já
selecionada chega rapidamente ao INDI, mas a confirmação do driver pode levar
mais de dois segundos. O teste comparativo indica que as consultas periódicas
do driver são o principal gargalo reproduzido. Não foi medida a partida física
de um motor nesta etapa; isso continua exigindo confirmação do usuário.

Ambiente observado: `indi-bin` 2.2.1, driver `indi_lx200_OnStep` 1.26, Bluetooth
clássico RFCOMM, polling original de 1000 ms. Motores parados, rastreio desligado,
controles de teste e rotacionador desabilitados. Velocidade selecionada: índice 8,
Half-Max. Os probes reaplicaram esse mesmo valor, sem direção ou GoTo.

## Medições

| Trecho | Medida |
| --- | --- |
| Manipulador de clique até tentativa de fetch | 0,9 ms |
| GET Windows → Pi, sem renderização de navegador | 82,5–117,8 ms |
| Ping Windows → Pi | 5–21 ms, sem perdas nos três pacotes |
| Escrita do comando no canal INDI | 0,10–1,78 ms |
| Confirmação da mesma velocidade, polling de 1000 ms | 4,81; 996,73; 1342,92; 2076,53; 1251,96 ms |
| Confirmação da mesma velocidade, polling temporário de 5000 ms | 363,80; 1,97; 2,03; 1,93; 1,93 ms |

O polling foi restaurado para **1000 ms** em `finally`, e a restauração foi
conferida novamente por outro processo. O valor original ficou preservado em
`backups/latency-ab-20261216-055825/polling-original.json`. Não houve salvamento
permanente de configuração do driver nem reinício de serviços nesta investigação.

A observação passiva anterior encontrou aproximadamente 17 consultas por
rodada, com rodadas de 0,568–0,985 s. A comparação A/B é consistente com comandos
esperando a rodada de consultas terminar. A confirmação do INDI não equivale
a confirmação mecânica do motor nem mede toda a transmissão Bluetooth.

No navegador de teste com renderização por software, os GETs demoraram
403,7–598,2 ms. Como o mesmo computador mediu 82,5–117,8 ms com HTTP direto,
esses valores não devem ser atribuídos integralmente à rede nem generalizados
para o Chrome do usuário. O manipulador de clique foi medido com POSTs
substituídos por respostas falsas e todos os POSTs reais bloqueados.

## O que permanece igual

- Nenhuma direção, GoTo, tracking ON, Home, captura ou ângulo de rotacionador enviado.
- Velocidade final igual à inicial; motores e rastreio permaneceram parados.
- Política Bluetooth `RSWITCH SNIFF` apenas consultada, sem alteração. A presença
  de SNIFF na política não comprova que a conexão esteja nesse modo.
- Firmware, driver instalado, serviços, rede e pacotes preservados.
- Sem traces brutos, localização, endereços Bluetooth ou credenciais versionados.
- Parada, temporizador independente, habilitação e gerações de controle preservados.

## Próxima correção

Tratar a prioridade de comandos no driver: repartir as consultas em blocos
curtos e permitir atender movimento/parada entre elas, ou manter telemetria
complementar fora do caminho crítico. Preservar as consultas necessárias à
segurança e a ordenação das respostas seriais; não abrir uma segunda conexão
concorrente à porta da OnStep.

Aumentar permanentemente o intervalo de polling só reduz a frequência das
rodadas longas; ainda permite picos de demora. Não foi aplicado como solução
definitiva. Uma alteração de driver precisa ser preparada e testada isoladamente,
preservando o executável original. Headers de desenvolvimento INDI e CMake não
estavam disponíveis no Pi; nada foi instalado nesta investigação.

Para validar a solução depois, medir clique, envio, confirmação INDI, escrita
serial e observação física no mesmo teste autorizado. Não declarar o problema
resolvido apenas pela rapidez do HTTP ou pelo estado “movendo” do INDI.
