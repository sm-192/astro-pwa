# OnStep: polling cooperativo, implementação em preparação

**Estado em 16/12/2026: código preparado e geração verificada. Ainda não foi
compilado contra INDI, testado em um driver completo nem ativado no Pi.**
O trabalho no Pi foi interrompido quando a bateria chegou a 10,61 V. O usuário
confirmou que continua usando essa bateria. O driver original permanece ativo.

Durante o salvamento, a leitura caiu a 8,91 V e depois 8,66 V. O serviço de
energia estava em `failed`; a solicitação pela PWA retornou aceita, mas continuou
nessa fase. Foi solicitado `systemctl poweroff` como contingência. A conexão
SSH encerrou e **o usuário confirmou o corte físico pelo relé**. O Pi está
desligado. Investigar essa falha de energia antes de novos testes de motores.
As causas do estado `failed` ainda não foram obtidas.

## Alteração proposta

A fonte é a mesma versão instalada: INDI 2.2.1, commit
`1384307f841b2914183a958343271c912f75ab65`, driver OnStep 1.26.
`prepare_source.py` verifica o hash do arquivo original e gera uma cópia separada.
Os arquivos originais não são modificados. O arquivo de origem e seus avisos de
licença LGPL permanecem na cópia gerada; ela deriva do projeto INDI.

O polling de RA/DEC, estado, foco, rotacionador e erro de alinhamento passa a
usar tarefas C++20 suspensas entre transações seriais completas. Os temporizadores
de 1 ms devolvem o controle ao laço de eventos INDI entre as consultas.
Não há threads adicionais de acesso serial nem segunda conexão à OnStep.

Antes de executar comandos por `ISNewSwitch` ou `ISNewNumber`, o driver cancela
o polling suspenso, incluindo sub-rotinas pendentes. Isso atende movimento/parada
antes das consultas restantes e impede que uma leitura antiga sobrescreva o
estado atualizado pelo comando. O próximo ciclo inicia pelo timer normal.
Desconexão e destruição cancelam a tarefa e o timer. Uma propriedade somente de
leitura, `ASTROBERRY_POLLING.MODE=cooperative-v1`, identificará a versão alterada.

Os comandos de movimento continuam usando a implementação original. A mudança
divide o trabalho de fundo e mantém o acesso serial em sequência; não desativa
consultas de segurança nem aumenta permanentemente o intervalo de polling.
Uma transação serial individual ainda pode aguardar o timeout do protocolo:
isso não constitui garantia de latência zero ou STOP mecânico com rádio perdido.

## Verificações feitas

O teste de geração foi executado no Windows com a fonte oficial copiada:

```sh
python tests/verify-onstep-priority-source.py --source-dir CAMINHO_DA_FONTE_OFICIAL
```

Foram verificados: fonte exata/hash, saída isolada, original intacto, 21 pontos
de suspensão inseridos automaticamente no polling principal e 18 nos auxiliares,
além das suspensões explícitas de RA/DEC e delegação de subtarefas,
cancelamento antes de comandos e ao desconectar/destruir. Isso é uma verificação
estrutural; **não substitui compilação nem teste funcional**.

O teste C++ da tarefa está preparado, mas ainda não foi executado:

```sh
g++ -std=c++20 -Wall -Wextra -pedantic tests/verify-onstep-priority-task.cpp -o /tmp/astro-onstep-task
/tmp/astro-onstep-task
```

## Build isolado — executar somente com alimentação suficiente

```sh
python3 drivers/onstep-priority/build.py
```

O script baixa a fonte oficial com hash fixado e usa seus cabeçalhos, compilador
e bibliotecas de execução já existentes. Se necessário, baixa e extrai somente
os arquivos de `libnova-dev` em `run/`; não instala pacotes. O repositório antigo
retornou 404 para `libindi-dev` 2.2.1, portanto a receita usa os cabeçalhos da
fonte exata, sem atualizar as bibliotecas do sistema. Não exige CMake.

O build monitora a tensão e interrompe os próprios processos de compilação se
ela ficar abaixo de 11,0 V. Esse é um limite operacional para o build, não uma
mudança no desligamento real de 9,6 V. `--mains` é reservado à confirmação
explícita de alimentação estável; não usar para contornar bateria baixa.
`--offline` recusa downloads e exige os arquivos já disponíveis.

O resultado previsto fica em
`run/onstep-priority-build/bin/indi_lx200_OnStep`, com manifesto de hash.
**O script não instala nem ativa o resultado.**

## Pendências obrigatórias antes de ativar

1. Disponibilizar fonte estável ou bateria suficiente.
2. Executar o teste C++ e compilar o driver; corrigir qualquer erro de API/ABI.
3. Exercitar o driver completo com um controlador falso em PTY, perfil/HOME
   temporários e sem abrir `/dev/rfcomm0`, verificando prioridade e cancelamento.
4. Preparar uma seleção reversível do executável isolado, preservando o original
   `/usr/bin/indi_lx200generic` e os outros drivers LX200. A ativação ainda não
   está implementada nesta entrega.
5. Com equipamentos ociosos, ativar somente a cópia validada e confirmar STOP.
6. Pedir e aguardar confirmação específica do usuário antes de cada movimento
   físico, e comparar os tempos com o diagnóstico anterior.

Não considerar a latência corrigida na instalação atual enquanto essas etapas
estiverem pendentes. Backups, perfis pessoais e artefatos de build não vão ao Git.
