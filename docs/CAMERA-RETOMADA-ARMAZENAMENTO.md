# Sessão registrada e espaço no Pi — 26/11/2026

Preparação independente da montagem/GPS. Esta etapa não reinicia o Pi nem testa movimentos ou capturas reais.

## Referência persistente

Novos lotes gravam uma referência privada em `~/Astroberry-Capturas/.astroberry-session.json`. É um JSON pequeno, validado e limitado a64KiB, escrito por arquivo temporário exclusivo, fsync e substituição atômica. A referência não aparece na navegação/ZIP das capturas. Arquivos e configurações anteriores não são apagados.

Há três estágios: prepared antes de carregar a fila, started após o Ekos devolver o trem óptico e cleared após a limpeza explícita da fila própria. O registro guarda os parâmetros necessários, a referência do processo e a preferência temporária de Force BULB que pode precisar de restauração. Habilitação, CSRF e permissão para disparar não são restaurados.

Abrir a interface ou consultar o estado só lê essa referência: não escreve histórico, carrega fila, reconecta equipamentos, dispara ou retoma. Ela passa a existir para os novos lotes; não é inferida automaticamente dos testes antigos.

## Recuperação explícita

Se somente a ponte da PWA reiniciar, o painel pode oferecer Recuperar sessão registrada. O POST isolado `/pwa/bridge/camera/recover` exige origem/CSRF/idempotência e o identificador apresentado. Antes de reassociar a fila:

- Mesmo boot do Pi, mesma instância do D-Bus e mesmo proprietário único do KStars.
- Mesma câmera real e trem óptico correspondente no banco nativo, por consulta somente leitura; consulta de widget sem inicialização.
- Uma única tarefa, com quantidade, duração, tipo e formato de nome correspondentes ao registro.

A recuperação apenas observa a fila já existente; não chama load/start/resume/connect. Se o Ekos já estava capturando independentemente da ponte, continuará por conta dele. O controle permanece desabilitado até o usuário clicar em Habilitar esta câmera; então é possível pausar/interromper a fila conferida. Retomada de uma fila pausada também exige ação explícita e espaço disponível.

Os novos nomes recebem o identificador do lote após tipo, alvo e data, por exemplo `light-m42-26112026-220000-a1b2c3-0001_1.cr2`. Isso distingue sessões iguais da mesma noite e permite detectar outra fila pelo formato de nome. Os diretórios por alvo/data/tipo/lote são preservados. Não editar a fila simultaneamente no Ekos; a API desta versão não exporta todos os parâmetros internos para comparação integral, como diretório e ISO.

Após reboot do Pi, reinício da sessão D-Bus ou troca do KStars, o registro é somente histórico. Nada é iniciado ou retomado automaticamente. Os arquivos permanecem acessíveis pelo navegador de capturas. Referências incompletas, corrompidas, symlinks, outro trem ou outra fila não são adotados. Se uma falha interromper a gravação depois de disparar mas antes de confirmar o registro, conferir o Ekos: não repetir o disparo. prepared não permite recuperação de controle.

Isso não recupera automaticamente todas as operações após queda de energia: GoTo/solver/polar em andamento continuam fora desta recuperação, e Live View anterior sem receptor próprio precisa ser conferido no Ekos. Não reiniciar a ponte como teste durante qualquer operação real.

## Armazenamento

O painel mostra espaço livre do sistema de arquivos de captura. Iniciar ou retomar uma sequência consulta novamente o Pi e exige pelo menos256MiB livres. Se não for possível consultar, a operação é recusada. O teste ocorre antes de carregar a fila ou disparar; pausa/interrupção continuam disponíveis com pouco espaço.

Essa é uma reserva mínima, **não uma reserva física de blocos nem garantia de que o lote inteiro caberá**. Outros programas podem consumir espaço durante a sessão, e tamanhos variam por câmera/formato. A PWA não apaga capturas/backups nem faz limpeza automática. Falhas ao gravar a referência impedem despacho novo; uma resposta incerta depois de um disparo não causa repetição automática.

## Verificação

- `verify-camera-recovery.py`: nova instância do controlador sem adotar/habilitar, mudança de boot, mudança de D-Bus/KStars, trem inválido, duração/prefixo divergentes, rearmar explícito, restaurar Force BULB, registro corrompido/symlink, disco baixo, falha atômica antes da fila e falha depois do despacho sem duplicar captura.
- HTTP: origem/CSRF obrigatórios para recover, sem RPC genérico.
- Edge mobile com todos os comandos interceptados: recuperar não habilita, sessão histórica, pouco espaço bloqueia início/retomada e mantém interrupção, vídeo e controles anteriores preservados.
- Regressões de câmera/presets, preview/polar, captura/solver, GoTo/guardas de montagem, Live View, arquivos e assets. Nenhum hardware executado nesses testes.
- Verificação nativa somente leitura confirmou identidade do D-Bus, boot disponível e trem Primary correspondente à câmera. Não equivale a testar reboot real ou recuperar uma exposição física em andamento.

Backup conferido: `backups/camera-recovery-storage-20261127-010112` (UTC;26/11 no fuso do usuário), incluindo fontes/testes/notas locais. Apenas a ponte própria pode ser recarregada após confirmar tudo ocioso. Caddy, rede, firewall, drivers, pacotes, serviços originais, install.sh e service worker preservados.
