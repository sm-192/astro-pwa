# Reprodução do estado do Pi — 29/11/2026

## Fontes conferidas

`desenvolvimento` contém frontend, ponte `integration/`, testes e receitas.
Na auditoria desta entrega, o Pi estava sem mudanças/untracked não versionados
e todas as branches remotas auditadas eram ancestrais de `desenvolvimento`.
Estes arquivos instalados conferiam byte a byte com o repositório:

| Fonte versionada | Destino no Pi atual |
| --- | --- |
| `deploy/caddy-pwa.conf` | `/etc/caddy/astro-pwa.conf` |
| `deploy/astro-pwa-readonly-api.service` | FragmentPath da unidade de usuário homônima |
| `deploy/astro-pwa-telemetry.service` | FragmentPath da unidade de usuário homônima |

`tools/audit-deployment.py` repete a comparação sem escrever nada. A ponte tem
nome histórico readonly-api, mas também controla câmera/montagem sob guardas.

## Partes locais e lacunas do instalador

1. **Base/dependências:** Astroberry/KStars/INDI, D-Bus de usuário, Caddy, gpsd,
   solver e módulos Python. O auditor indica presença; ainda falta fechar versões
   suportadas e validar instalação completa em um Pi limpo.
2. **Serviços:** units PWA versionadas, adaptando usuário/caminho. KStars/Xvfb e
   serviços originais são pré-requisitos existentes; não substituí-los pelo
   instalador legado. Conferir inicialização de usuário/linger na imagem alvo.
3. **Caddy:** incorporar só `/pwa/`, validar candidato e preservar `/`, `/api*` e
   `/websockify*`. Adaptar o caminho do usuário no fragmento.
4. **Ekos:** criar pelo editor nativo, sem SQL no banco ativo, perfil remoto
   `localhost:7624`, Auto Connect/Web Manager desligados. Câmera: driver real e
   trem somente câmera. Montagem/GPS atual: LX200 OnStep e GPSD; a versão local
   exige declarar CCD mesmo sem câmera presente. A PWA ainda não inicializa esse
   perfil integralmente. Revisar persistência de foco/rotador antes de usá-los.
5. **Bluetooth:** pareamento próprio e porta RFCOMM SPP quando aplicável. A sessão
   atual usou `/dev/rfcomm0`, canal1; não há unidade própria rfcomm.service ou
   rfcomm-bind.service implantada. Persistência após reboot ainda precisa teste.
   Não distribuir MAC, PIN ou chaves de outro Pi.
6. **GPS:** Pi5 atual usa `/dev/ttyAMA0`, UART0 habilitada, gpsd `-n`. GPIO14/15
   são TX/RX nos físicos8/10; `/dev/serial0` pode apontar outra UART no Pi5. Não
   aplicar cegamente a outro modelo. Recepção/fix3D e PWA validados em29/11/2026.
   Marcador `run/gps-monitor.enabled` criado somente neste Pi após autorização;
   não vai ao Git nem deve ser copiado como autorização para outro equipamento.
7. **Dados:** Gaia16 e DSS detalhado ficam fora do clone; receitas em
   `tools/build-gaia16.py`, `tools/build-dss-regions.py`,
   `tools/download-offline-sky-packs.py` e docs de catálogo/DSS. Preparação requer
   fontes/armazenamento e possivelmente internet; o uso depois é local.
8. **Índices:** receita `tools/fetch-polar-indexes.py`, escopo de campo amplo em
   `docs/ALINHAMENTO-POLAR.md`. Não presumir suporte a toda distância focal.
9. **Validação:** primeiro sem equipamentos, depois etapas presenciais de câmera,
   montagem/GPS/alinhamento. Instalar nunca deve capturar, mover, habilitar
   tracking, restaurar fila ou autorizar hardware automaticamente.

`install.sh` e `uninstall.sh` são legados e **não reproduzem esta arquitetura**.
Não executá-los. Próxima etapa de distribuição: instalador idempotente com dry-run,
pré-requisitos/versões, backup/reversão e download verificável dos dados, testado
em imagem separada do Pi em uso. Essa validação ainda não ocorreu.

Tailscale será opcional para manutenção pela internet, separado da operação
offline da PWA no AP; não é pré-requisito do controle local.

## Hora offline por GNSS
Em01/12 foi aplicado o perfil versionado `chrony-gps.conf` ao Chrony existente: SHM0gpsd como unica fonteajustavel, NTPnoselect apenascomparacao, semfontesDHCP. Ler [procedimento e validacao](../docs/GPS-HORA-SISTEMA.md). Ooffsetserial eespecificodestehardware e exigerecalibracao emoutroPi/receptor. Clonar nao altera automaticamente /etc/chrony/chrony.conf, naoconcedeCAP_SYS_TIME e naoconfiguraUART/gpsd. Nao iniciarsegundodaemonhora nemhabilitarPPSsemhardware.

PPS opcional Pi5: `pps-gpio18-boot.txt` em [all], helper `gps-pps-config.py` em /usr/local/lib/astroberry, drop-in `chrony-pps.conf` em /etc/systemd/system/chrony.service.d/astroberry-pps.conf e Chronyconfig atualizado. Sem pacotes novos; requer overlay/kernel pps-rp1 disponivel. ConferirGPIO18livre e nivel3.3V; nao habilitar echo. Geracao em /run omite refclock se dispositivo nao existe/ambiguo, preservandoUART. Ver docs/GPS-HORA-SISTEMA.md.
