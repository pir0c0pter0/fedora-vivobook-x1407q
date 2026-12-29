# Retomada — Yoga Slim 7 14Q8Y11 / X2 Plus

Atualizado em **29/12/2026**. Comece pelo [R5 instalado no SSD](docs/R5.md), pelo [estado atual](docs/ESTADO-ATUAL.md) e pelos [fontes do kernel e da GPU](install/kernel-r5/README.md).

## Próxima verificação

1. A instalação normal usa `7.4.0-yoga-omarchy-r5` na entrada `current`. O R5 passou pelo `try` antes da promoção. A entrada `good`, o conjunto `pre-r5` e o snapshot anterior ficaram preservados. A ISO [live de 18/11](iso/LIVE.md) permanece no RC1.
2. Comparar a luz do botão com a tampa aberta e fechada após o desligamento. Nos [três registros do R5](docs/R5.md#desligamento-tampa-e-bateria), a última leitura ainda indicava tampa aberta. Para refinar a estimativa de consumo, rearmar a coleta temporária e repetir o teste por 8 a 12 horas só na bateria.
3. Revisar a escala da GPU em `/run/yoga-gpu-scale.json` antes de reiniciar. O governador automático foi validado de 310 a 915 MHz. Ainda faltam Vulkan e ensaio prolongado.
4. Repetir áudio audível, captura, reabertura RGB/IR e transferências USB nas duas orientações. Investigar a retomada em ensaio separado. As sugestões da [issue 14](https://github.com/pir0c0pter0/fedora-vivobook-x1407q/issues/14) vieram de outra instalação.
5. Preservar os dados de firmware, logs, perfis de cor e capturas em `local/` fora do Git. Os testes desta revisão usaram CPUs 0–2 com até três tarefas, sem atualização de BIOS ou firmware.

## Pendências dos ensaios de NPU de 17/11

- **NPU:** três ensaios de 100 inferências Abs passaram no HTP V81, com
  resultados conferidos e nenhum Node CPU nos perfis. QAIRT 2.48.40/QNN 2.4
  precisou de override de SoC 662 apenas no processo; o aparelho continua
  identificado como Kalambo 729. Isso não comprova suporte nativo.
- **Bloqueio:** nova sessão falha com `0x8000054f/AEE_EQURTBADASID`, também
  no reprodutor FastRPC sem QNN. A NPU permanece desabilitada no boot normal,
  sem serviço automático. A causa interna ainda não foi identificada.
- **Retomar:** investigar criação/destruição do user PD usando
  [fastrpc-open-close.c](install/npu/fastrpc-open-close.c) e a
  [matriz de ensaios](install/npu/README.md). Não repetir as variantes
  rejeitadas nem retirar `dma-coherent`: houve erros de memória no kernel.
  Validar reaberturas, usuário comum e novo boot antes de promover.
- **Base de novembro:** USB3 à direita em 5 Gbit/s e à esquerda em 10 Gbit/s;
  câmeras RGB/IR; alto-falantes e microfones; Adreno X2-45 limitada a
  310 MHz. Gen2 na direita, USB4/DP alt-mode e suspensão seguem pendentes.
- **Evidências:** `local/physical-2026-11-17/npu-inference/`, incluindo
  `current-restored.txt`. Backup remoto: `/root/npu-20261117/`.
  Os 26 testes locais do startup passaram novamente.
- **Registro de novembro:** instalar `libatomic` invalidou a transação
  offline do DNF; será necessário reagendá-la no aplicativo de atualizações.

As etapas anteriores estão em [WORKFLOW.md](WORKFLOW.md). Não retomar
pelos testes ACPI/ISO históricos; firmware, binários e logs privados
permanecem fora do Git.
