# Manutenção pelo Tailscale

Objetivo: Pi fora de casa conectado ao hotspot do celular com dados móveis,
Windows ligado em casa com internet, mantendo SSH/PWA acessíveis entre os dois.

Instalar o cliente **no Pi e no Windows**, autorizar ambos na mesma tailnet e usar
o nome/IP Tailscale do Pi. O celular pode só fornecer internet: seu aplicativo
VPN não substitui o cliente do Pi para os dispositivos conectados ao hotspot.

Não é necessário encaminhar portas no roteador, anunciar sub-redes, usar exit
node ou tornar a PWA pública. Conexão direta é preferível; se bloqueada pelo NAT,
o Tailscale pode usar relay. O consumo/latência depende do enlace; para configurar
GPS, preferir SSH e telemetria a transmitir Live View continuamente.

- Acesso privado somente aos dispositivos autorizados, com revisão das permissões
  de SSH22/HTTP80/HTTPS443 conforme necessidade. Sem Funnel.
- Validar acesso Tailscale **antes** de tirar o Pi do Wi-Fi de casa. Depois testar
  hotspot, sem remover o acesso STA/AP existente.
- Não alterar o alias SSH atual antes de validar a rota alternativa. Na transição,
  configurar `Astroberry` para o nome/IP Tailscale somente com acesso confirmado.
- Chaves, login e identidade da tailnet são privados; não entram no repositório.
- Sem internet no campo, Tailscale não é a solução garantida: a PWA continua
  precisando funcionar diretamente no AP do Pi. GPS em si não depende de internet.

Em29/11/2026 o usuário autorizou instalar/preparar os dois computadores e confirmou
a autorização de ambos na mesma conta. Tailscale1.104.7 instalado no Pi ARM64 e
Windows AMD64; serviços ativos. A rede Wi-Fi do Pi não foi trocada nesta entrega.
O GPS físico continua aguardando confirmação específica antes de consultas/testes.

## Configuração aplicada

- Pi: `accept-dns=false`, `accept-routes=false`, Tailscale SSH desativado; usa
  OpenSSH já existente. Nenhum exit node/sub-rede anunciado ou usado.
- Windows: DNS/rotas do Tailscale desativados, `shields-up=true` (cliente de saída),
  `unattended=true`. Serviço continua após logout; suspensão ainda interrompe
  atividade. Usuário escolheu manter energia atual: suspensão após2h na tomada
  e15min na bateria. Não alteramos essas opções.
- Tailscale gerencia suas próprias regras normais de túnel. Não houve abertura
  manual de portas WAN, alteração de Caddy/rede STA/AP ou reinício do Astroberry.
- `Astroberry` nesta máquina usa o IPv4 Tailscale do Pi. O bloco antigo foi
  preservado como `Astroberry-LAN`/`astroberry.local`. HostKeyAlias conserva a
  identidade antiga já conhecida; validação StrictHostKeyChecking=yes passou.
  Endereços e configuração SSH pessoais ficam fora do repositório.

## Receita de instalação — não executada automaticamente ao clonar

No Debian13/trixie ARM64 atual, depois de backup/autorização:

```sh
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.noarmor.gpg -o /tmp/tailscale-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.tailscale-keyring.list -o /tmp/tailscale.list
sudo install -m 0644 /tmp/tailscale-keyring.gpg /usr/share/keyrings/tailscale-archive-keyring.gpg
sudo install -m 0644 /tmp/tailscale.list /etc/apt/sources.list.d/tailscale.list
sudo apt-get update -o Dir::Etc::sourcelist=/etc/apt/sources.list.d/tailscale.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0
sudo apt-get --simulate install --no-install-recommends tailscale
sudo apt-get install --no-install-recommends tailscale
sudo tailscale up --accept-dns=false --accept-routes=false --ssh=false --timeout=15s
```

Conferir distribuição/arquitetura antes de adaptar essa receita. Foi usado o
repositório oficial assinado, sem `curl | sh` e sem upgrades dos demais pacotes.
Entraram somente tailscale, iptables, libip4tc2 e libip6tc2; nenhum pacote removido.
Chave pública do repositório e lista APT são reobtidas das fontes oficiais; estado
privado em `/var/lib/tailscale/` nunca deve ser copiado para o Git.

No Windows, pacote oficial verificado pelo winget:

```powershell
winget install --id Tailscale.Tailscale --exact --source winget
& 'C:\Program Files\Tailscale\tailscale.exe' up --accept-dns=false --accept-routes=false --shields-up=true --unattended=true --timeout=15s
```

O usuário abre os links gerados e autoriza os dois dispositivos na MESMA conta.
Esses links são temporários/privados: não salvar em docs, Git, screenshots ou
logs públicos. O timeout do comando enquanto aguarda login não significa falha
de instalação; conferir `tailscale status` depois da autorização.

## Preparação do SSH desta janela

1. Conferir o IPv4 do Pi por `tailscale ip -4`, sem divulgar saída completa de
   status/debug, que pode conter dados da conta ou chaves.
2. Usar primeiro `ssh -o HostName=<IP_TAILSCALE> -o HostKeyAlias=<IDENTIDADE_ANTIGA> Astroberry`.
   Validar chave já conhecida e hostname/usuário; nunca desativar checagem de chave.
3. Só depois alterar HostName do alias principal e preservar o bloco LAN. A chave
   privada e configurações de outros hosts permanecem intactas.
4. Backup privado do config original em
   `backups/tailscale-20261129-032348/windows-ssh-config` no Pi. Restaurar somente
   após conferir mudanças posteriores; não sobrescrever cegamente outros hosts.

## Teste no hotspot — próximo passo presencial

Manter Windows ligado, esta janela aberta e internet ativa. Ativar dados móveis e
hotspot no Redmi. Conectar o Wi-Fi do Pi ao SSID do celular; não é preciso instalar
Tailscale no celular apenas para fornecer internet ao Pi.

Pode-se usar o terminal local, digitando a senha SOMENTE no prompt:

```powershell
ssh -t Astroberry "nmcli --ask device wifi connect 'NOME_DO_HOTSPOT'"
```

Trocar o nome pelo SSID real; não enviar senha pelo chat nem salvá-la no Git.
O comando cria/usa um perfil Wi-Fi no Pi e pode interromper momentaneamente SSH.
Não apagar os perfis Martins/Hotspot existentes. Após conectar, repetir
`ssh Astroberry` e abrir `http://<IP_TAILSCALE_DO_PI>/pwa/` no Windows. Não mudar a
rede automaticamente durante captura/stream ou sem o usuário pronto para o teste.

## Verificação feita

Mesma tailnet/usuário confirmados sem publicar dados de conta. Tailscale ping,
SSH com chave conhecida e HTTP200 da PWA/SVG passaram pelo IP virtual. A rota GPS
responde awaiting-authorization sem consultar o receptor. KStars, indiserver e
Caddy conservaram os PIDs originais. Esse teste ocorreu ainda na mesma LAN,
com transporte direto: não prova acesso de operadora/relay nem roaming no hotspot.

Fontes de instalação: [Debian oficial](https://pkgs.tailscale.com/stable/#debian-trixie),
[Windows](https://tailscale.com/docs/install/windows),
[unattended](https://tailscale.com/docs/how-to/run-unattended).

Fontes oficiais: [conectar dispositivos](https://tailscale.com/docs/how-to/connect-to-devices),
[tipos de conexão e relay](https://tailscale.com/docs/reference/connection-types).
