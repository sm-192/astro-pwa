# Foco pela PWA

O painel **Foco** controla o focador externo da OnStep, separado da câmera.
Abrir o painel apenas consulta o estado. Posição informada pelo driver não
comprova posição física: não há leitura de encoder implementada.

## Preparação após instalar o motor

1. Conectar a OnStep e a câmera pelas seções existentes da PWA.
2. Em Configuração do foco, selecionar o perfil óptico e sua câmera.
   A associação usa a API nativa do KStars; não edita SQLite diretamente.
3. Informar curso mínimo/máximo efetivamente calibrado, passo e curso de busca.
   Os limites anunciados pelo driver não são presumidos como limites da lente.
4. Preparar a câmera no painel Câmera e encerrar captura/Live View antes de focar.

Não há desbloqueio por confirmação de motor livre. Ajustes de posição exigem
configuração válida, conexão pronta e ausência de outra operação. Definir o
curso não redefine a posição zero do motor nem faz homing.

## Diurno

Usar uma cena distante, imóvel e com textura; câmera firme e iluminação estável.
Selecionar **Diurno · nitidez**, exposição e região central (25%, 50% ou 80%).
O tempo deve pertencer aos tempos efetivamente suportados pela câmera. ISO,
formato de captura e demais controles vêm do painel Câmera.

- **Analisar foto**: lê um arquivo já salvo nas capturas, sem conexão de
  câmera/motor. O caminho da imagem aberta é preenchido quando disponível.
  Suporta FITS inteiro, RAW por libraw/rawpy, JPEG e PNG; não usa o JPEG da prévia
  esticada para medir um FITS/RAW. FITS flutuante sem nível de saturação conhecido
  é inconclusivo. JPEG permite comparação relativa, sujeito à compressão.
- **Medir foco**: uma exposição FITS na posição atual. Não afirma foco ótimo.
- **Autofoco**: até 9 posições de busca, 5 de refinamento e uma foto de
  confirmação. Salva os diagnósticos como capturas do alvo `foco-diurno`, com
  quantidade 1 e tipo Light, sem apagar imagens existentes.

Índice de nitidez: energia de gradientes suavizados; maior significa mais detalhe
na mesma cena/região/escala. Não é porcentagem de foco nem medida absoluta entre
lentes, câmeras ou alvos. Recorte central e redução por média limitam custo no Pi.
Sem textura, saturação, mudança significativa de iluminação, curva plana, pico
fora da busca ou confirmação divergente geram resultado inconclusivo. Não amplia
automaticamente o curso. Falta de pico/quadros inválidos retorna ao ponto inicial.
Busca e chegada final usam aproximação de sentido consistente, mas isso não
substitui calibrar a folga mecânica. As fotos diurnas não garantem foco no infinito
nem compensam mudanças posteriores de temperatura ou distância do alvo.

## Estrelas

**Estrelas · HFR** usa captura, seleção de estrelas, medição HFR e autofoco do
Ekos no Pi pelo contrato D-Bus multitrain. A curva mostra amostras recebidas do
Ekos; não apresenta uma curva matemática ajustada pela PWA.

HFR menor representa estrela mais concentrada na mesma configuração. Uma amostra
isolada só é medição. A indicação de conclusão exige estado Complete novo do
Ekos, amostras válidas em pelo menos três posições e equipamentos ociosos.
Exposição, algoritmo e compensação de folga estelares ainda seguem o perfil
nativo de foco do Ekos; esta entrega não expõe todos esses parâmetros pela PWA.

## Parada e integração

Rotas fechadas em `/pwa/bridge/focus`, com origem, CSRF, JSON e IDs de requisição.
Calibração local privada em `run/focus-settings.json`, ignorada pelo Git.
Operação exclusiva contra captura, alinhamento, GoTo e movimento concorrente;
GPS não troca o observador no meio do foco. Parar não depende de vagas da fila
normal da API. Falha de parada bloqueia novas operações até a parada ser revista.
Desligamento cancela foco; o daemon de energia já inclui FOCUS_ABORT_MOTION.

Um processo separado recebe um lease por operação. EOF, término da ponte ou
prazo máximo solicitam apenas parada do foco; no modo estelar, aborta o Focus
somente na instância KStars de origem. Não inicia motores, não faz tracking,
GoTo ou troca de perfil. Não substitui limites/proteções da controladora ou
validação física. As capturas diurnas individuais têm exposição limitada a 10 s.

## Validação desta entrega

Testes sintéticos de nitidez, busca grossa/fina/confirmada, curso, cancelamento,
exclusividade, watchdog, API e interface mobile/desktop. Nenhuma captura ou
movimentação física do agente foi executada. Calibração de curso, direção, folga,
resposta do motor, transferência FITS e precisão real permanecem para validação
presencial após instalação. Dependências científicas e D-Bus já existentes no Pi;
nenhum pacote ou firmware instalado nesta etapa.


## Aproximacao inicial sem referencia fisica

Antes da calibracao salva, botoes manuais usam nudge de1a10passos com watchdog2s.
Isso nao determina zero, curso mecanico ou passos por volta. So permite uma
aproximacao acompanhada pela imagem. Mantem limites anunciados pelo driver,
intertravamentos e parada; nao inicia uma varredura completa automaticamente.
A janela de autofoco deve ser validada antes da busca. Cada teste fisico do
agente exige confirmacao individual de sentido/passos/prazo.

Na inicializacao, consultas usam somente trens OpticalTrain vivos. Getters
Capture dependentes de camera principal sao adiados ate existir seu widget.
Perfil compartilhado com camera-- precisa de associacao explicita pela API
nativa e inicializacao de Capture, sem motor/captura. Backups privados de perfis
ficam no Pi. Essa associacao pessoal nao e incorporada ao clone Git.
