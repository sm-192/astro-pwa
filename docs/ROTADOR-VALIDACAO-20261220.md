# Rotacionador: teste direto e caminho PWA/INDI — 20/12/2026

## Resultado físico confirmado

OnStepX 10.30e, FYSETC E4, motor na saída Z, 200 passos/revolução,
16 microsteps e transmissão 16/121. Cada movimento teve autorização individual,
aviso antes do acionamento e parada automática. RA/DEC permaneceram parados,
com rastreio desligado. A posição informada pela OnStep é calculada, não encoder.

1. Com INDI desconectado e `/dev/rfcomm0` exclusivo, alvo
   `:rS020:01:00#`, partindo de +10°01′: ACK `1`, leituras progressivas,
   final `+020*01`/`S3`. Usuário não tinha certeza do movimento físico.
2. Mesmo caminho direto, `:rS035:01:00#`, mais 15°, velocidade configurada
   10°/s, prazo 10 s, `:rQ#` em `finally`: final `+035*01`/`S3`.
   Usuário confirmou funcionamento físico perfeito.
3. Caminho HTTP da PWA → NativeMount → INDI isolado → Bluetooth,
   +35°01′ para +50°01′, watchdog independente 30 s e STOP final.
   Alvo atingido/estado ocioso, mas o usuário não acompanhou fisicamente.
4. Repetição inversa especificamente autorizada, +50°01′ para +35°01′:
   trace passivo confirmou `:rS035:01:00#`; posições 50,0167 → 42,2 →
   35,4333 → 35,0167. As paradas começaram após a chegada ao alvo.
   Usuário confirmou giro no sentido contrário e parada automática normal.

O perfil selecionado em `[Ekos] profile` é `PWA OnStep GPS`. Seu trem óptico
Primary associa montagem e rotacionador a `LX200 OnStep`; a interface INDI
anuncia capacidade de rotacionador. Não foi preciso criar driver separado,
trocar perfil, alterar firmware, zerar o eixo ou desabilitar limites.

O teste pelo HTTP exercitou o backend usado pela interface; o clique e o gesto
no navegador ainda devem ser conferidos pelo usuário. Os testes não validam
precisão mecânica, número real de dentes ou operação instalada no telescópio.
Não há evidência suficiente para atribuir todas as falhas físicas anteriores a
uma única causa: houve antes firmware/calibração diferentes e rejeição por park.

## Defeito adicional observado e correção

Na reconexão após o teste direto, INDI anunciou `STATE=ready` com a posição
antiga de +10°01′. O primeiro polling posterior corrigiu para +35°01′.
`updateProperties()` publicava prontidão antes de obter telemetria atual.

O gerador agora mantém `initializing` até completar com sucesso um ciclo de
leitura da controladora. Só então `AstroAdvancePoll()` publica `ready`.
Uma leitura incompleta não libera comandos. A conexão da ponte envia STOP
uma vez e aguarda prontidão; não repete STOP a cada tentativa de leitura,
pois isso cancelaria o polling cooperativo antes de concluir.

Testes de regressão usam o driver compilado como `nobody`, HOME isolado e PTY
fictícia, sem acesso à serial real. O controlador falso movimenta a posição
progressivamente, permite conferir Busy/posição/alvo, e muda a posição enquanto
desconectado para verificar que `ready` só chega com a leitura nova. O teste de
NativeMount verifica que a espera pela prontidão não repete STOP.

## Reproduzir somente as verificações sem hardware

Consultar `drivers/onstep-priority/README.md` para o build offline e a validação
PTY; ela nunca deve ser substituída por teste automático em `/dev/rfcomm0`.
Após aprovação do hash pelo teste PTY, o instalador próprio pode atualizar o
driver com equipamentos ociosos e OnStep desconectada, preservando o INDI
original. Caddy, rede, firmware e configuração dos serviços originais são
preservados. O incidente de restauração desta sessão está descrito abaixo.

Scripts de testes físicos desta sessão ficaram privados em `run/hardware-tests/`.
Eles não são inicializados por serviços permanentes. Não executar novamente:
os alvos e autorizações pertencem aos testes específicos acima. Para novo teste,
obter autorização de eixo/sentido/velocidade/duração e conferir posição/estado
antes de enviar um único alvo. Parada continua disponível independentemente.

Backup de fontes e registros: `backups/rotator-ready-20261220-054633`, no Pi.

## Implantação e verificações concluídas

Build offline e regressões de geração, NativeMount, API/CSRF, canal ordenado e
driver compilado passaram. No PTY fictício, ACK de velocidade 20,55 ms;
movimento progressivo positivo/negativo e nova posição antes de `ready`
verificados. A PTY mantida aberta pelo próprio teste exigiu liberar TIOCEXCL
após a desconexão fictícia; nenhuma porta real é usada nessa operação.

Também foi observada uma falsa falha de desconexão: o cache ainda dizia On
imediatamente após o pedido. `NativeMount.disconnect()` agora aguarda até 6 s
por confirmação atualizada Off. Fixture reproduz On transitório seguido de Off.

Binário instalado igual ao hash validado e ao processo executado. Ponte própria
recarregada ociosa. Ciclo real de desconexão/reconexão passou sem erro, com
leitura +35°01′, driver pronto, montagem parada e rastreio Off. Nenhum alvo novo
foi enviado após a observação física confirmada pelo usuário. Energia real
11,811 V, fase idle, sem erro; proteção autônoma 9,6 V preservada.

Backup adicional do binário e unidade próprios:
`backups/rotator-ready-installed-20261220-054952`.

## Incidente no FIFO temporário e restauração

Antes da ativação, `/tmp/indiFIFO` estava ausente; o indiserver mantinha aberto
um descritor para o FIFO removido. O seletor próprio recusou a ativação. A
tentativa manual de escrever stop/start pelo descritor antigo foi inadequada:
o servidor processou os comandos e encerrou ao tentar reabrir o caminho ausente.
Isso já tinha precedente em `docs/CAMERA-VALIDACAO-REAL.md` e não deve ser repetido.

O endpoint do Web Manager respondeu sucesso para OnstepX, mas seu cadastro
estava sem labels de drivers, portanto não iniciou processo. Não foram inseridos
drivers no banco nem alterados perfis. O servidor foi restaurado como processo
do mesmo usuário, sem nova unidade ou reinício de serviço original: FIFO novo
validado, mesmos parâmetros de execução anteriores e os quatro drivers reais.
Todos foram iniciados desconectados. A conexão OnStep posterior passou pela
ponte e confirmou leitura atual/prontidão/parada, sem alvo de movimento.

Receita de restauração, somente se o servidor estiver realmente encerrado:
verificar ausência de listener 7624 e de indiserver, criar `/tmp/indiFIFO` apenas
se ausente com `mkfifo`/modo 0600, e conferir tipo FIFO e dono astroberry. Executar
como astroberry o mesmo comando abaixo, com stdin fechado e log privado local
em `run/indi-recovery/`, preservando logs antigos. Não executar automaticamente:

```text
/usr/bin/indiserver -p 7624 -m 1000 -v -f /tmp/indiFIFO -u /tmp/indiFIFO_sock indi_gpsd indi_skysafari indi_canon_ccd /usr/local/libexec/astroberry/indi_lx200_OnStep
```

Conferir um único servidor, driver próprio/hash correto e CONNECTION Off antes
de qualquer conexão explícita. Se um servidor ainda estiver vivo com FIFO
removido, interromper a administração pelo FIFO e coordenar a recuperação;
nunca contornar a guarda usando `/proc/.../fd`. Essa recuperação não é uma
instalação permanente nem substitui a futura receita completa de bootstrap.
