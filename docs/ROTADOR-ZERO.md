# Definir a referência zero do rotacionador

No painel Enquadramento, conectar a OnStep, confirmar que o rotacionador está
livre e habilitá-lo. O botão **Definir posição atual como 0°** abre uma janela
central com Cancelar e Definir zero. Cancelar não envia comando.

Confirmar registra a posição atual como zero, sem pedir giro. O comando OnStep
`rZ` também pode liberar seu estacionamento. Não é homing por sensores nem
detecção automática da orientação mecânica. Os limites passam a se referir
à nova origem; conferir cabos e referência física antes de continuar.

Para **mover até zero**, selecionar ângulo desejado 0° e usar **Confirmar rotação**.
São operações distintas. Após definir o zero, a PWA ajusta o planejamento para
0° somente após confirmação e exige nova habilitação para movimentar.

A rota isolada `POST /pwa/bridge/mount-link/rotator-zero` exige CSRF/origem,
requestId idempotente, epoch atual, habilitação e confirmação `DEFINIR ZERO`.
Verifica ociosidade, ausência de captura/Live View, rastreio e movimentos,
inibição de desligamento e capacidade do driver. Gestos/abrir painel/reconectar
não executam a zeragem. Não existe retentativa automática do comando.

O driver próprio oferece `SYNC_ROTATOR_ANGLE` restrito ao valor zero. Verifica
estado parado/sem derrotação, envia `rZ` e confere erro/posição/estado antes de
confirmar. Não usa `rC` (home com movimento), `hR` global ou alvo `rS`.

Testes: backend e API com equipamentos falsos, diálogo com DOM/HTTP simulados,
driver compilado como nobody em PTY fictícia. Confirmados zero explícito,
rejeição de sincronismo diferente de zero e ausência de zero automático na
inicialização/reconexão. A conexão real confirmou capacidade, hash e ociosidade;
nenhuma zeragem real foi executada nesta entrega. Validação física do botão
fica a cargo do usuário ou de uma etapa especificamente autorizada.

Backups verificados no Pi: `rotator-zero-20261220-060527` e
`rotator-zero-driver-20261220-060854`. Firmware, rede e serviços originais
permanecem sem mudanças. Atualizar a página para carregar o botão novo.
