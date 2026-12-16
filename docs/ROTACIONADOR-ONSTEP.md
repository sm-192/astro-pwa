# Rotacionador OnStep pela PWA

Implementação de 16/12/2026. O driver real anunciou `ABS_ROTATOR_ANGLE`,
`ROTATOR_ABORT_MOTION` e intervalo de −90° a +90°. A leitura real e comandos
exclusivamente de parada foram verificados. **Nenhum movimento do rotacionador
foi executado pelo agente; a validação física continua pendente.**

No painel Enquadramento, os gestos e o campo numérico alteram apenas o ângulo
desejado. O ângulo informado aparece separado, com valor lido do INDI. Para mover,
conectar a OnStep, confirmar que o rotacionador está livre, habilitá-lo e tocar
em Confirmar rotação. Cancelar, Parar rotacionador ou fechar o painel solicita
parada e desabilita o controle. Nenhum Home ou ajuste de referência é enviado.

Os comandos usam exclusivamente `/pwa/bridge/mount-link/rotator-arm` e
`rotator-rotate`, com CSRF, origem, intenção atual e habilitação em memória.
O backend valida conexão, driver OnStep real, estado ocioso, ausência de captura,
limites numéricos finitos do driver e faixa máxima da interface de −90° a +90°.
Habilitar um modo desabilita o outro: teste de RA/DEC e rotacionador não se movem
em paralelo pela PWA.

O alvo é enviado uma única vez por `newNumberVector`, no mesmo canal INDI
persistente que recebe as atualizações. O processo acompanha conclusão/erro;
cancelamento ou falha também solicita e confere parada. Um temporizador no
broker independente impõe até 30 segundos, com reserva inicial de até 3 segundos
para confirmação do envio. Ao expirar, envia abort do rotacionador e paradas dos
eixos/rastreio, verifica respostas e tenta novamente se necessário. Não se deve
interpretar o tempo limite como prova de movimento concluído.

Não há confirmação mecânica por encoder implementada: o ângulo informado é o
do driver/controlador. Perda física do Bluetooth ou firmware travado pode impedir
a entrega da parada. A montagem continua exigindo testes presenciais.

`integration/indi_mount_channel.py` mantém a conexão e dados de estado em memória;
não inicia movimentos sozinho. Usa somente biblioteca padrão Python. A ponte
carrega o módulo diretamente da árvore do repositório. O instalador isolado
existente do broker instala sua fonte atualizada; nenhum pacote, firmware,
configuração de rede ou serviço original precisa ser alterado para esta entrega.

Testes: `verify-rotator-link.py`, `verify-mount-channel.py`,
`verify-mount-watchdog.py`, `verify-mount-link.py` e `verify-mount-link-api.py`
usam somente fixtures/servidores falsos. Teste de navegador bloqueou todos os
POSTs reais e confirmou planejamento sem comandos, habilitação, confirmação,
parada e separação dos ângulos.
