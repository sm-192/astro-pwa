# Montagem via Bluetooth

Requisito informado pelo usuário em 23/11/2026: a montagem OnStepX se conecta
por Bluetooth. O usuário está longe dos equipamentos; pareamento e testes
presenciais ficam para uma etapa posterior.

## Estrutura prevista

O celular continua conectado à PWA pela rede STA/AP do Pi. A ligação com
a montagem será responsabilidade do **Pi e do driver INDI usado pelo Ekos**.
A PWA consulta/controla o Ekos por uma integração própria; não usa Bluetooth
do navegador nem abre outra ligação concorrente diretamente à montagem.

Antes de configurar, confirmar no equipamento se o transporte é Bluetooth
clássico serial ou BLE. Não inferir pelo nome OnStepX. Se houver serial
clássico compatível, verificar o endpoint serial e sua configuração no driver.
Se for BLE, confirmar serviços/protocolo e compatibilidade real antes de
escolher uma ponte. Não inventar MAC, canal, PIN, porta serial ou baud rate.
O rotador deve ser associado ao driver/dispositivo efetivamente disponível,
sem presumir que requer outra conexão Bluetooth.

## Implementado agora

Em **Ajustes → Equipamentos**, o perfil ganhou:

- Transporte da montagem: não definido, Bluetooth, USB/serial ou rede.
- Para Bluetooth: tipo a confirmar, clássico/serial ou BLE.

O perfil de exemplo novo registra Bluetooth com tipo a confirmar. Perfis
antigos sem esses campos continuam válidos e são apresentados como
transporte não definido, sem sobrescrever o armazenamento automaticamente.
O usuário pode selecionar Bluetooth e salvar o perfil existente. Os campos
são incluídos na exportação/importação JSON; editar não pareia nem conecta.

Nenhuma varredura, pareamento, mudança no adaptador, criação de rfcomm,
configuração do driver ou comando físico foi executado. Não armazenamos PIN
ou endereço de equipamento nesta primeira preparação. Os controles da PWA
continuam exclusivamente simulados.

## Validação futura presencial

Identificar o controlador e o modo Bluetooth; verificar o pareamento com o
Pi e a conexão única pelo driver; confirmar estados e comportamento após
perda/reconexão. Só então testar comandos físicos graduais com o usuário
presente, sem captura ou movimento automático ao reconectar.

Referência de implementação OnStepX, sujeita à configuração do controlador:
[plugins oficiais OnStepX](https://github.com/hjd1964/OnStepX-Plugins/blob/main/README.md).
