# Gaia G<=16 concluido no Pi - 18/11/2026

- Pacote completo: 84675941 estrelas, 44780 tiles, 1536.65 MiB, niveis 3 a 8. READY e manifesto SHA-256 verificados no staging e no destino.
- Local: frontend/vendor/stellarium/skydata/gaia16/. Dados volumosos somente no Pi, conforme pedido. Windows continua na base ate magnitude 12; nao copiar o pacote completo para o Windows.
- Codigo, metadados, manifesto e testes no Git; tiles e READY ignorados de proposito. Reproducao manual com tools/build-gaia16.py; uso do mapa nao consulta internet.
- Edge/CDP selecionou estrela Gaia real G=15.9375; eventos sinteticos de sensores e regressoes de navegacao/mosaico/GoTo mock passaram. Catalogo nao implementa guiagem real.
- DSS permanece nivel 3 (~52 arcsec/pixel). Mais detalhes exigem tiles fotograficos superiores; niveis 6-7 fornecem escala nominal ~6.4-3.2 arcsec/pixel. Nenhuma textura nova nesta etapa.
- Sem publicacao /pwa/ no Pi, sem SW registrado, instalacao, backend, Caddy, servicos, rede ou hardware alterados. Validacao fisica no Redmi e HTTPS/gpsd continuam futuros.

---

# Gaia até magnitude 16 e resolução das imagens - 18/11/2026

## Duas camadas diferentes

O catálogo estelar fornece posições, identificações e fotometria. Não fornece fotografias de nebulosas. A imagem dessas regiões vem da camada DSS, em tiles HiPS georreferenciados, desenhados pelo Stellarium.

O pacote DSS atual contém o nível 3, com tiles de 512 pixels: aproximadamente **52 segundos de arco por pixel**, dependendo da projeção. A menção anterior a 26 segundos foi corrigida: esse valor corresponde aproximadamente ao nível 4. Os metadados originais do levantamento descrevem até nível 9, cerca de 0,8 segundo de arco por pixel.

| Nível HiPS | Escala nominal aproximada |
| --- | --- |
| 3, atual | 52 arcsec/pixel |
| 4 | 26 arcsec/pixel |
| 5 | 13 arcsec/pixel |
| 6 | 6,4 arcsec/pixel |
| 7 | 3,2 arcsec/pixel |
| 8 | 1,6 arcsec/pixel |
| 9 | 0,8 arcsec/pixel |

Cada nível duplica o detalhe linear e quadruplica o número de tiles para a mesma cobertura. O volume em bytes depende também da compressão. Para melhorar a resolução precisamos baixar os níveis superiores, ajustar o manifesto/cobertura offline e medir fluidez no celular. Cobertura geral leve e pacotes detalhados das regiões de interesse evitam baixar todo o céu na resolução máxima. Aumentar CSS, canvas ou interpolação não recupera detalhes ausentes da textura.

Nenhum nível DSS adicional foi baixado nesta etapa: o pedido de implementação foi ampliar as estrelas até magnitude 16.

## Catálogo Gaia local

- Fonte: levantamento Gaia disponibilizado pelo Stellarium, `https://stellarium.sfo2.cdn.digitaloceanspaces.com/surveys/gaia/v1/`. Properties originais e agradecimentos ESA/Gaia/DPAC preservados.
- Recorte: **Gaia G <= 16**, não promessa de V <= 16. G e V são bandas distintas. O motor usa a coluna V quando disponível; na sua ausência usa G. A indicação da interface descreve essa diferença.
- EPH v3 processado com biblioteca padrão Python: preserva IDs inteiros de 64 bits, posições, paralaxe e movimentos próprios das linhas mantidas. Não inventa estrelas nem duplica o catálogo em uma camada de pontos da PWA.
- A hierarquia é percorrida dos tiles de nível 3 até os níveis necessários em cada região, incluindo a borda G=16. Os nós originais agrupam fontes mais brilhantes no pai; filhos são mais fracos. Ramos além do limite são encerrados com children_mask explícito; o manifesto registra todos os tiles e a cobertura dos filhos necessários.
- Carga nativa adicional com chave `gaia`, preservando a base brilhante já existente. O motor evita sobreposição com a base até 12. Somente tiles visíveis são carregados, por HTTP local sob `/pwa/`. A profundidade visual continua condicionada por zoom e adaptação de brilho.
- Visual informa se o pacote Gaia G <= 16 está disponível. O recorte é aplicado aos dados G do pacote, preservando a adaptação visual nativa e o brilho do DSS. Não aplicar um limite global que também ocultaria objetos de céu profundo.
- Somente um pacote completo e verificado ganha `READY.json`. Se o marcador não existir ou for inválido, não adicionar a fonte Gaia: manter a base até 12 e informar a limitação no painel Visual. Não consultar internet como fallback.

## Armazenamento e reprodução

Os tiles são dados locais volumosos. O GitHub versiona o gerador, metadados, manifesto de tamanhos/SHA-256 e testes, sem incorporar os binários Gaia ao histórico Git. O pacote básico anterior permanece versionado.

Decisão do usuário nesta etapa: o pacote completo fica **somente no Pi**. A cópia Windows mantém a base até 12; arquivos parciais produzidos antes dessa decisão foram preservados e não devem ser tratados como pacote completo. Não continuar o download ou copiar o conjunto completo para o Windows sem nova orientação.

Para reproduzir o pacote num checkout novo, durante preparação com internet:

```text
python tools/build-gaia16.py --cache <pasta-local-de-cache>
python tests/verify-gaia16.py
```

O gerador não é executado pela PWA, não instala pacotes e não deve ser confundido com instalador do sistema. Reutiliza o cache original, limita o volume de download e só marca o conjunto pronto ao terminar. Para levar o conjunto ao campo, copiar também o diretório completo `frontend/vendor/stellarium/skydata/gaia16/`, incluindo o marcador, antes de desconectar da internet. O teste de integridade deve passar no destino.

O service worker continua sem registro automático. Os dados Gaia opcionais não entram no precache: continuam acessíveis offline em relação à internet quando servidos localmente pelo Windows ou, futuramente, pelo Pi. Isso não promete abrir o catálogo sem qualquer servidor nem uma instalação PWA autônoma.

## Guiagem futura

O catálogo pode apoiar identificação de campos, planejamento e futuras rotinas astrométricas. Guiagem propriamente dita precisa das imagens da câmera guia ou câmera compatível, detecção e acompanhamento de estrelas, calibração dos eixos e envio controlado de correções à montagem. A magnitude limite do mapa não garante detectar uma estrela dessa magnitude no equipamento: exposição, abertura, sensor, banda e condições do céu importam.

Nada disso foi conectado nesta etapa. MockBridge permanece exclusivo; sem INDI, Ekos, KStars, gpsd, captura, scripts de hardware, serviços, Caddy ou rede modificados.
