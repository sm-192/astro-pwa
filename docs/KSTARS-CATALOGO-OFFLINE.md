# Ponte de catálogo local do KStars

Implementada em 23/11/2026. Complementa a busca do planetário; a renderização
continua no Stellarium Web Engine e a lista local continua funcionando se
a ponte ou o KStars estiverem indisponíveis.

`integration/readonly_api.py` é um serviço do usuário, com listener apenas
em **127.0.0.1:8767**. O Caddy encaminha somente `/pwa/bridge/*` para ele:

- `GET /pwa/bridge/health`: disponibilidade da ponte e comandos desabilitados.
- `GET /pwa/bridge/catalog?q=M42`: consulta por nome exato no KStars.
- Métodos de escrita retornam 405; caminhos não definidos retornam 404.

Não é RPC genérico. Não aceita nomes de métodos D-Bus, arquivos ou comandos.
Queries têm limite de tamanho e caracteres de controle; parâmetros extras
são rejeitados. Concorrência limitada a duas consultas; origens diferentes
são rejeitadas quando informadas. Não há CORS liberado nem logs com queries.
Nenhuma porta nova fica exposta à rede externa ao Pi.

O resolver primeiro identifica o proprietário único do KStars no barramento,
sem iniciá-lo. Chama somente `getObjectDataXML(nome, false, false)`; os dois
flags desabilitam resolução pela internet e armazenamento de objetos resolvidos.
M/NGC/IC são normalizados: a instalação local responde a `M 42`, enquanto
`M42` pode não existir diretamente. Não há busca parcial nativa; as sugestões
parciais continuam vindo dos catálogos locais/Stellarium.

XML é limitado, sem DTD/entidades, e somente metadados astronômicos permitidos
são publicados. As coordenadas vêm explicitamente dos campos **J2000**,
convertendo AR em graus para horas. Não substituir pelos campos EOD. A origem
KStars e a época J2000 são exibidas e preservadas no alvo da sessão. Isso não
implementa transformação de coordenadas para um GoTo físico.

A interface aplica debounce/cancelamento e marca os resultados com KStars.
Inspecionar ou selecionar não move a montagem; GoTo continua MockBridge.
Nenhum dispositivo, Ekos, driver ou pareamento é iniciado por uma consulta.

## Operação

```sh
systemctl --user status astro-pwa-readonly-api.service
journalctl --user -u astro-pwa-readonly-api.service -n 30
systemctl --user restart astro-pwa-readonly-api.service
```

Unidade versionada em `deploy/astro-pwa-readonly-api.service`. Não precisa
instalar bibliotecas Python. Fonte do fragmento Caddy em `deploy/caddy-pwa.conf`.
Backup anterior no Pi em `backups/kstars-catalog-20261124-023025` (UTC).
O candidato completo foi validado antes da recarga graciosa; Caddy manteve
o PID e as rotas `/`, `/api` e a publicação estática foram preservadas.

Testes sem hardware cobrem XML inválido, J2000/EOD, flags offline, normalização,
métodos, origens, concorrência e mensagens sanitizadas. Edge/CDP confirmou M42
e Sirius no catálogo real do Pi, seleção com origem/época, ausência de GoTo e
fallback local com indisponibilidade simulada apenas no navegador.

Referência primária: [implementação D-Bus do KStars](https://api.kde.org/legacy/kstars/html/kstarsdbus_8cpp_source.html).
