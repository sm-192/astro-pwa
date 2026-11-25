# Câmera e alinhamento polar — 24/11/2026

## Primeira versão utilizável

O botão **Alinh. polar** abre um assistente de três imagens resolvidas no Pi.
O cálculo usa a geometria do KStars: transformar os centros resolvidos para
o horizonte local em seus horários de captura, estimar o eixo comum às três
posições e compará-lo com o polo norte ou sul visível.

Este é um assistente próprio, com **rotação manual de AR**, e não o PAH
automático nativo do Ekos. Na geração instalada, KStars 3.8.2, a interface
D-Bus Align não exporta iniciar/atualizar/parar PAH. Este assistente não automatiza
a GUI nem movimentos da montagem. Agora há atualização
por novas imagens resolvidas e orientação WCS, com indicação sobre a foto.
Não é rastreamento de uma estrela; refaça as três medidas para conferir a precisão.
Ver [integração e correção visual](INTEGRACAO-MONTAGEM-GOTO-POLAR.md).

## Como usar

1. Confira relógio UTC do Pi e foco. Informe a posição real do equipamento
   no assistente: latitude, longitude e altitude. GPSd ainda não alimenta
   estes campos. Pressão zero desativa refração; outra pressão deve ser real.
2. Prepare nova medição. A montagem deve estar aproximadamente apontada
   para o polo correspondente ao hemisfério, sem obstáculos à rotação.
3. Use um FITS 2D salvo em **Arquivos → Usar no alinhamento polar** ou o
   botão explícito **Capturar uma medida real**. Para capturar, a câmera
   precisa estar conectada no Ekos, com modo real habilitado na PWA, fila
   disponível, perfil somente câmera e Live View parado. O assistente pede
   uma exposição Light FITS e depois restaura as configurações da sessão.
4. Clique **Resolver esta imagem** e aguarde. Entre imagens, gire somente
   AR aproximadamente 20–30 graus, sempre no mesmo sentido. Mantenha DEC,
   tripé e câmera fixos; não mova eixos durante exposições. Repita até três.
5. Leia as correções angulares de altitude e azimute geográfico. Elas não
   indicam sentido de giro dos parafusos. Ajuste manualmente e faça outra
   medição completa. O resultado é uma estimativa experimental, não uma
   confirmação de precisão de guiagem.

**Cancelar solução** interrompe apenas o solver iniciado pelo projeto.
**Interromper esta captura** usa o abort restrito à fila de câmera da PWA.
Nenhum desses botões envia GoTo, tracking, giro de AR ou comandos INDI
genéricos. Rotação manual fica sob controle do operador, fora desta ponte.

## Solver offline e limites

Usa o `solve-field` 0.97 já instalado, sem rede durante a resolução. Os
índices ficam somente no Pi, em `run/astrometry/indexes`, fora do Git:
4208 a 4219 mais o pequeno 4119 oficial de demonstração, aproximadamente
153,12 MiB. Receita reproduzível: `tools/fetch-polar-indexes.py`; manifesto
com origens, hashes e créditos em `run/astrometry/`. Nenhum `/etc` foi
alterado. A receita baixa dados quando executada; a operação normal é offline.

Esta seleção inicial prioriza campos amplos, aproximadamente a partir de
um grau. Telescópios com campos menores precisarão de índices em escalas
menores. Não equivale a uma cobertura universal de qualquer câmera/lente.

O campo aproximado sugerido vem do perfil de sensor/distância focal e pode
ser ajustado ou apagado para busca cega. FITS precisa ter `DATE-OBS` UTC;
`EXPTIME` fornece o meio da exposição. Não usa coordenadas pré-gravadas
como substituto da resolução dos pixels. Imagens devem ter horários
crescentes, dentro de 30 minutos. Geometria degenerada, repetições e eixo
mais de 15 graus distante do polo são rejeitados. Limite por imagem:
512 MiB/64 milhões de pixels; solver limitado a 60 s de CPU/90 s de parede.

As tabelas IERS disponíveis no sistema podem estar desatualizadas para a
data de observação; Astropy avisou sobre isso nos testes de novembro/2026.
Downloads automáticos estão desativados para garantir operação offline.
Essa limitação, refração, flexão e horário/localização incorretos afetam a
precisão; ainda falta validação física contra o assistente do Ekos.

## Fotos reais na interface

**Visualizar última exposição** usa somente um arquivo já confirmado pelo
contador do Ekos e encontrado na pasta da própria sessão. FITS monocromático
e RGB, Bayer com preview RGB 2×2, JPEG/PNG/TIFF e RAW suportado pelo LibRaw
instalado têm visualização JPEG limitada a 1600×1200. Formatos RAW dependem
do decodificador; compatibilidade de toda câmera não foi validada.

O histograma corresponde ao preview, não aos valores científicos do FITS.
Auto-stretch altera a visualização e preserva o original. A opção de atualizar
novas fotos é explícita; a home continua sendo o planetário. **Arquivos**
também abre fotos salvas. Download do original continua separado, e o lote
em gravação permanece protegido contra download em massa.

Ganho/offset aparecem somente quando o driver informa propriedades nativas
graváveis reconhecidas, com seus limites. Campos vazios mantêm os valores
do driver. São enviados na fila ESQ da exposição, sem escrita imediata ao
digitar. ISO continua disponível apenas quando informado pela câmera.

## Validação e pendências

Testes usam FITS e D-Bus fictícios: originais preservados, Bayer/histograma,
ganho/offset na ESQ, CSRF, três soluções sintéticas nos dois hemisférios,
idempotência e interface mobile com respostas interceptadas. Nenhuma
exposição física, streaming ou movimento de montagem foi executado.

O solver real resolveu o APOD4 oficial de teste em 16,9 s, com coordenadas
aproximadas AR 187,1971°, DEC +56,6955°. O FITS de teste recebeu UTC sintético
e ficou na pasta privada de QA; não é uma captura real nem valida alinhamento.
A imagem demonstrativa da Via Láctea do projeto não resolveu em 71,6 s com
essa cobertura. Nem toda imagem bonita contém estrelas utilizáveis pelo solver.

Pendentes: teste presencial de exposição/arquivo/Live View, comparação polar
real, índices para campos menores, GPSd, configuração/conexão de perfis pela
PWA e futura rotação automática segura da montagem. Até lá, conectar a câmera
no Ekos ainda é pré-requisito; não declarar configuração completa sem VNC.

Referências oficiais: [geometria PolarAlign do KStars 3.8](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/ekos/align/polaralign.cpp),
[contrato D-Bus Align](https://github.com/KDE/kstars/blob/596aa14152a329996c49765baf941ea70cee4157/kstars/org.kde.kstars.Ekos.Align.xml),
[Astrometry.net](https://astrometry.net/doc/readme.html),
[índices 4200](https://data.astrometry.net/4200/),
[créditos das demonstrações](https://github.com/dstndstn/astrometry.net/blob/main/demo/CREDITS).


## Solver compartilhado - 25/11/2026 UTC

Plate Solve individual agora usa a mesma base local, com uma trava comum para
evitar duas resolucoes concorrentes. Resultados e cancelamento continuam
separados. Veja [Plate Solve e centralizacao](PLATE-SOLVE-E-CENTRALIZACAO.md).
