# Correções de meridiano e rotacionador — 17/12/2026

Substitui o bloqueio global descrito na investigação anterior. Backups verificados
no Pi em `backups/meridian-rotator-fix-20261217-100525`, incluindo o binário
prioritário anterior. Firmware, limites da OnStep e Home não foram alterados.

## Recuperação de meridiano

No painel Montagem → Testar motores, habilitar os testes e marcar a confirmação
de recuperação de meridiano. A opção fica disponível somente com o erro exato
`Meridian Limit (W) Exceeded`. Permite apenas RA, pulsos de 0,4/1/2 s e índices
3 a 7 do driver fixado (2× a 48×). A interface ajusta e mostra duração/velocidade
permitidas. Cada toque inicia um único pulso, sem repetição automática.

O backend exige confirmação por requisição, época atual, parada, rastreio
desligado e mesmas guardas de captura/energia/exclusão e watchdog. Aceita estado
de coordenadas Alert apenas neste fluxo com erro exato. Rastreio/GoTo não são
liberados por esta recuperação. Outros erros continuam bloqueando.

É enviado o comando manual normal, nunca desativação de limites ou ajuste da
posição. A OnStep decide qual sentido aceita; a PWA não deduz o sentido físico
nem garante que uma versão de firmware aceite a recuperação. Firmware oficial
atual tem validação direcional para movimentos manuais; isso não identifica a
versão gravada na controladora. Se ambos forem recusados, conferir referência,
pier e configuração real; não ampliar limites nem enviar Home automaticamente.

## Rotacionador independente

Erro de meridiano RA/DEC deixou de bloquear AXIS3. Outros erros globais, motor
ocupado, rastreio, captura e shutdown continuam bloqueando. Um Alert anterior do
rotador permite nova tentativa explícita, mantendo limites e confirmação. Não
há reenvio automático. Capacidade, posição e limites precisam ser anunciados pelo
driver. Gesto continua alterando somente o ângulo desejado.

No driver INDI fixado, `setStandardProcedure` retorna zero quando recebe ACK
de sucesso, mas `MoveRotator` tratava valor não zero como sucesso. Corrigido na
cópia gerada, mantendo binários originais. Formatação negativa fracionária
corrigida para enviar `:rS-000:30:00#` ao solicitar −0,5°.

## Validação

Driver compilado com Clang19 local e runtime INDI 2.2.1. PTY falsa em processo
nobody sem grupos de serial confirma rejeição, aceite, conclusão e sinal de
ângulo; prioridade medida em 18,84 ms no cenário sintético. Fixtures Python
cobrem recuperação limitada, rejeição de outros erros, rotador com erro de
meridiano, API/CSRF e watchdog. Nenhum motor físico acionado pelo agente.

Permanece pendente verificar AXIS3/porta/corrente/passos e resposta mecânica do
rotador, assim como a recuperação na versão real de firmware. Não instalar outro
firmware nem afirmar funcionamento mecânico com base nesses testes.

Referência externa: [validação manual OnStepX](https://github.com/hjd1964/OnStepX/blob/main/src/telescope/mount/guide/Guide.cpp).
