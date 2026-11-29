# Telegram para manutenção do Astroberry

Ponte opcional de desenvolvimento no Windows: Telegram privado → Codex CLI →
SSH no Pi → resposta no Telegram. Não é recurso obrigatório da PWA nem conversa
espelhada desta janela. Usa uma sessão Codex dedicada, com histórico próprio e
as instruções/progresso do repositório. Não operar o projeto ao mesmo tempo nas
duas janelas/sessões.

## Preparação local

O usuário cria seu bot no BotFather. Nesta configuração, o usuário informado é
`@Codex_VS_Code_bot`; setup verifica esse nome em getMe antes de salvar.
Não mandar token no chat, no Telegram do próprio bot ou para o modelo.

```powershell
pythonw tools/telegram_codex.py --setup-gui
```

Essa janela tem campo oculto para colar o token e botão para copiar o comando de
vínculo. Alternativa em console interativo: `python tools/telegram_codex.py --setup`.
Nunca embutir o token em comandos/argumentos/scripts. O arquivo
`run/telegram-windows/config.dpapi` é criptografado com DPAPI do usuário Windows;
a pasta tem ACL restrita ao usuário/SYSTEM e é ignorada pelo Git. Não copiar esse
arquivo para outro usuário/PC, Pi, frontend ou backup público. Configuração
existente não é sobrescrita automaticamente. O bot dedicado não pode ter webhook
ativo; a ponte não remove integrações de outros bots.

O console exibe `/vincular <codigo-temporario>`. Enviar esse comando na conversa
PRIVADA com o bot. Código aleatório vale15min, só é aceito uma vez, e não é o
token. Vinculação fixa ID de usuário e chat; username Telegram não é identidade
de autorização. Não recebe comandos de grupos, bots, encaminhamentos ou terceiros.
A vinculação habilita as mensagens para a sessão Codex, sem iniciar tarefa sozinha.

## Listener

Com Windows acordado e conectado à internet, iniciar uma instância:

```powershell
pythonw tools/telegram_codex.py --run
python tools/telegram_codex.py --status
```

O operador pode iniciar pythonw em segundo plano pelo caminho absoluto do Python
instalado. Lock Windows impede dois listeners. Não instalamos tarefa agendada nem
mudamos suspensão/energia; após reiniciar/logar novamente é preciso iniciar o
listener. `--status` mostra apenas estado sanitizado e idade do heartbeat, sem
token, conta, IDs ou conteúdo das mensagens. O processo deve ser acompanhado pelo
operador; não afirmar disponibilidade por ter somente o arquivo de configuração.

Usa long polling HTTPS ao Telegram, sem servidor/porta pública ou webhook. APIs
permitidas: getMe/getWebhookInfo/getUpdates/sendMessage/setMyCommands. Erros HTTP
são sanitizados para não registrar o token que faz parte da URL. Respostas são
texto simples com conteúdo protegido e limite de tamanho, sem anexos ou logs
brutos. A ponte não lê esta conversa da janela principal.

## Comandos do usuário vinculado

- `/ajuda`: instruções.
- `/status`: estado do bot e tarefa, sem consultar equipamentos.
- `/rede local`: contexto de mesma LAN; Codex deve usar SSH direto `Astroberry`.
- `/rede remota`: usuário declara Pi fora da LAN; autoriza usar HostName Tailscale
  explícito em futuras tarefas solicitadas. Não altera Wi-Fi nem inicia conexão.
- Mensagem normal: tarefa/conversa com o Codex dedicado. Exemplo: “O GPS está
  conectado e estou na área externa. Autorizo diagnóstico somente leitura.”
- `/parar`: encerra a execução/processos LOCAIS do Codex; **não envia abort para
  equipamentos nem garante parada de comando já enviado ao Pi**.

Rede inicia como `local`, preservando preferência do usuário. Campo privado do
Tailscale é obtido da configuração SSH local e nunca entra no Git. Não fazer
failover automático por timeout do SSH local. Para testar fora de casa, enviar
primeiro `/rede remota` e depois a tarefa.

## Execução e limites

Codex CLI autenticado no Windows, sem nova chave OpenAI na ponte. Execução usa
`codex exec --approve-for-me --json`, sem bypass de sandbox, regras ou hooks.
Sessão específica é retomada por ID retornado pelo CLI, nunca `--last` (que poderia
pegar uma conversa diferente). Mensagens do Telegram não são interpoladas em
shell: o prompt segue por stdin. Token do bot fica no listener, não no prompt.

Uma tarefa por vez. Mensagens recebidas durante trabalho não são enfileiradas.
Cursor é salvo antes de despachar; reinício/falha pode perder a entrega, mas não
deve repetir uma operação. Mensagens antigas (>3min), anteriores ao início do
listener ou já reconhecidas são ignoradas. Reinício não retoma trabalho sozinho.
Se havia trabalho em andamento quando o listener caiu, o Codex fica desabilitado
até revisão local: um processo/comando remoto pode ainda estar ativo. Não
reabilitar cegamente nem repetir a operação para descobrir se funcionou.
Limite de20min por execução; em falha informar estado sem repetir comandos.

Escopo inicial: manutenção/diagnóstico do GPS/projeto, sem câmera, captura,
montagem, tracking, foco ou rotador. Ler GPS só após confirmação do usuário de
que está conectado e autorização expressa; setup e testes da ponte não autorizam
GPS. Configurações/serviços continuam exigindo autorização específica no diálogo.
Confirmações são mensagens seguintes do mesmo usuário vinculado, não comandos
gerados pelo bot. As permissões reais da execução ainda dependem do sandbox e
da revisão automática; a ponte não promete que toda ação poderá ser aprovada.

## Verificação

`tests/verify-telegram-bridge.py` usa API/store/runner fictícios: vínculo, identidade,
grupos/encaminhamentos, expiração/replay, serialização/cancelamento, rede explícita,
reinício e remoção de tokens/links privados. Não acessa Telegram, Codex ou hardware.
DPAPI foi verificado com bytes fictícios no Windows. Codex CLI real respondeu a
um pedido mínimo em sandbox somente leitura, sem comandos/Pi/GPS. Teste real do
bot requer token local e vínculo pelo usuário; registrar o resultado em CONTEXTO.

Fontes: [Telegram Bot API](https://core.telegram.org/bots/api),
[Codex não interativo](https://learn.chatgpt.com/docs/non-interactive-mode).
