# Astroberry PWA

Interface local de astrofotografia para Astroberry/Raspberry Pi 5, otimizada para celular em paisagem. O acesso atual é servido **diretamente pelo Pi em `/pwa/`**, sem servidor Windows.

## Branch de trabalho

**Todos os commits, inclusive mudanças feitas no Pi, pertencem à branch `desenvolvimento`.** Não usar branches históricas de tarefas como destino.

```sh
git clone --branch desenvolvimento --single-branch https://github.com/sm-192/astro-pwa.git astro-pwa
cd astro-pwa
git config --local core.hooksPath .githooks
git config --local remote.origin.push refs/heads/desenvolvimento:refs/heads/desenvolvimento
git config --local push.default simple
```

Ver [política e proteções do repositório](docs/REPOSITORIO.md).

## Estado atual

- Interface escura, painéis flutuantes e orientação horizontal obrigatória.
- Perfis de equipamentos no navegador, com importação/exportação JSON.
- Captura real por Ekos/INDI, ISO, sequência, pausa/retomada/abort, prévia e downloads no Pi. Live View MJPEG validado com EOS500D; outros modelos dependem de driver e testes.
- Campo proporcional ao sensor, focal configurável, planejamento de rotação e mosaicos. Foco/rotador físicos ainda pendentes.
- Stellarium Web Engine local, busca, Gaia até G16 e DSS regional offline. Dados grandes ficam no Pi; receitas e procedência versionadas.
- OnStepX Bluetooth: transporte e telemetria real verificados. Motores, precisão do GoTo e alinhamento presencial ainda não validados.
- Plate solving offline e assistente polar próprio de três imagens; não controla o assistente polar nativo do KStars.
- GPS real com contagem em uso/visíveis e observador do planetário; posição, altitude e horário 3D validados no Pi. Localização sincroniza automaticamente nos formulários ociosos, preservando o local de operações iniciadas; não move/captura. Bateria permanece desconhecida sem sensor.

## Instalação e acesso

O objetivo é reproduzir o estado do projeto a partir do clone. **Ainda não há instalação automática completa validada em um Pi limpo.** Código, units PWA, fragmento Caddy e receitas estão versionados; perfis, pareamento e dados grandes exigem preparação própria.

**Não executar `install.sh` ou `uninstall.sh`: são legados anteriores à arquitetura atual.** Não são necessários para atualizar o frontend. Ver [estado reproduzível e pendências](deploy/REPRODUCAO.md).

No Pi configurado, abrir `http://astroberry.local/pwa/` quando o nome resolver, ou usar o IP do Pi seguido de `/pwa/`. Sensores do celular requerem HTTPS confiável. Não há registro automático de service worker nem instalação PWA.

## Verificações sem hardware

Com Node.js e Python disponíveis, sem instalar dependências:

```sh
python tests/verify-assets.py
node tests/verify-planetarium.cjs
node tests/verify-sequence.cjs
node tests/verify-two-fingers.cjs
node tests/verify-profile-json.cjs
```

Não executar indiscriminadamente todos os testes: scripts com `physical` no nome podem acionar a câmera e exigem autorização presencial. `python3 tools/audit-deployment.py` compara receitas instaladas e pré-requisitos sem alterar arquivos ou consultar equipamentos.

## Estrutura e preservação

- frontend/: fonte da interface, imagem e fonte locais, catálogos e bibliotecas acompanhadas de atribuição/licenças existentes.
- integration/: ponte Python atual Ekos/INDI; deploy/ e tools/: receitas e reprodução.
- tests/: fixtures e verificações; testes físicos são separados e exigem autorização.
- ESPECIFICACAO.md: requisitos e limites vigentes.
- CONTEXTO.md: histórico da implementação; prevalecem os registros mais recentes.
- docs/README-historico.md: README anterior, preservado para consulta, não para execução.
- backend/ legado e testes de equipamento permanecem preservados no Pi, fora deste commit; exigem revisão própria de dados locais e integração antes de publicação.
- Backups, resultados, caches, ambientes virtuais, credenciais e configurações locais não são enviados ao GitHub.

O repositório permanece privado. Antes de torná-lo público, revisar documentação histórica, dados identificáveis e proveniência/licenças dos assets. As licenças dos componentes terceiros estão em frontend/data/ e frontend/vendor/. Não presumir que uma licença única substitui as licenças desses componentes.

GPS automatico: planetario/formularios ociosos e sincronizacao nativa KStars autorizada; exige fix3D+UTC GNSS, Ekos conectado ou desconectado, equipamentos ociosos e nenhuma operacao preparada/ativa. Estado no painel GPS. Nao inicia drivers nem envia comandos fisicos. Ver docs/GPS-SATELITES.md.
