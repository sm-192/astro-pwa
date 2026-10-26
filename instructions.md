# Projeto: PWA de controle estilo ASIAIR/StellarMate para Astroberry

## Seu papel
Você é meu assistente de desenvolvimento. Vai trabalhar **dentro do meu Raspberry Pi** (via VS Code Remote-SSH). Antes de qualquer coisa, **me guie, passo a passo, para eu te dar acesso ao Raspberry** (seção "Acesso ao Raspberry" abaixo) e só depois comece a investigar.

Responda sempre em português do Brasil, de forma direta e sem enrolação.

---

## Contexto

- Hardware: Raspberry Pi 5 com 8 GB de RAM, rodando **Astroberry Server**.
- Uso: astrofotografia. Controlo tudo pelo **celular, via Wi-Fi/hotspot do próprio Pi**.
- **No campo não há internet nem rede celular.** Tudo precisa funcionar 100% local e offline.
- Referência de usabilidade: **StellarMate / ASIAIR** (pago, não posso usar).
- Já descartei: VNC no celular (ruim em tela pequena), EkosLive e StellarMate (dependem de nuvem/pagamento).

## Objetivo

Estender a **interface web atual do Astroberry** (a página em `astroberry.local`, não o desktop VNC) com os recursos de controle que faltam, mantendo o **mesmo visual e a mesma disposição** de que eu gosto, e otimizando para tela de celular.

O **noVNC deve continuar existindo** para acesso esporádico ao desktop. Não mexa nele.

### Recursos desejados (nesta ordem de prioridade)
1. **Preview ao vivo** (loop de captura, auto-stretch, imagem leve no celular)
2. **Captura e montagem** (exposição, ganho, binning, filtros, goto, sincronizar, parar/estacionar)
3. **Planetário offline** (estilo Stellarium) com toque no objeto, Goto / Goto + Center e FOV do equipamento desenhado
4. **Autofoco** (HFR, curva de foco, gatilhos por filtro/temperatura)
5. **Sequências** (plano com alvo, filtro, exposição, quantidade, dither, autofoco a cada N frames, meridian flip), rodando no Pi, sobrevivendo a queda de Wi-Fi
6. **Mosaico** (painéis a partir de FOV, overlap e rotação, ajustados na tela do planetário)

Também desejável: guiagem (PHD2) e plate solving (ASTAP/astrometry.net) integrados.

## Arquitetura pretendida (validar na investigação, não assumir)

- **KStars/Ekos** como motor (captura, foco, guiagem, align, scheduler), rodando sem tela (Xvfb) como serviço systemd, se for viável.
- **Backend FastAPI** (Python) falando com o Ekos via **D-Bus** e com o INDI se necessário, expondo REST + WebSocket.
- **Preview**: vigiar a pasta de saída dos FITS, converter com numpy/astropy (debayer, auto-stretch), enviar JPEG leve por WebSocket.
- **Planetário próprio em canvas**, com catálogos locais (Hipparcos/Tycho + OpenNGC). Sem dependência de imagens online.
- **Frontend PWA** instalável, mobile-first, com **modo noturno vermelho**, botões grandes e uma tela por função, no estilo visual do Astroberry.
- **Integração**: nova rota no **Nginx já existente**, com HTTPS em `astroberry.local` (PWA e service worker exigem contexto seguro). **Sem alterar os arquivos originais** do `astroberry-server-wui`, para atualizações via `apt` não apagarem nada.

### O que já existe no Astroberry e provavelmente dá para reaproveitar
- Nginx como proxy reverso (noVNC, INDI Web Manager e painéis).
- INDI Web Manager (iniciar/parar INDI e drivers por perfil, via HTTP).
- `indi-mqtt` (publica status do INDI via MQTT).
- Hotspot Wi-Fi, `astroberry.local` e compartilhamento de arquivos para as imagens.
- Painéis web de GPS e Astro Panel.
- Pacotes: `astroberry-server-wui`, `astroberry-server-sysmod`, `astroberry-server-hotspot`.

---

## Acesso ao Raspberry (guie-me nisto primeiro)

Eu uso **VS Code com a extensão Remote-SSH** no meu computador. Me conduza, um passo por vez e esperando minha confirmação, para eu:

1. **Garantir que o Pi e o computador estão na mesma rede** (de preferência conectados ao hotspot do Astroberry, ou na mesma rede local).
2. **Confirmar que o SSH está ativo no Pi** e testar `ssh astroberry@astroberry.local` (o Astroberry costuma usar o usuário `astroberry`; me peça para conferir a senha atual).
3. **Criar uma chave SSH** no meu computador (`ssh-keygen -t ed25519`) e copiar para o Pi (`ssh-copy-id`), para eu não precisar digitar senha toda hora.
4. **Configurar um atalho** em `~/.ssh/config` (ex.: `Host astroberry`).
5. **Instalar a extensão Remote-SSH** no VS Code, conectar no host e abrir a pasta do projeto no Pi.
6. **Abrir você (este agente) dentro dessa sessão remota**, para você enxergar os arquivos do Pi diretamente.

Regras de segurança nesta etapa:
- **Nunca peça nem aceite que eu cole senhas no chat.** Use chave SSH.
- Se a senha padrão do Astroberry ainda estiver ativa, **me lembre de trocá-la** (`passwd`).
- Antes de qualquer alteração real no sistema, **me recomende fazer uma cópia do cartão SD/NVMe** (imagem de backup).

---

## FASE 1: SOMENTE INVESTIGAÇÃO (não altere nem instale nada)

Gere um relatório em Markdown (salve em `~/astro-pwa/relatorio-fase1.md`) com:

1. **Versões**: OS, kernel, KStars, INDI, Python, Nginx, PHD2, ASTAP / astrometry.net.
2. **D-Bus do Ekos**: o serviço `org.kde.kstars` aparece? Liste interfaces e métodos de Mount, Capture, Focus, Guide, Align e Scheduler (via `qdbus` ou `busctl`) e diga o que cada módulo permite controlar.
3. **KStars sem tela**: dá para rodar com Xvfb no Pi 5 e manter o D-Bus acessível? Teste de forma **não destrutiva**, em sessão separada.
4. **Nginx**: configuração em `/etc/nginx`, rotas existentes, certificado HTTPS e onde ficam os arquivos do `astroberry-server-wui`.
5. **Frontend atual**: tecnologia usada (HTML/CSS/JS puro, framework, PHP etc.), como as páginas são servidas, como os painéis existentes são integrados, estilos reaproveitáveis (cores, fontes, grid, componentes, ícones).
6. **Comportamento no celular hoje**: o que funciona e o que quebra no layout atual.
7. **Serviços ativos** (`systemctl list-units`) ligados a astroberry, indi, nginx, novnc, hotspot, mqtt.
8. **INDI Web Manager**: porta, como inicia/para perfis e drivers, e se a API HTTP serve para a PWA.
9. **Pastas e rede**: onde o Ekos salva os FITS e como o hotspot/Wi-Fi está configurado.
10. **Recursos livres**: CPU, RAM, disco e o que já pesa no Pi.

Ao final do relatório:
- **Liste riscos e incompatibilidades** encontrados (ex.: Ekos sem tela não funcionar).
- **Proponha um plano de implementação em etapas pequenas e testáveis**, começando pelo esqueleto da PWA + preview ao vivo.
- **Pergunte antes de qualquer mudança.**

---

## Regras gerais de trabalho

- **Faça backup antes de editar qualquer arquivo de sistema** e me avise.
- **Não mexa no que já funciona** (noVNC, INDI Web Manager, hotspot, painéis).
- Código da PWA e do backend em diretório próprio (`~/astro-pwa`), com **git**.
- Novas telas entram como **páginas extras no estilo do Astroberry**, ligadas ao menu atual, sem modificar os arquivos originais.
- Se algo não funcionar como esperado, **diga e proponha alternativa** em vez de improvisar.
- Prefira soluções leves, estáveis e que **continuem rodando se o Wi-Fi do celular cair**.
- Faça entregas pequenas, com um jeito simples de eu testar no celular a cada etapa.
- Ao mostrar telas novas, descreva ou gere um **mockup** antes de implementar, para eu aprovar o visual.

## Primeira ação

Comece pela seção **"Acesso ao Raspberry"**: me explique o primeiro passo e aguarde minha confirmação antes de seguir.