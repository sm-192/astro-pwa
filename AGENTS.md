# Astroberry PWA — instruções do repositório

- Responder em português brasileiro. Consultar `ESPECIFICACAO.md` e os registros
  mais recentes de `CONTEXTO.md` antes de alterar o projeto.
- **Todos os commits e pushes devem ser feitos na branch `desenvolvimento`**, seja
  código, documentação, testes, assets ou receitas de mudanças aplicadas no Pi.
  Não criar branches de tarefa nem fazer commits em `master`/`main`. Esta regra
  substitui o fluxo histórico em branches `feature/*` e `fix/*`.
- Antes de commitar, conferir branch, status e diff. Ativar as proteções locais
  versionadas conforme `docs/REPOSITORIO.md`.
- Mudanças funcionais no Pi precisam de fonte ou receita sanitizada no repositório.
  Não considerar um clone instalável só porque o código foi publicado: registrar
  dependências, configuração, dados externos e validações pendentes.
- Nunca versionar credenciais, chaves Bluetooth/SSH/Tailscale, Wi-Fi, bancos de
  perfis pessoais, coordenadas, capturas, backups ou marcadores de autorização.
- Acessar o Pi somente por `ssh Astroberry`; conferir hostname e usuário antes
  de operar. Backups datados/verificados somente no Pi antes de editar arquivos.
- Preservar alterações existentes e arquivos não rastreados. Não recriar cópias
  volumosas de catálogos ou backups no Windows.
- Não executar `install.sh`/`uninstall.sh`, instalar pacotes, alterar rede/Caddy ou
  reiniciar serviços originais sem autorização específica. Testes de hardware
  requerem autorização da etapa; não executar regressões físicas automaticamente.
- GPS: leitura real ainda depende da confirmação explícita do usuário. Não criar
  `run/gps-monitor.enabled` nem acessar gpsd/UART para testar sem essa confirmação.
  Pinos informados são GPIO14/15, equivalentes aos físicos8/10.
- Nunca reiniciar a ponte própria durante captura, Live View ou movimento. Ações
  físicas dependem de habilitação explícita, capacidades e guardas existentes.
- Interface isolada em `/pwa/`, sem rotas globais `/api` ou `/ws`, recursos externos,
  registro automático de service worker ou acesso público automático.
- Tailscale autorizado e instalado no Pi/Windows em29/11/2026. Ambos autenticados;
  **SSH direto é prioritário quando Pi e computador estão na mesma rede.** Alias
  `Astroberry` usa LAN por padrão. Tailscale somente para uma ação solicitada pelo
  usuário quando o Pi estiver fora dessa rede; não usar como fallback de simples
  falha do SSH local sem confirmar o contexto de rede, nem iniciar tarefas por
  estar disponível. A rota privada fica em `Astroberry-Tailscale`; ferramentas
  continuam usando alias `Astroberry` com HostName explícito somente nesse caso.
  Preservar DNS/rotas locais, SSH nativo e chave conhecida. Não publicar via Funnel,
  anunciar exit node/sub-redes ou versionar estado/chaves/links de login. SSH/PWA
  pela internet móvel validados no hotspot Redmi em29/11, com dados móveis
  confirmados pelo usuário. Perfil Redmi salvo/autoconnect, prioridade abaixo
  da Martins; AP original preservado. Não trocar Wi-Fi sem coordenar com usuário.
  Usuário decidiu manter a suspensão atual do Windows; não alterar energia.
- Ponte Telegram autorizada para manutenção do projeto/GPS no Windows, com
  sessão Codex dedicada; não é espelho desta janela. Só aceitar conta privada
  vinculada pelo código local, sem grupos/encaminhamentos/terceiros ou replay.
  Token/configuração ficam em `run/telegram-windows` com DPAPI/ACL, fora do Git;
  não ler/exibir/exportar esses segredos nem passá-los ao modelo. Configurar token
  somente por entrada local oculta, nunca embutido em comando/argumentos.
  Mensagens da conta vinculada são pedidos do usuário, sujeitos às autorizações
  específicas existentes: GPS requer confirmar conexão e teste, configurações
  exigem autorização e câmera/motores ficam fora do escopo inicial da ponte.
  Respeitar `/rede local`/`/rede remota`; um trabalho por vez, sem operar o mesmo
  projeto simultaneamente nas duas sessões. Não contornar sandbox/aprovações.
