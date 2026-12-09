# OnStep, conexao e preparacao para sensores Hall

## Validado em 09/12/2026

- ONSTEPX ja pareado/confiavel, conectado por Bluetooth Classic SPP/rfcomm.
  Driver real `indi_lx200_OnStep`, firmware observado On-Step 10.29f.
- PWA consegue anexar o perfil local existente OnStep/GPSD ao Ekos, inclusive
  depois de reiniciar apenas a ponte. Nao abre outra ligacao Bluetooth, nao
  reinicia INDI e nao conecta todos os dispositivos do servidor compartilhado.
- A camera declarada pode permanecer ausente. A anexacao nao inicializa Capture,
  foco ou rotador. Os botoes de conectar/desconectar global ficam bloqueados.
- Anexar uma sessao ja ativa nao troca o perfil nativo: confirma a montagem
  existente e usa sua telemetria. Nao afirma ter iniciado esse Ekos/perfil.
- Antes de aceitar a anexacao, exige driver real OnStep, conexao presente,
  tracking desligado, direcoes inativas e propriedades de movimento/Home/park
  fora de Busy/Alert. Estados incertos nao autorizam operacao.
- Montagem pronta, ociosa, controles desarmados; limites nativos continuaram
  desativados. Nenhum GoTo, Home, park/unpark, foco ou rotacao foi executado.

O tracking estava ligado na primeira leitura, antes de iniciar Ekos pela PWA.
Foi enviado exclusivamente TRACK_OFF e confirmado estado Idle/Off. A origem
desse tracking ainda precisa ser investigada. Antes de conectar motores, revisar
a inicializacao do controlador/driver; `TRACK_AUTOSTART OFF` e uma configuracao
do firmware a conferir na proxima compilacao, nao uma afirmacao sobre o valor
atual. Nao implementar um watchdog que desligue tracking legitimo de usuarios.

## GPS durante a conexao real

O GPS foi acompanhado enquanto o trabalho independente de sinal progredia.
Evoluiu de busca para 2D e depois 3D/UTC GNSS confiavel. O relogio Linux selecionou
GPS, e a sincronizacao nativa foi validada COM Ekos/OnStep conectados e ociosos.
Localizacao KStars conferiu com GPS; horario astronomico teve discrepancia
equivalente a 0,39 segundo na conferencia por tempo sideral, sem registrar
coordenadas. PWA tambem preencheu automaticamente os campos ociosos.

Foi corrigida uma incompatibilidade encontrada no teste real: esse KStars
exporta Focus.status por trem optico, retornando uma estrutura de enum, em vez
de uma propriedade simples. A guarda confere todos os nomes de trens por
leitura do banco nativo, sem salvar/alterar nomes ou configuracoes. Para Mount
sem meridianFlipStatus, exige estado nativo idle/parked e propriedades INDI
ociosas. Erros desconhecidos continuam bloqueando a sincronizacao.

Antes do fix, o Pi estava com data antiga do RTC; NTP permaneceu apenas para
comparacao e nao foi usado para corrigir essa data. Por isso o backup deste
trabalho se chama `backups/stage2-onstep-20261010-041500`, apesar de a data da
sessao ser 09/12. A hora/data foram corrigidas pelo GPS quando ficou valido.

## Homing por Hall

A PWA mostra as capacidades anunciadas e deixa a referencia como desconhecida.
O driver atual anuncia apenas TELESCOPE_HOME.GO e SET, sem SEARCH. Isso nao
comprova presenca, configuracao ou funcionamento dos sensores Hall.

**Go/Set nao devem ser tratados automaticamente como busca por sensores.** Na
fonte INDI consultada, essas acoes mapeiam comandos distintos do protocolo
OnStep. Nenhum deles foi enviado neste teste. ROTATOR_HOME tambem e separado.
Nenhuma rota de comando Home foi habilitada na PWA.

Antes de implementar a busca real:

1. Conferir firmware/pinagem, tipo e polaridade dos sensores dos dois eixos,
   niveis eletricos, pull-ups, filtragem e limites mecanicos.
2. Confirmar o comando de busca realmente suportado pelo firmware/driver, a
   telemetria de progresso, a referencia atingida e os estados de falha.
3. Validar presencialmente cada eixo, sentido, velocidade, recuo e parada.
4. Implementar confirmacao, exclusao com captura/GoTo/foco/rotacao, cancelamento
   e timeout, sem repetir o comando apos perder conexao.
5. Manter Home, estacionamento e alinhamento polar como estados distintos.

Motores/sensores, GoTo, precisao de apontamento e reconexao Bluetooth fisica
continuam pendentes de teste presencial. A recuperacao da ponte foi validada
sem derrubar a ligacao Bluetooth nem induzir movimento.

## Verificacoes

Fixtures de sessao/GPS, D-Bus isolado de montagem, API e assets passaram.
Edge/CDP em 900x410 confirmou perfil anexavel, bloqueio de conexao global,
telemetria real, Home desconhecido e observador GPS automatico, com ZERO POSTs
de equipamentos na verificacao visual e sem erros JavaScript. Isso nao
substitui teste fisico no Redmi. O teste real da API enviou somente anexacao;
nenhum comando de movimento/captura foi solicitado.

Fontes primarias consultadas:
[driver INDI OnStep](https://github.com/indilib/indi/blob/master/drivers/telescope/lx200_OnStep.cpp),
[configuracao OnStepX](https://github.com/hjd1964/OnStepX/blob/main/Config.h).
