# Proposta de manutenção pelo Tailscale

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

Em 29/11/2026 o Tailscale não estava instalado no Pi. Instalação, login, regras e
troca de rede ainda não autorizados/executados nesta entrega. O projeto continua
aguardando confirmação do usuário antes de consultar/testar o GPS físico.

Fontes oficiais: [conectar dispositivos](https://tailscale.com/docs/how-to/connect-to-devices),
[tipos de conexão e relay](https://tailscale.com/docs/reference/connection-types).
