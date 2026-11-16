# Astroberry PWA — protótipo v2

Interface de astrofotografia para Redmi Note 12S em paisagem, inspirada na organização do ASIAIR e na identidade do Astroberry. **SIMULAÇÃO LOCAL: não controla equipamentos.**

## Estado atual

- Interface escura com imagem local, painéis flutuantes e orientação horizontal obrigatória.
- Perfis de equipamentos no navegador, com importação/exportação JSON.
- Sequência fictícia: iniciar, pausar, retomar e cancelar; progresso no aro do disparador e contador no campo.
- Campo centralizado proporcional ao sensor, distância focal configurável e rotação com dois dedos. Ângulo desejado separado do informado fictício; confirmação somente MockBridge.
- Planetário local: 15.544 estrelas, 304 estrelas nomeadas e 3.309 objetos de céu profundo; busca, navegação, seleção e GoTo simulado. Sem horizonte, planetas, precessão ou efemérides atuais.
- Live View real, captura real e integração INDI/Ekos/OnStepX ainda não implementados nesta interface.

## Visualização estática segura

Não execute install.sh, uninstall.sh, backend ou testes de hardware para visualizar esta versão. A documentação antiga é histórica e não constitui instrução para instalar serviços.

Copie frontend/ para uma pasta temporária com o nome pwa/ e sirva **a pasta pai**, preservando o caminho /pwa/:

```text
<pasta-temporaria>/pwa/index.html
```

Exemplo restrito ao próprio computador:

```sh
python -m http.server 8766 --bind 127.0.0.1 --directory <pasta-temporaria>
```

Abra http://127.0.0.1:8766/pwa/ . Encerre com Ctrl+C. Para teste no celular, use o IPv4 da rede local como bind e uma regra de firewall restrita ao IP do telefone; não configure encaminhamento de portas no roteador. Não há registro automático de service worker nem instalação PWA.

## Verificações sem hardware

Com Node.js e Python disponíveis, sem instalar dependências:

```sh
python tests/verify-assets.py
node tests/verify-planetarium.cjs
node tests/verify-sequence.cjs
node tests/verify-two-fingers.cjs
node tests/verify-profile-json.cjs
```

Os demais verify-*.cjs em tests/ também verificam apenas frontend/modelos locais. Scripts test_camera.py/test_capture*.py e resultados históricos ficam fora deste marco e não devem ser executados como regressões.

## Estrutura e preservação

- frontend/: fonte da interface, imagem e fonte locais, catálogos e bibliotecas acompanhadas de atribuição/licenças existentes.
- tests/: verificações estáticas e de modelos, sem backend/hardware.
- ESPECIFICACAO.md: requisitos e limites vigentes.
- CONTEXTO.md: histórico da implementação; prevalecem os registros mais recentes.
- docs/README-historico.md: README anterior, preservado para consulta, não para execução.
- backend/ legado e testes de equipamento permanecem preservados no Pi, fora deste commit; exigem revisão própria de dados locais e integração antes de publicação.
- Backups, resultados, caches, ambientes virtuais, credenciais e configurações locais não são enviados ao GitHub.

O repositório permanece privado. Antes de torná-lo público, revisar documentação histórica, dados identificáveis e proveniência/licenças dos assets. As licenças dos componentes terceiros estão em frontend/data/ e frontend/vendor/. Não presumir que uma licença única substitui as licenças desses componentes.
