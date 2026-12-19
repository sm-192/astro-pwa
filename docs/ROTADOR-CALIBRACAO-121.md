# Rotacionador: configuração escolhida de 121 dentes

Em 19/12/2026, o usuário escolheu usar 121 dentes na polia de saída.
Motor informado: 200 passos por volta; polia motora: 16 dentes;
microsteps configurados: 32.

```text
passos/grau = 200 × 32 × (121 / 16) / 360
             = 134,444444444…
```

Preparado no arquivo local de configuração da OnStepX guardado temporariamente
no projeto Power_Module_Astroberry:

```cpp
#define AXIS3_STEPS_PER_DEGREE 134.444444
```

Somente esse valor foi alterado; microsteps, corrente, limites e os outros eixos
foram preservados. A configuração completa pode conter dados privados e não foi
incluída no Git. Backup privado no Pi, com SHA256 conferido:
`backups/rotator-121-20261219-030226/config.h`.

**Não foi compilado nem gravado firmware nesta etapa.** O controlador ainda usa
o valor anterior até receber firmware atualizado ou configuração compatível.
Clonar este repositório não modifica automaticamente a OnStep.

Antes de gravar, usar este arquivo no projeto OnStepX correto, verificar se as
configurações persistentes prevalecem sobre o Config.h e preservar a configuração
atual. Não enviar esse arquivo ao build Arduino do Power Control.
Após atualizar, conferir a resolução anunciada (aproximadamente 0,007438° por
passo) e validar direção/ângulo fisicamente, com autorização antes de cada teste.
A contagem de 121 dentes e a transmissão continuam sujeitas à calibração medida.
