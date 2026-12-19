# Repositório e branch única de desenvolvimento

## Autenticação conferida em 19/12/2026

Windows: remoto HTTPS sem credencial embutida, com Git Credential Manager.
Pi: remoto SSH com chave e comando `core.sshCommand` próprio. Preservar esse
comando ao validar acesso; substituí-lo por um SSH genérico pode omitir a chave
configurada. Ambos foram validados com consulta autenticada da branch
`desenvolvimento`, sem expor segredos. Não há regras de reescrita de URL no
clone Windows que introduzam credencial na URL efetiva.

O relato anterior de bloqueio do push por credencial embutida não foi confirmado
pela auditoria. As URLs já estavam adequadas e não precisaram ser alteradas.
Não inserir tokens em remotos, comandos, documentação ou saídas de diagnóstico.

Por determinação do usuário, a partir de 29/11/2026 todos os commits são feitos
em `desenvolvimento`, independentemente do tipo de alteração ou da máquina.
O histórico antigo é preservado; não reescrever commits antigos.

## Proteções locais

Em cada clone, estando em `desenvolvimento`:

```sh
git config --local core.hooksPath .githooks
git config --local remote.origin.push refs/heads/desenvolvimento:refs/heads/desenvolvimento
git config --local push.default simple
git config --local branch.desenvolvimento.pushRemote origin
```

O pre-commit recusa outra branch/HEAD destacado. O pre-push recusa refs de
origem/destino diferentes de `desenvolvimento`. No Linux, os hooks precisam estar
executáveis; o modo executável faz parte do Git. Hooks são uma proteção local,
podem ser contornados e não são ativados automaticamente por `git clone`.
Não substituir hooks preexistentes de outros projetos sem revisão.

O GitHub também deve usar `desenvolvimento` como branch padrão, para um clone
sem `--branch` abrir a versão atual. Isso é configuração do GitHub, não conteúdo
do commit. O comando explícito do README funciona mesmo antes desse ajuste.
Branches históricas podem ser preservadas; não receberão novos commits.

## Alterações fora da árvore de fontes

- Units PWA: atualizar a receita em `deploy/` e validar contra a unidade instalada.
- Caddy: somente fragmento isolado; preservar os arquivos originais.
- Perfis Ekos, UART, Bluetooth: documentar campos/procedimento; não copiar bancos
  pessoais, link keys, endereço da montagem ou configurações Wi-Fi.
- Dados grandes: receitas, manifestos, procedência e hashes; não duplicar tiles,
  capturas ou índices no Git para tornar o clone artificialmente completo.
- `run/`: estado privado/temporário. Nunca ativar autorização de hardware como
  efeito de clonar/instalar.

Clonar o código não reproduz automaticamente SO, dependências, dados grandes ou
acessórios conectados. Pendências em [deploy/REPRODUCAO.md](../deploy/REPRODUCAO.md).
