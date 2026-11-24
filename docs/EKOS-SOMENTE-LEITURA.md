# Ekos: primeira integração de leitura

Implementada em 23/11/2026. Abrir **Conexão**, no ícone Wi-Fi da barra
superior. O painel consulta o KStars do Pi; os demais controles continuam
exclusivamente no MockBridge e a indicação SIMULAÇÃO permanece visível.

São consultados os estados de comunicação Ekos/INDI, os nomes de dispositivos
conhecidos pelo KStars e a disponibilidade/estado dos módulos Capture,
Mount, Focus, Align e Guide. Dispositivos podem ser simuladores. Nenhum
equipamento é conectado ou iniciado automaticamente. O perfil ativo no
INDI Web Manager não garante que o Ekos tenha conectado seus módulos.

## Funcionamento

- `integration/ekos_readonly.py` consulta somente uma lista fixa de getters
  D-Bus usando o qdbus6 já instalado. Nenhuma dependência nova.
- Confere NameHasOwner e obtém o proprietário único do serviço antes das
  leituras. As chamadas seguintes usam esse identificador único, evitando
  ativar o KStars se ele sair durante a consulta.
- Não lê logs, imagens, arquivos de captura, senhas, números de série ou
  configurações arbitrárias. Nomes são limitados e exibidos como texto.
- Escreve atomicamente apenas `frontend/telemetry/ekos.json`, servido pelo
  Caddy estático existente em `/pwa/telemetry/ekos.json`. Não abre porta,
  servidor HTTP ou endpoint para comandos. Nada usa `/api` ou `/ws` globais.
  O file_server atual também devolve o snapshot para outros métodos HTTP;
  não interpreta corpos como comandos nem implementa escrita no arquivo.
- O navegador usa somente GET da mesma origem, sem redirects e sem cache.
  Leituras anteriores a 30 segundos ou com relógio divergente são rejeitadas.
  As consultas param ao fechar/substituir o painel. Requisições concorrentes
  são canceladas e respostas antigas não substituem uma leitura nova.
- O coletor usa lock exclusivo para evitar duas instâncias. Falhas não
  substituem valores ausentes por leituras inventadas. JSON, PID e log são
  dados de execução ignorados pelo Git.

## Execução automática — atualização de 23/11/2026

O coletor agora é a unidade **do usuário** `astro-pwa-telemetry.service`,
instalada em `~/.config/systemd/user/`, a partir do arquivo versionado em
`deploy/astro-pwa-telemetry.service`. Está habilitada no `default.target` do
gerenciador de usuário, com reinício após falha e barramento `%t/bus` explícito.
O Pi já tinha `Linger=yes`; essa configuração foi preservada.

Assim, o início está configurado para o boot, inclusive antes do KStars:
na ausência dele, publica indisponibilidade e aguarda sua abertura normal,
sem iniciá-lo. Se o coletor parar, a interface rejeita dados antigos.
Foi testada recuperação após falha do próprio coletor; não foi feito reboot
do Pi. Caddy e os cinco serviços originais mantiveram estados e PIDs.

Operação da unidade do projeto no Pi:

```sh
systemctl --user status astro-pwa-telemetry.service
journalctl --user -u astro-pwa-telemetry.service -n 30
systemctl --user restart astro-pwa-telemetry.service
```

O processo manual anterior foi encerrado após conferir seu comando e usuário.
O lock continua impedindo duas instâncias. Para depuração manual, parar apenas
essa unidade e executar o script; não iniciar outro coletor sobre a unidade
ativa. Não confiar em PID antigo após reboot. Não reinstalar com `install.sh`.

## Validação e próximos passos

Testes sem hardware cobrem KStars ausente ou encerrado durante a consulta,
proprietário único, módulos ausentes, timeout, comandos desconhecidos,
validação dos dados e rejeição de telemetria antiga. Edge/CDP móvel validou
o painel real servido pelo Pi, atualização, concorrência, ausência de GoTo,
interrupção de polling e recursos exclusivamente locais.

Não foram testados equipamentos físicos. Captura, Live View, GoTo, foco,
rotador e configuração dos dispositivos ainda precisam de integrações
próprias e testes presenciais graduais. Não iniciar Ekos/INDI, ligar drivers
ou executar testes físicos para validar somente este painel.

Referências oficiais: [D-Bus do Ekos](https://api.kde.org/legacy/kstars/html/group__EkosDBusInterface.html)
e [estados de comunicação](https://api.kde.org/legacy/kstars/html/namespaceEkos.html).
As assinaturas usadas foram verificadas também na instalação local KStars 3.8.2.

## Leitura ampliada e rascunhos de câmera — 23/11/2026

O snapshot inclui versão do KStars, nomes dos perfis Ekos e estado/perfil do
agendador. Perfil do agendador não é apresentado como perfil ativo do Ekos.
Até oito dispositivos têm propriedades padronizadas lidas por allowlist:
conexão, RA/DEC EOD, rastreamento/park, sensor/pixel/bits, exposição informada,
foco absoluto e ângulo do rotador. Não publica propriedades arbitrárias,
seriais, portas, PINs ou logs. Valores não finitos/fora de faixa ficam ausentes;
posições e exposição só são consultadas com conexão explicitamente On.
O ciclo tem orçamento total de oito segundos, com indicação de leitura parcial.

Detalhes recolhíveis preservam abertura entre atualizações. Quando o driver
informa dimensões completas, Revisar câmera em novo perfil abre um rascunho
local: pixels × tamanho do pixel/1000 fornece dimensão nominal em mm. Tipo de
câmera, focal e demais equipamentos exigem revisão; não são detectados por
esse cálculo. Nada é salvo, ativado ou escrito no Ekos até decisão explícita
do usuário; salvar o perfil continua sendo operação da simulação local.

Testes com fixtures verificaram driver desconectado, NaN, campos sensíveis
excluídos, unidades, preservação do perfil, nomes como texto e detalhes abertos
entre polls. Leituras físicas continuam pendentes da etapa presencial.

## Fila de captura observada — 23/11/2026

O coletor está preparado para consultar a fila existente do Ekos somente
quando Ekos/INDI reportarem prontidão, o módulo Capture estiver disponível e
uma câmera informar conexão On. Não inicia o módulo nem a captura.

Getters fixos fornecem quantidade de trabalhos, ID ativo, frames previstos e
concluídos, duração e segundos restantes da exposição. O percentual observado
é calculado somente com duração/restante válidos; não é um timer inventado.
IDs são limitados e verificados contra a quantidade de trabalhos antes de
consultar getters indexados. A troca de ID/quantidade durante a leitura
invalida o resumo do trabalho, em vez de misturar seus contadores.

Os dados aparecem em detalhes no painel Conexão, identificados como leitura
do Ekos. Não sobrescrevem o anel de captura, o contador da imagem nem a
exposição simulada. Sem câmera, mostra aguardando; nenhum número é inventado.
Não lê nomes/caminhos de arquivos de captura, não carrega filas e não chama
start/pause/abort. Captura e Live View físicos continuam para testes presenciais.

Fixtures validaram 3/10, segundos/percentual, ausência/desconexão, ID inválido,
fila alterada e preservação dos controles simulados. Na instalação atual o
módulo está indisponível, portanto getters indexados não foram executados em
equipamento físico. Referência: [getters Capture D-Bus](https://api.kde.org/legacy/kstars/html/group__CaptureDBusInterface.html).
