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
- Por preferência explícita do usuário, `Astroberry` nesta máquina usa SSH LAN
  como padrão. **Na mesma rede, priorizar sempre o SSH direto.** Usar Tailscale
  somente para executar uma ação solicitada quando o Pi estiver fora dessa rede,
  sem failover automático por mera falha local e sem tarefas espontâneas.
  Rota Tailscale preservada como `Astroberry-Tailscale`; ferramentas usam
  `ssh -o HostName=<IP_TAILSCALE> Astroberry` somente nesse contexto. Também foram
  preservados `Astroberry-LAN`/`astroberry.local`. HostKeyAlias conserva a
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
3. Preservar LAN como HostName padrão do alias principal. Após validar o túnel,
   guardar o endereço Tailscale no alias separado; para ações solicitadas com Pi
   fora da LAN, usar HostName explícito. A chave privada e outros hosts ficam intactos.
4. Backup privado do config original em
   `backups/tailscale-20261129-032348/windows-ssh-config` no Pi. Restaurar somente
   após conferir mudanças posteriores; não sobrescrever cegamente outros hosts.

## Teste no hotspot — concluído em29/11/2026

Manter Windows ligado, esta janela aberta e internet ativa. Ativar dados móveis e
hotspot no Redmi. Conectar o Wi-Fi do Pi ao SSID do celular; não é preciso instalar
Tailscale no celular apenas para fornecer internet ao Pi.

Foi criado um perfil NetworkManager Wi-Fi `Redmi`, WPA2/PSK, DHCP IPv4/IPv6.
Após validar a conexão, autoconnect foi habilitado com prioridade abaixo da
Martins e acima do AP original. Nenhuma senha consta deste repositório.

Não depender de `nmcli --ask connection up` pela mesma interface Wi-Fi que será
trocada: o prompt de senha e a sessão SSH podem ser interrompidos. A senha deve
ser salva ANTES da ativação, sem aparecer em argumentos/logs ou arquivos Windows.

`tools/connect-hotspot-windows.py` contém esse procedimento: entrada oculta no
console local, envio por stdin SSH com chave conhecida, Update D-Bus do perfil
preparado no NetworkManager e ativação em unidade systemd TRANSITÓRIA independente
da sessão. Falha de ativação tenta retornar ao perfil anterior. A chave fica
somente no armazenamento próprio do NetworkManager, nunca em argv ou no Git.
Requer perfil Wi-Fi previamente criado, root via sudo não interativo e Python
dbus no Pi; não rodar como teste automático. O prompt Windows teve falha de
comunicação nesta sessão; a conclusão foi pelo mesmo procedimento remoto via
assistente. Não afirmar validação integral da interface interativa do helper.

Na sessão houve falha inicial de console e perda de conexão durante tentativa
interativa. Usuário desligou o hotspot/reiniciou o Pi, que retornou à Martins.
Depois, salvar a credencial antes e ativar independentemente do SSH funcionou.
Não apagar perfis Martins/Hotspot. Para novas trocas, verificar primeiro acesso e
combinar com o usuário; nunca trocar durante captura/stream.

## Verificação feita

Mesma tailnet/usuário confirmados sem publicar dados de conta. Tailscale ping,
SSH com chave conhecida e HTTP200 da PWA/SVG passaram pelo IP virtual. A rota GPS
responde awaiting-authorization sem consultar o receptor. KStars, indiserver e
Caddy conservaram os PIDs originais durante a instalação. O usuário reiniciou o
Pi posteriormente para recuperar a rede. No teste final, perfil ativo Redmi,
SSH pelo alias Tailscale, ping e HTTP200 da PWA foram confirmados. O usuário
confirmou Wi-Fi do celular desligado e internet por dados móveis: acesso entre
redes validado. Não houve consulta GPS ou comandos físicos de câmera/montagem.

Fontes de instalação: [Debian oficial](https://pkgs.tailscale.com/stable/#debian-trixie),
[Windows](https://tailscale.com/docs/install/windows),
[unattended](https://tailscale.com/docs/how-to/run-unattended).

Fontes oficiais: [conectar dispositivos](https://tailscale.com/docs/how-to/connect-to-devices),
[tipos de conexão e relay](https://tailscale.com/docs/reference/connection-types).
