# Plate Solve e centralização — 25/11/2026 UTC

## Entrega atual

O botão **Plate Solve** do dock agora resolve um FITS salvo no Pi e compara
o centro real da imagem com o alvo selecionado. Funciona sobre o planetário;
não tenta resolver os pixels do canvas nem a fotografia demonstrativa.

Fluxo: selecione o alvo no planetário, abra Plate Solve e escolha o último
FITS da sessão ou um FITS em Arquivos. Confira o campo aproximado e a
tolerância, então toque **Resolver e comparar**. Sem alvo, apenas resolve.
Apagar o campo permite busca cega; um campo correto costuma acelerar a busca.
Resolução é explícita e não é repetida automaticamente quando falha.

Mostra centro ICRS, horário do meio da exposição, tamanho angular do campo,
escala horizontal/vertical local em segundos de arco por pixel e orientação
do eixo +Y do FITS a leste do norte. Essa orientação não representa
automaticamente o ângulo desejado ou informado do rotador.

Com alvo, mostra separação total, tolerância e vetor celeste leste/norte.
O diagrama indica centro da foto e direção/distância do alvo, não orientação
do sensor ou instruções de motor. A comparação fixa o alvo e a tolerância
no início da resolução; selecionar outro objeto não altera um resultado antigo.

**Dentro da tolerância** aplica-se somente ao arquivo analisado. Não significa
que a montagem continua naquela posição, que houve GoTo, ou que está alinhada
ao polo. **Centrar vista no resultado** move apenas o planetário virtual;
**Ver imagem resolvida** abre o preview já existente e preserva o original.

## Arquitetura e segurança

`integration/plate_alignment.py` coordena tarefas assíncronas e comparação
esférica. Alvos J2000 são tratados como FK5 J2000 e convertidos para ICRS
antes da comparação; coordenadas aparentes EOD são recusadas. AR usa graus
no contrato HTTP e horas somente na apresentação. Separação por grande círculo
funciona também na passagem de AR 0h e perto dos polos.

Reaproveita o solver local de `polar_alignment.py`, com uma trava comum:
somente uma execução entre alinhamento polar e Plate Solve por vez. Resultados
ficam separados; nenhum processo/painel apaga medidas do outro. Cancelamento
atinge apenas o processo de solver próprio. Arquivos originais, índices,
backups e outros processos são preservados.

GET `/pwa/bridge/alignment` informa estado/resultado. POST apenas `/solve` e
`/cancel`, com mesma origem, CSRF, idempotência e validação. `/goto` e `/sync`
são recusados; não há chamadas a INDI, D-Bus de movimento ou captura nesta
ferramenta. Serviço próprio e Caddy existentes, sem novas portas/configurações.

Limites iguais aos do assistente polar: FITS 2D com DATE-OBS UTC, arquivo até
512 MiB/64 milhões de pixels, CPU60 s/parede90 s. Imagens de sessões ativas
precisam estar confirmadas pelo contador da própria captura. Índices atuais
priorizam campos amplos, aproximadamente a partir de um grau; cobertura estreita
continua pendente. Não baixa dados durante a operação normal.

## Próximas etapas aprovadas

1. Validar captura e resolução com a câmera real, conferindo foco, relógio,
   propriedades e índices adequados à óptica.
2. Integrar a montagem OnStepX pelo Ekos/INDI, confirmando transporte Bluetooth,
   capacidades, estado, limites e parada. Nada de pareamento ou movimento
   automático durante desenvolvimento sem equipamento presente.
3. Fluxo de GoTo com captura/resolução/correção, tolerância e limite de tentativas,
   cancelamento e propriedade da operação. Integrar ações nativas do Ekos
   conforme contrato instalado, sem controladores concorrentes.
4. Depois, modelo de apontamento multiponto opcional. Não confundir esse modelo
   com o alinhamento polar de três imagens.

Esta entrega implementa a resolução e a medição do erro, **não** o movimento
ou o ciclo automático acima. Os botões GoTo existentes continuam simulados.

## Verificações

- Fixtures: passagem de AR0, polos, J2000/ICRS, entradas inválidas, comparação,
  cancelamento/idempotência, trava compartilhada e HTTP/CSRF sem hardware.
- Navegador mobile 900×410/DPR2,75 com comandos interceptados: botão no céu,
  escolha do FITS, alvo fixo, tolerância/diagrama, centralização virtual e
  cancelamento. Regressão de preview/polar preservada.
- Solver real sobre APOD4 oficial privado de QA, UTC sintético: 4,2 s com dica
  de campo de 34°. Centro AR187,197103°/DEC+56,695527°, campo33,1364°×23,7298°,
  escala local170,816/170,949″/px. Comparação com referência187,2°/+56,7°:
  17,09″. Isso valida software, não precisão da montagem ou câmera.

Backup verificado no Pi: `backups/plate-solve-20261125-023943`.
Nenhuma exposição física, streaming, conexão de driver ou movimento executado.

Referências: [fluxo Capture & Solve do Ekos](https://kstars-docs.kde.org/en/user_manual/ekos-align.html),
[SkyCoord e referenciais](https://docs.astropy.org/en/stable/coordinates/skycoord.html),
[Astrometry.net](https://astrometry.net/doc/readme.html).
