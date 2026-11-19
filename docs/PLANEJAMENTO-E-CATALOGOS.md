# Planejamento e céu offline - 18/11/2026

## Interação

- Campo mostra a focal da sessão em mm. Resolução permanece no perfil e nos cálculos.
- Navegação do céu não soma a orientação celeste ao ângulo visual definido para o campo. O valor desejado e o informado pelo rotador continuam separados.
- No planetário, **Posicionar** abre edição do campo: um dedo ou mouse arrasta; dois dedos transladam e giram, sem redimensionar. Confirmar posição guarda o centro RA/DEC e os ângulos visual e celeste; Cancelar restaura a edição anterior. Navegar, sair ou redimensionar cancela a edição em aberto.
- Com mosaico gerado, **Posicionar grade** move a grade completa. Dois dedos giram o conjunto. A cada alteração o plano esférico é recalculado, preservando sensor, focal, linhas, colunas, sobreposição e ordem; não se alteram quadros isoladamente. A projeção de áreas grandes na esfera naturalmente pode apresentar perspectiva; não é uma malha deformada por CSS.
- Fora da edição, os gestos continuam navegando o céu. O campo pode permanecer na região planejada; após GoTo fictício do campo a vista centraliza e o campo volta ao centro. A foto demo sem WCS não aceita planejamento celeste por arraste.
- **GoTo campo sim.** aponta para o centro da região livre; **GoTo centro sim.** aponta para o centro do plano. No editor de mosaico, escolher um índice e **GoTo painel sim.** aponta somente para esse painel. Nenhuma dessas ações inicia sequência ou confirma rotação.
- Captura/GoTo/rotador pendentes bloqueiam a edição. Captura, troca de perfil, sensores e outros GoTos são bloqueados enquanto houver posicionamento não confirmado. Cancelamento de ponteiro restaura o gesto corrente. Operações seguem exclusivamente MockBridge.

## Pacotes locais

- Fonte estelar oficial Stellarium `surveys/stars/v1`: cobertura dos níveis 0 a 3, 1020 tiles EPH, limite declarado magnitude 12. Substitui a fonte de renderização até magnitude 7; arquivos anteriores preservados. Profundidade exibida depende de zoom e brilho; busca nativa continua limitada às designações disponíveis e aos dados carregados.
- DSS colorido oficial servido pelo Stellarium: 768 tiles WebP no nível 3 e Allsky, cobrindo o céu. `hips_order` local limitado a 3 para não solicitar níveis que não foram baixados. Aproximadamente 26 segundos de arco por pixel nominal neste nível (512 pixels/tile), sem prometer detalhes máximos do desktop.
- Imagem DSS aparece progressivamente no motor com campo abaixo de aproximadamente 20 graus. Ativar/desativar em Visual > Imagens DSS locais. Não confundir textura fotográfica com catálogo DSO: o catálogo de objetos de céu profundo desta entrega permanece o anterior.
- Pacotes adicionais: 1789 assets binários, cerca de 37,71 MiB. Manifesto `frontend/vendor/stellarium/skydata/offline-packs.json` registra URLs de origem, tamanhos e SHA-256. As properties originais, créditos e agradecimentos foram preservados junto dos dados. DSS: STScI/NASA, composição e HEALPix por CDS/CNRS/Unistra.
- Não há streaming externo durante uso. URLs nos metadados são procedência, não endpoints da aplicação. Ferramenta manual `tools/download-offline-sky-packs.py` reproduz o download no desenvolvimento; não é chamada pela PWA nem executada no Pi. TLS validado; sem desabilitar verificação de certificados.
- Motor JS/WASM inalterado, sem instalação. Service worker preparado apenas para /pwa/, sem registro automático ou limpeza de outros caches. Eventual instalação/cache de todo o pacote depende de validação de espaço numa etapa própria.

## Publicação futura pelo AP

Esta entrega não publica a PWA no Pi. A prévia permanece estática no Windows.

1. Na etapa autorizada, confirmar IP e configuração efetiva do AP, sem assumir endereço do roteador doméstico. A referência histórica do hotspot era 10.42.0.1; ainda precisa confirmar no modo AP.
2. Inspecionar e preservar o servidor existente; preparar uma rota estática isolada `/pwa/`, sem ocupar `/`, `/api` ou `/ws`, sem instalar backend e sem alterar rotas do Astroberry Manager/INDI. Apresentar a mudança concreta antes de aplicar configuração ou serviço.
3. Servir os mesmos arquivos e catálogos locais. Planejar HTTPS com certificado confiável pelo Android antes de habilitar sensores; HTTP serve a visualização, mas não libera giroscópio no Chrome da LAN.
4. Validar no Redmi conectado somente ao AP, sem internet e sem Windows: carregamento inicial completo, recarga, imagens DSS, navegação, seleção e planejamento simulados. Auditar ausência de requisições externas.
5. Instalação PWA, registro de SW e integração real continuam separados. O gpsd e os equipamentos não foram conectados nesta entrega.

## Validação

Testes de sintaxe/assets, integridade dos pacotes e regressões puras; Edge/CDP com toque e densidade 2,75× testa navegação, focal, ângulo travado, translação/rotação/cancelamento, GoTo livre e recursos locais. Evidência física no Redmi ainda necessária. Sensores seguem dependentes de HTTPS confiável; eventos sintéticos de orientação não constituem validação física.

Validação desta entrega: motor retornou estrelas de magnitude 7,125, ausentes no limite anterior; carregou tiles DSS locais e exibiu a região de M42. Screenshot de QA local `stellarium-dss-qa.png` inspecionado. O teste consulta os valores nativos por callback C sem depender de `listObjs` do wrapper antigo, cujo construtor reutiliza o array temporário da listagem. Nenhum binário foi alterado para essa verificação. Metadados Markdown da cultura ocidental são servidos com LF para evitar erros de parsing causados por CRLF no Windows.
