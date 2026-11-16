# Marco de versionamento — 16/11/2026

- Usuário autorizou versionar e enviar ao GitHub. Repositório existente sm-192/astro-pwa verificado privado, branch master, histórico anterior preservado.
- Marco: Protótipo v2 — planetário local e captura simulada. Sem publicação da PWA e sem alteração de serviços/hardware.
- Versionar frontend completo, asset demonstrativo local, especificação, contexto, README atualizado, diff preexistente do instalador (sem executá-lo) e testes locais puros. README anterior preservado em docs/README-historico.md.
- Backend legado, testes de equipamento, resultados e backups permanecem intactos e fora deste marco. Backend precisa de revisão específica de dados locais/identificadores antes de versionamento; não foi alterado.
- .gitignore corrigido para /backups/ e para permitir somente a imagem de demonstração explicitamente selecionada. Exclusões não apagam arquivos.
- Previa Windows verificada HTTP 200 em 192.168.18.8:8766/pwa/?v=planetarium. Regra de firewall encontrada pelo nome de exibicao, limitada ao Redmi 192.168.18.16, porta 8766 e Python correto. Nenhuma regra modificada; acesso no celular ainda pendente.
- Próximo passo: validar acesso e gestos no Redmi; integrações reais permanecem fora do escopo.
