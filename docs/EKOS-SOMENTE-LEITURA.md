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

## Execução atual e reinicialização

O coletor roda como processo isolado do projeto, sem unidade systemd
instalada. **Ainda não inicia automaticamente após reiniciar o Pi.**
Se ele parar, a PWA informa leitura indisponível/desatualizada; os controles
simulados continuam disponíveis. O próximo passo de implantação é preparar
a inicialização automática do coletor com o barramento D-Bus do usuário,
sem modificar os serviços originais do Astroberry.

Execução manual no Pi, sem comandos físicos:

```sh
cd ~/astro-pwa
python3 integration/ekos_readonly.py          # uma leitura
python3 integration/ekos_readonly.py --watch  # repetição; Ctrl+C para sair
```

Consultar o PID em `run/ekos-readonly.pid` e conferir o processo antes de
encerrar uma instância em segundo plano; não confiar em PID antigo após reboot.
O lock impede iniciar outra instância enquanto a atual estiver ativa.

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
