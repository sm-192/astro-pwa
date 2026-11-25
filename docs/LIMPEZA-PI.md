# Limpeza do projeto no Pi — 25/11/2026

O usuário autorizou remover backups e dados desnecessários do projeto no Pi.
Foram apagados 56.038 arquivos redundantes: 91,36 MiB de arquivos de backups
recuperáveis do Git publicado e 2.103,06 MiB de staging idênticos aos dados
publicados. Total lógico 2.194,41 MiB; aumento medido de espaço livre 2,25 GiB
(inclui blocos/metadados). Disco passou a aproximadamente 40 GiB disponíveis.

Os backups passaram de 273 para 176 MiB. Preservados os três conjuntos mais
recentes integralmente, o arquivo histórico único dos backups Windows,
configurações/dados únicos e qualquer conteúdo sem equivalência comprovada.
Não foram apagados capturas, dados publicados, índices astrométricos, fontes,
receitas, resultados de testes ou caches de origem sem cópia equivalente.

Para cada arquivo de staging removido, foi comparado SHA-256 com seu destino
publicado. Dados ativos continuam em `frontend/vendor/stellarium/skydata/`.
Foram limpas apenas cópias geradas em `~/astro-catalog-build-20261118/frontend/`
e os tiles Norder4–7 em `~/astro-dss-build-20261120/`. Manifestos e fontes
dessas pastas permanecem, assim como o cache original do catálogo.

Para cada backup removido, o conteúdo completo foi comparado com um blob Git
alcançável pelo HEAD já enviado ao GitHub. Uma auditoria posterior confirmou
zero exceções. O relatório privado registra caminho anterior, hash, tamanho
e blob para recuperação pelo Git; não depende da versão atual daquele arquivo.

Relatório no Pi: `run/maintenance/cleanup-20261125-025710.json`. Não é publicado
pelo servidor nem versionado. Em cada entrada, `gitBlob` identifica o conteúdo
recuperável com `git cat-file blob`; `liveCopy` identifica a cópia publicada.
Restaurar sempre em destino revisado, sem sobrescrever arquivos atuais.

Receita: `tools/prune-project-storage.py`, **somente auditoria por padrão**;
`--apply` autoriza as exclusões verificadas. A ferramenta confere HEAD remoto,
preserva os três backups mais recentes, não segue symlinks e apaga somente
arquivos regulares individualmente, sem exclusão recursiva de diretórios.
Não criar agendamento automático de limpeza.
