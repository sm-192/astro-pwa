# Estado salvo — 16/12/2026

O usuário autorizou implementar prioridade de movimento/parada e dividir o
polling do driver OnStep. A implementação fonte está em
[`drivers/onstep-priority/`](../drivers/onstep-priority/README.md).

**Ainda não foi compilada nem ativada. A latência da instalação não foi resolvida.**

Foi obtida a fonte oficial da versão INDI 2.2.1, commit
`1384307f841b2914183a958343271c912f75ab65`, correspondente ao driver 1.26
instalado. O gerador verifica o hash, mantém o original e cria polling
cooperativo C++20 em uma cópia isolada. O laço de eventos atende comandos entre
transações completas, sem thread serial adicional. Switches e números cancelam
o polling suspenso antes de executar; desconexão/destruição cancelam timers.
Consultas de foco, rotacionador e erro de alinhamento também são divididas.

Teste estrutural Python executado no Windows passou. O teste C++ da tarefa e
a receita de build estão preparados, mas não foram executados. O build é local,
não instala nem ativa executáveis e contém proteção de bateria própria.
O pacote `libindi-dev` 2.2.1 do repositório antigo retornou 404; a receita usa
os cabeçalhos da fonte oficial. O arquivo de desenvolvimento de libnova foi
apenas baixado/extraído no diretório de build, sem instalação de pacotes.

## Interrupção por bateria

- O trabalho no Pi foi pausado em 10,61 V. O usuário confirmou que permanecia
  com a mesma bateria. A preparação de código continuou apenas no Windows.
- Ao salvar, a leitura do daemon mostrou 8,906 V e depois 8,658 V.
- O serviço de energia estava em `failed`. O POST autorizado de shutdown
  retornou `accepted=true`, `simulated=false`, mas manteve `phase=failed`.
- Foi solicitado `sudo systemctl poweroff` como contingência de segurança.
  A sessão SSH encerrou em seguida.
- **O usuário confirmou que o relé cortou a alimentação.**
- Não foram iniciados movimentos físicos, capturas, rastreio ou Home nesta etapa.
  O driver original e as unidades de serviço não foram substituídos.

A causa do estado `failed` não foi capturada antes do desligamento emergencial.
Não assumir que o corte confirmou o fluxo automático da aplicação: ele confirmou
o desligamento Linux por contingência e o corte físico pelo hook/MCU.

## Próxima retomada

1. Usar fonte estável ou bateria suficiente; priorizar a falha do desligamento
   automático e seu tratamento de erro/repetição. Preservar os limites de 9,6 V.
2. Com alimentação adequada, compilar e validar a tarefa e o driver isolado
   em um controlador falso por PTY, sem acessar a porta física da OnStep.
3. Preparar/validar ativação reversível, preservando o driver original e os
   demais LX200. A ativação ainda não está implementada.
4. Pedir confirmação específica antes de cada movimento físico e medir a
   latência real na versão validada. Não reutilizar confirmações antigas.

O Pi desligou antes de receber esses novos fontes e este registro. Eles devem
ser sincronizados do GitHub quando voltar. `CONTEXTO.md` e `ESPECIFICACAO.md`
não foram atualizados nesta pausa: faltava criar seu backup atual no Pi,
que já estava desligado. Atualizá-los após backup na retomada.
