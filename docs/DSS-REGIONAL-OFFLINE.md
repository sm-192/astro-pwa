# Imagens DSS regionais offline

Iteração de 20/11/2026. A base fotográfica geral continua no nível HiPS 3
(cerca de 52 segundos de arco por pixel). O pacote regional acrescenta os
níveis 4–7, chegando a cerca de 3,2 segundos de arco por pixel: dezesseis
vezes mais amostras por dimensão. É uma escala nominal, não uma garantia
de resolução física ou qualidade uniforme das placas fotográficas.

## Cobertura inicial

Órion/M42 (raio de 4°), Rho Ophiuchi/IC4604 (7°), Carina/NGC3372 (4°),
Laguna/M8 (3°, incluindo a região da Trífida), Águia/M16 (3°), Ômega/M17 (3°),
América do Norte/NGC7000 (4°), Roseta/NGC2244 (3°), Andrômeda/M31 (4°),
Triângulo/M33 (3°), Grande Nuvem de Magalhães (6°), Pequena Nuvem de
Magalhães (4°) e Califórnia/NGC1499 (3°).

Os centros vêm do catálogo local existente. A seleção conservadora inclui
bordas dos discos e todos os ancestrais HEALPix; não se restringe ao tile
central do objeto. O motor recebe as texturas originais em sua geometria
nativa, sem sobrepor fotos retangulares sem astrometria.

Fora dessas regiões, tiles detalhados ausentes retornam 404 localmente e
o Stellarium usa a textura ancestral disponível. A cobertura geral não
foi removida. Os avisos 404 dessas bordas não significam acesso à internet.
Aproxime o céu para solicitar os níveis detalhados; o motor mantém seu
carregamento progressivo e cache gráfico.

## Reprodução no Pi

Ferramentas manuais, não executadas pela PWA:

```sh
python3 tools/build-dss-regions.py --stage ~/astro-dss-build-20261120 --plan
python3 -u tools/build-dss-regions.py --stage ~/astro-dss-build-20261120
python3 tools/build-dss-regions.py --stage ~/astro-dss-build-20261120 --verify
python3 tools/publish-dss-regions.py --stage ~/astro-dss-build-20261120
```

O gerador possui teto de 768 MiB, valida RIFF/WebP, tamanho e SHA-256,
permite retomada e só cria READY após verificar a seleção completa.
A publicação verifica novamente, recusa sobrescrever texturas diferentes,
faz backup dos metadados anteriores e ativa `hips_order=7` por último.
Não modifica o servidor, o binário do motor nem os equipamentos.

`regions.json` registra centros, raios, URLs, tamanhos e hashes; é versionado.
Texturas adicionais e o marcador REGIONS-READY ficam somente no Pi e são
ignorados pelo Git. Não copiar os dados para o Windows. O staging é
preservado para conferência e eventual recuperação.

Fonte: levantamento DSS colorido já utilizado pelo Stellarium, em
https://stellarium.sfo2.cdn.digitaloceanspaces.com/surveys/dss/v1/ .
Créditos e propriedades originais STScI/NASA e CDS/CNRS/Unistra permanecem
em `properties.upstream.txt`; não foram alterados ou removidos.
Internet é necessária para preparar o pacote, não para usar o planetário.

## Validação

`tests/verify-dss-regions.py` verifica centros HEALPix, cobertura dos 13
alvos, hierarquia e rejeição de conteúdo inválido, sem rede ou hardware.
`tests/verify-dss-browser.cjs` abre a publicação do Pi com densidade móvel
2,75×, verifica carregamento dos tiles, ausência de recursos externos e
de GoTo automático. Usa `DSS_EXPECT_ORDER=3` para a referência anterior e
`7` para o pacote novo; salva comparações em ASTROBERRY_QA_OUTPUT.
É navegador emulado; avaliação física da fluidez/qualidade no Redmi e
conexão exclusiva ao AP continuam sendo verificações manuais.

O catálogo Gaia G≤16 permanece independente e inalterado. Esta melhoria
é fotográfica: não acrescenta guiagem, captura ou controle real.
