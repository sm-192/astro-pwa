# Investigação de meridiano e rotacionador — 17/12/2026

Usuário confirmou RA e DEC funcionando perfeitamente e melhora de resposta após
o driver cooperativo. Depois encontrou limite de meridiano e rotacionador sem
movimento. Não pode acompanhar testes de motores nesta sessão.

## Evidências e limites

SSH direto confirmado. Energia normal, 11,816 V na leitura inicial. OnStep
desconectada do INDI, sem erro atual e sem propriedades conectadas do rotador.
Isso não prova que o erro anterior desapareceu ou que o firmware não tem rotador.
Não conectar automaticamente: inicialização pode ativar rastreio no firmware.
Journals atuais não contêm as mensagens específicas da falha anterior. Não foi
encontrada configuração de compilação OnStep nesta árvore ou no run do projeto.

Na fonte INDI 2.2.1 fixada pelo projeto, ERR_MERIDIAN vira
`Meridian Limit (W) Exceeded`. Na PWA, `NativeMount.move`, `track` e `rotate`
recusam qualquer `controllerError` diferente de ausência de erro. Logo, quando
esse erro está presente, a PWA bloqueia ambos os sentidos e o rotacionador antes
de enviar movimento. O comportamento foi confirmado com fixtures, não reproduzido
na controladora conectada nesta sessão. Guardas permanecem intactas.

Na bancada, posições virtuais continuam acumulando deslocamento, mesmo sem
transmissão mecânica para uma montagem. Esse cenário é compatível com atingir
limites; confirmar posição, lado do pier, limites e rastreio na próxima conexão.
Não atribuir a causa física/firmware somente a essa hipótese.

## Caminho do rotacionador

O driver identifica capacidade via consulta `:GX98#`, aceitando R ou D.
Lê posição `:rG#`, limites `:rI#`/`:rM#` e estado `:rT#`.
O alvo absoluto passa por `ABS_ROTATOR_ANGLE` e é traduzido pelo driver para
`:rS...#`. A PWA não fala com uma porta física separada: o firmware encaminha
o comando ao eixo configurado. Gestos só planejam; é preciso habilitar e confirmar.

Segundo a configuração pública OnStepX, o rotacionador é AXIS3; modelo do driver,
passos por grau, corrente, microsteps, limites e pinmap/porta devem corresponder
ao hardware. Configuração pública não comprova o que está gravado nesta E4.
Configurações persistentes podem prevalecer sobre valores compilados.
Outro caso possível: ângulo solicitado já igual ao informado; a PWA não envia
movimento quando a diferença é até 0,1 grau. Informação do driver não é encoder.

## Próxima validação, somente com autorização específica

1. Usuário presente: conectar e ler erro, posição, pier, limites E/W e estado de
   rastreio; não limpar limites nem enviar Home/sync automaticamente.
2. Conferir referência e procedimento de recuperação compatível com o firmware
   instalado. Não habilitar recuperação que contorne limites sem análise mecânica.
3. Ler reconhecimento do rotador, limites, posição e estado. Se não anunciado,
   conferir Config.h e porta AXIS3; se anunciado, distinguir bloqueio da PWA,
   rejeição/timeout do driver e comando aceito sem resposta mecânica.
4. Só depois, teste individual autorizado com pequeno deslocamento, observação
   física e parada. Se ângulo muda sem motor girar, investigar hardware e
   configuração; isso sozinho não valida movimento real.

## Entrega desta sessão

Diagnóstico de leitura acrescentado ao estado: tipo do erro, causa de
indisponibilidade do rotador e limites de meridiano quando publicados, em minutos
como na propriedade INDI. Interface explica o bloqueio compartilhado. Não permite
recuperação/movimento novo, não altera proteções, firmware, limites, Home ou
rastreio. Backend/UI testados com fixtures. Backup verificado no Pi antes das
edições: `backups/mount-diagnostics-20261217-093253`.

Fontes: driver INDI fixado em `drivers/onstep-priority/README.md`;
[configuração oficial OnStepX](https://github.com/hjd1964/OnStepX/blob/main/Config.h),
[limites OnStepX](https://github.com/hjd1964/OnStepX/blob/main/src/telescope/mount/limits/Limits.cpp).
