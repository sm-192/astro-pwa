# Estado atual da implantacao

Este documento abaixo registra a publicacao ESTATICA inicial de18/11. Desde entao
ha ponte Ekos/INDI real em /pwa/bridge/ e units proprias. Para reproduzir o estado
atual, consultar [REPRODUCAO.md](REPRODUCAO.md) e o README principal.
Nao executar o install.sh legado. Todos os commits devem ir para desenvolvimento.

---

# Acesso direto pelo Raspberry Pi - 18/11/2026

A publicacao estatica esta ativa em /pwa/, pelo Caddy existente, sem backend da PWA e sem Windows.

- Endereco preferido nos dois modos: http://astroberry.local/pwa/ (quando o celular resolve mDNS).
- STA atual: http://192.168.18.18/pwa/ . O IP pode mudar por DHCP.
- AP: conectar o celular ao hotspot original do Pi e usar o mesmo hostname ou o IP/gateway dessa rede seguido de /pwa/. Perfil Hotspot existente: modo AP, autoconnect=yes, prioridade -900, IPv4 shared sem endereco fixado. Historicamente o endereco foi 10.42.0.1; confirmar o gateway no celular quando ativar o AP.
- Caddy escuta em todas as interfaces nas portas 80/443. Testes com Host 192.168.18.18, 10.42.0.1 e astroberry.local passaram. A rede STA em uso nao foi trocada: teste fisico do hotspot ainda pendente.

## Mudanca aplicada

- Backup verificado: backups/publicacao-pi-20261119-021956.
- Alterado somente o drop-in do projeto /etc/caddy/astro-pwa.conf; copia versionada em deploy/caddy-pwa.conf. /etc/caddy/Caddyfile e Caddyfile.astroberry preservados byte a byte.
- Removidas do drop-in antigo as rotas globais /api/*, /ws e /healthz para o backend parado :8765. A rota original /api* para INDI :8624 voltou de HTTP502 a HTTP200. Manager / e VNC /websockify* mantidos.
- /pwa redireciona para /pwa/. /pwa/* serve apenas ~/astro-pwa/frontend. Sem SPA fallback para arquivos ausentes, listagem de diretorios ou exposicao de dotfiles/scripts. JS/CSS revalidam cache em vez de permanecerem imutaveis por um ano.
- Candidato validado como usuario caddy antes de aplicar. Recarga graciosa do Caddy, mesmo PID; sem reiniciar INDI/KStars/Ekos/Manager ou alterar rede/firewall.
- Caddy ja estava enabled: configuracao persistente apos reinicio do Pi. Nenhum novo servico foi criado e install.sh nao foi executado.

## Dados e limites

- Gaia completo G<=16 e DSS locais disponiveis pela rota. Operacao nao depende de internet. Equipamentos continuam exclusivamente MockBridge, SIMULACAO visivel.
- Service worker continua sem registro automatico. Header Service-Worker-Allowed limita o script preparado a /pwa/. Nenhuma instalacao automatica no Android.
- Giroscopio requer HTTPS confiavel no celular. O servidor ja possui TLS interno do Astroberry; confiar na CA no aparelho e uma etapa do dispositivo, nao algo contornado com flags inseguras.
- Perfis de equipamentos ainda sao locais ao navegador e origem. Preferir manter o mesmo hostname/protocolo em STA e AP; mudar IP ou HTTP/HTTPS pode abrir armazenamento separado. Usuario confirmou usar apenas perfil padrao, sem migracao pendente.
- Previa temporaria Windows encerrada; arquivos e backups Windows preservados. Proximos trabalhos e validacoes devem priorizar o Pi, sem novos downloads volumosos no Windows.

## Verificacao

python3 tests/verify-published-static.py valida assets servidos, fontes, WASM, amostras Gaia por hash, cache, ausencia de fallback HTML e escopo do script SW. E teste somente leitura de arquivos/HTTP, sem comandos de equipamentos.

Antes de novas alteracoes: ler AGENTS/contexto, fazer backup datado apenas dos arquivos afetados. Catalogos binarios imutaveis nao precisam ser duplicados para editar codigo ou documentos; preservar conjunto e manifestos.
