# Operação real e conexão pelo Ekos

Atualizado em 25/11/2026 (Brasil). Nenhum equipamento estava conectado durante esta implementação. Testes de contratos e navegador usam fixtures; não certificam operação física.

## Operação normal

A aplicação abre no planetário, usando apenas adaptadores reais de câmera e montagem. Não há MockBridge, sequência fictícia, progresso artificial ou demonstração de bateria na inicialização. As bibliotecas históricas de simulação permanecem preservadas no repositório, fora dos scripts carregados pela página.

Sem equipamento, os comandos ficam indisponíveis. Bateria sem sensor mostra `—%`. O enquadramento/mosaico é planejamento óptico; o ângulo informado pelo rotacionador fica desconhecido e o botão de movimento desativado. Foco/autofocus e movimento manual pelas setas ainda não têm integração validada e não simulam uma operação.

Captura, Live View, arquivos, GoTo corretivo e assistente polar usam os adaptadores nativos existentes. Exigem habilitação e ação explícita; abrir a página/painéis só consulta dados. O polar usa três imagens, giro manual em AR e ajustes manuais de altitude/azimute, com refresh WCS próprio; não controla o PAH nativo por D-Bus. Consulte também INTEGRACAO-MONTAGEM-GOTO-POLAR.md e CAMERA-EKOS.md.

## Conexão

O ícone de conexão abre perfis **nativos existentes** do KStars, lidos do SQLite em modo somente leitura. Perfis com simuladores, scripts, drivers remotos ou servidor remoto não suportado são bloqueados. Perfis ópticos locais da PWA não criam perfis INDI. Criação/edição nativa ainda usa KStars; não escrevemos no banco de dados ativo.

`Iniciar e conectar perfil REAL` seleciona um perfil e usa somente métodos fixos do Manager Ekos: setProfile/start/connectDevices. Não pareia Bluetooth, não cria rfcomm e não inicia automaticamente ao carregar a página. A montagem usa o transporte já configurado no driver INDI. Perfis Auto Connect desativado recebem uma chamada explícita connectDevices após o início. Há espera limitada, estados de conexão parcial, proteção de concorrência, CSRF/origem e idempotência; respostas incertas não repetem comandos.

Na inspeção atual, OnstepX contém drivers reais GPSD, SkySafari, Canon DSLR e LX200 OnStep. `Teste Canon` contém também simuladores e é bloqueado. Câmera/montagem verificam nome, executável DRIVER_EXEC quando disponível e SIMULATION.ENABLE dos dispositivos conectados. GPSD/SkySafari só são aceitos como auxiliares pelos executáveis conhecidos; a ponte não lhes envia comandos. INDI agregado em erro parcial não é suficiente para declarar um equipamento pronto: a conexão e o contrato individual continuam obrigatórios.

Há um servidor INDI pré-existente na porta 7624, independente do Ekos inativo. A PWA informa conflito e bloqueia outro início. Não o encerra automaticamente. O painel oferece link ao Web Manager existente na porta 8624 para inspeção pelo usuário. O nome do perfil ativo nesse Manager não prova quais drivers estão rodando; não encerrar por presumir que sejam simuladores.

Encerrar/desconectar pela PWA exige sessão iniciada pela ponte atual, operações concluídas, câmera e montagem desabilitadas e, se houver montagem, estado verificável e estacionamento confirmado. Captura externa/estado desconhecido bloqueiam. Cancelar espera não encerra drivers. Propriedade da sessão está em memória; após reiniciar a ponte, a sessão anterior não é assumida nem encerrada automaticamente.

## Publicação e validação

Rotas isoladas `/pwa/bridge/session` e POST `/start`, `/connect`, `/disconnect`, `/stop`, `/cancel`; sem RPC arbitrário e sem rotas globais. O health informa realOnly. Interface: `/pwa/?v=real-only`. Não foi registrado service worker, instalado pacote ou alterado Caddy, rede, INDI/KStars originais.

Backup datado no Pi: `backups/real-only-session-20261126-021426` (UTC), com arquivos afetados e notas locais preservadas. A ponte própria só foi recarregada após confirmar câmera/montagem desarmadas, nenhum lote/live/solver em andamento.

Testes: verify-ekos-session.py, verify-camera-control.py, verify-live-and-files.py, verify-mount-polar-goto.py, verify-readonly-api.py, verify-assets.py; navegador verify-real-only-browser.cjs e verify-native-workflows-browser.cjs com comandos interceptados. O primeiro verifica zero POST automático, perfis simuladores bloqueados, conflito de servidor e leituras desconhecidas. Testes históricos de Mock são fixtures de desenvolvimento, não um modo disponível no produto.

Pendências para uso físico: validar câmera/formatos/Live View com driver e modelo reais; conexão Bluetooth OnStepX, limites, estacionamento e GoTo sob supervisão; precisão solver/polar no céu; perfis nativos completos sem VNC; GPSd, foco/autofocus e rotacionador real. Não declarar o sistema 100% operacional sem essas etapas.
