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
- Tailscale foi sugerido para manutenção remota; instalar/configurar somente após
  autorização. Não publicar a PWA via Funnel nem anunciar exit node/sub-redes
  para este uso de acesso ao próprio Pi.
