# OnStep: consultas cooperativas e prioridade de comandos

Estado em 16/12/2026: driver compilado, validado com controlador falso e
implantado no Pi. O usuario pediu concluir sem movimentar motores; a latencia
fisica e o rotacionador ainda exigem validacao presencial autorizada.

Atualizacao 17/12: usuario confirmou RA/DEC e resposta fisica satisfatorios.
Corrigido MoveRotator: setStandardProcedure retorna 0 em sucesso; o upstream
tratava esse retorno ao contrario. Corrigido tambem o sinal de -0,5 grau, que
perdia o negativo quando a parte inteira era zero. Teste completo em PTY cobre
ACK positivo/negativo, conclusao e angulo negativo; instalador exige esse teste.
Nenhuma rotacao fisica foi executada nesta validacao. Ver
`docs/CORRECOES-MERIDIANO-ROTADOR-20261217.md` para recuperacao manual limitada.

## Funcionamento e limites

Fonte INDI 2.2.1 fixada no commit
`1384307f841b2914183a958343271c912f75ab65`, driver OnStep 1.26.
`prepare_source.py` verifica o hash e gera uma copia, mantendo os avisos LGPL.
As consultas de estado, RA/DEC, foco e rotacionador cedem o laco de eventos
entre transacoes seriais completas. Comandos cancelam consultas suspensas,
incluindo subtarefas; nao existe segunda conexao serial nem thread de I/O.
`ASTROBERRY_POLLING.MODE=cooperative-v1` identifica o driver;
`STATE=ready` libera comandos apenas apos inicializacao. STOP continua permitido.
Uma transacao ja iniciada ainda pode aguardar o timeout: nao ha garantia de
latencia zero ou parada mecanica com falha de radio.

## Build reproduzivel no ambiente atual

E necessario Linux, runtime INDI exatamente 2.2.1, libnova e compilador C++20.
O GCC 14 instalado apresentou erro interno de compilacao nas corrotinas.
A compilacao validada usa Clang 19, extraido localmente, sem instalar pacotes:

```sh
mkdir -p run/onstep-priority-build/deps
cd run/onstep-priority-build/deps
apt-get download clang-19 libclang-common-19-dev
for package in clang-19_*.deb libclang-common-19-dev_*.deb; do
  dpkg-deb -x "$package" compiler
done
cd ../../..
python3 drivers/onstep-priority/build.py --mains --cxx "$PWD/run/onstep-priority-build/deps/compiler/usr/bin/clang++-19"
```

Esse compilador usa libclang-cpp19/libLLVM19 ja presentes neste Pi; em outro
sistema e preciso provisionar dependencias compativeis antes. Fonte e headers
libnova sao baixados/extratos em `run/`; `--offline` exige esses dados locais.
`--mains` requer fonte estavel confirmada. Sem ele, o build monitora tensao e
para abaixo de 11 V, sem modificar a protecao real de desligamento de 9,6 V.
O build gera binario e manifesto, mas nao instala nem ativa o resultado.

## Validacao e instalacao isoladas

```sh
g++ -std=c++20 -Wall -Wextra -pedantic tests/verify-onstep-priority-task.cpp -o /tmp/astro-onstep-task
/tmp/astro-onstep-task
sudo python3 tests/verify-onstep-driver-pty.py --binary run/onstep-priority-build/bin/indi_lx200_OnStep --validation-report run/onstep-priority-build/validated.json
python3 tests/verify-onstep-priority-selector.py
bash deploy/install-onstep-priority.sh
```

O teste PTY executa o driver como nobody, sem acesso a serial fisica, com HOME
isolado e controlador falso. Verifica direcao/inversao/parada/desconexao e
resposta durante consultas. No mesmo cenario, ACK de velocidade: original
568,69 ms; cooperativo 18,2 ms. Isso nao mede movimento fisico nem toda a rede.
O instalador exige manifesto e relatorio validados do mesmo hash de binario.

O servico proprio `astro-onstep-priority` seleciona a copia em
`/usr/local/libexec/astroberry/indi_lx200_OnStep` via FIFO do INDI existente,
somente com OnStep desconectada e equipamentos ociosos. Nao conecta hardware,
nao reinicia o servidor original e preserva `/usr/bin/indi_lx200generic`.
Lock entre seletores evita drivers duplicados. Shutdown inibe ativacao.
A selecao espera desconexao se o driver legado ja estiver conectado.

Rollback, apenas com equipamento desconectado e ocioso:

```sh
sudo systemctl disable --now astro-onstep-priority.service
python3 integration/onstep_priority.py rollback
```

Backups, builds, perfis pessoais e relatorios locais nao vao ao Git.
Cada movimento real exige confirmacao especifica do usuario antes de executar.

## Foco em micropassos · 25/12/2026

A geração também usa `focus_steps.inc` e `focus_poll.inc`. O teste PTY
usa uma OnStepX virtual com a identificação `10.30h` por padrão. Use
`--firmware` para variar essa identificação. O teste cobre rejeição,
limites, ACK, posição em micropassos, leitura convencional em µm e parada.
Também simula uma resposta com unidades inconsistentes na mesma versão
e verifica que o driver bloqueia o movimento até recuperar uma leitura válida.
Confira `focusSteps` e `focusCapabilityCheck` no relatório do binário que
será instalado. Consulte [o protocolo de foco](../../docs/FOCO.md).
