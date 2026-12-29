# Yoga 83QR • Linux 7.4 final e Adreno X2-45

Fontes e procedimentos para o **Lenovo Yoga Slim 7 14Q8Y11, X2P-42-100 / Kalambo**. A [validação de 29/12/2026](../../docs/R5.md) cobre um aparelho com painel SDC4208. A imagem e os módulos usam Linux 7.4 final. A descrição de hardware parte do DTS do porte Qualcomm de novembro.

A receita gera arquivos em uma pasta de trabalho. A instalação no SSD também depende de initramfs, serviços, configuração do boot e firmware do aparelho. Não execute o instalador do SSD para atualizar um kernel. Ele apaga o disco de destino.

## Kernel e módulos

Use a árvore completa deste repositório. A receita reaproveita [vd55g0.c](../camera/ir/vd55g0.c). Baixe o [arquivo oficial de 7.4](https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.4.tar.xz) e a [assinatura](https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.4.tar.sign). Confira a [chave do kernel.org](https://www.kernel.org/signature.html) antes de verificar a assinatura do tar descompactado.

O ambiente de referência é Fedora 45 ARM64 com Podman, Clang/LLD 23.1.6 e ferramentas de compilação do kernel. No host são necessários Bash, Git, xz, tar, coreutils, taskset e depmod. Para `partial` ou `full`, selecione uma imagem **local** com make, LLVM, Clang, LLD, gcc, binutils, bc, perl, flex, bison, Python 3, openssl-devel, elfutils-libelf-devel e as dependências do Kbuild. O contêiner roda sem rede, com a afinidade nas CPUs 0–2, três tarefas e três threads de ligação.

Com os arquivos em `$HOME/Downloads`, comece na raiz do repositório. O modo `prepare` é suficiente para conferir os patches e os fontes sem executar o contêiner.

```bash
r5="$PWD/ports/lenovo-yoga-slim7-14q8y11/install/kernel-r5"
archive="$HOME/Downloads/linux-7.4.tar.xz"
xz -cd "$archive" | gpg --verify "$HOME/Downloads/linux-7.4.tar.sign" -
work=$(mktemp -d)
(cd "$work" && taskset -c 0-2 "$r5/build.sh" "$archive" prepare)
```

[build.sh](build.sh) verifica o SHA-256 e o campo `EXTRAVERSION`, aplica a lista [series](series) e reconstrói os módulos com [modules.sh](modules.sh), [extmod.map](extmod.map) e [extmod.patch](extmod.patch). O arquivo [extmod.sha256](extmod.sha256) confere os fontes resultantes. O diretório de saída precisa ser novo a cada execução.

Para compilar, exporte `YOGA_TOOLCHAIN` com o nome ou o ID da imagem local. O modo `partial` roda olddefconfig, confere a versão e gera os objetos de versão e de initramfs interno. Para o build completo, use `full` em outra pasta vazia.

```bash
work=$(mktemp -d)
(cd "$work" && taskset -c 0-2 "$r5/build.sh" "$archive" full)
```

Os resultados ficam no diretório de trabalho criado acima.

- `out/arch/arm64/boot/Image` contém a imagem ARM64.
- `out/stage/lib/modules/7.4.0-yoga-omarchy-r5/` recebe módulos da árvore e externos.
- `out/modules.sha256` registra os hashes desse build. O host de compilação padrão é `yoga-r5`. Ferramentas e metadados de Kbuild, inclusive `KBUILD_BUILD_HOST`, podem alterar os hashes em outra máquina.

A recompilação local completa com metadados originais foi comparada ao SSD antes da publicação. A receita pública com a árvore limpa passou pelo modo `partial`. A imagem local do Podman e os binários compilados ficam fora do Git.

## Device Tree

A árvore oficial usada no build do kernel não inclui o `kalambo.dtsi` exigido pela base da placa. Uma opção reproduzida no Yoga usa apenas o DTS já pré-processado do [pacote de fontes da ISO de novembro](https://github.com/pir0c0pter0/fedora-vivobook-x1407q/releases/tag/yoga14q8y11-live-2026.11.18). O kernel daquele pacote era RC1. O procedimento abaixo extrai somente o arquivo de descrição da placa.

São necessários Python 3, libfdt.so.1 e dtc no PATH. A partir da raiz do repositório, use Bash com o pacote em `$HOME/Downloads`.

```bash
set -euo pipefail
r5="$PWD/ports/lenovo-yoga-slim7-14q8y11/install/kernel-r5"
src="$HOME/Downloads/Yoga-14Q8Y11-Linux-7.4.0-rc1-sources.tar.xz"
sum=5c462912523abdac2ba1970aa065212c1ef0628c58d447791e734d2dc612d094
echo "$sum  $src" | sha256sum -c -
dt=$(mktemp -d)
tar -xJOf "$src" yoga/yoga-14q8y11.dts >"$dt/base.dts"
dtc -q -I dts -O dtb -b 0 -o "$dt/base.dtb" "$dt/base.dts"
python3 "$r5/profiles.py" "$dt/base.dtb" "$dt/profiles"
```

A base também foi reconstruída com [yoga-audio-mic-test.dts](../audio/yoga-audio-mic-test.dts), os includes em `dts/` e `dts/fragments/` do porte e a árvore Qualcomm `6a876df4686788cd39128b62d7fcbff62f39278f`. Ambos os caminhos produziram o mesmo DTB de entrada.

[profiles.py](profiles.py) rejeita outras bases. Remove `wakeup-event-action` da tampa, mantém `wakeup-source`, aplica a máscara 0x1f e remove ACD em 760, 820 e 915 MHz. Compara o DTS ordenado antes e depois das mudanças e confere os hashes dos DTBs. Grava em uma pasta nova. O perfil de 310 MHz tem apenas um ponto e foi o primeiro ensaio. O perfil de 915 MHz tem seis pontos. Usar um DTB de outro SoC ou trocar apenas a tabela de GPU invalida as verificações da placa.

## Integração já testada no SSD

A base [Mesa e serviço inicial](../mesa-x2-45/README.md) continua necessária. O serviço inicial aplica 310 MHz após o bind. No R5, o DTB de seis níveis foi testado em entrada separada com cópias anteriores preservadas. Após validação, os seguintes componentes foram usados no boot normal.

| Fonte | Destino ou ativação no R5 |
| --- | --- |
| [scale.py](gpu/scale.py) e [bench.py](gpu/bench.py) | `/usr/local/libexec/yoga-scale/`, sob controle do administrador |
| [yoga-gpu-scale.service](gpu/yoga-gpu-scale.service) | `/etc/systemd/system/`, após `yoga-gpu.service` |
| Argumentos adicionais do kernel | `yoga.gpu.scale=915 systemd.wants=yoga-gpu-scale.service` |
| Medições do boot atual | `/run/yoga-gpu-scale.json` e `journalctl -b -u yoga-gpu-scale.service` |

O serviço verifica modelo, SoC, kernel, GPU, tabela de frequências e sensores. A renderização roda sem privilégios. Uma divergência de frequência ou de pixel em ponto superior mantém o último aprovado. Uma falha na execução tenta restaurar 310 MHz. Os limites de temperatura do kernel continuam ativos. A validação em software depende de o hardware continuar respondendo.

## Testes sem acionar o hardware

Na pasta `install/kernel-r5`, os testes de GPU usam um sistema de arquivos simulado e um renderizador substituto. Os testes de energia usam arquivos temporários. Não iniciam serviços nem desligam o notebook.

```bash
taskset -c 0-2 python3 -B -m unittest discover -s gpu
taskset -c 0-2 python3 -B -m unittest discover -s energy
```

[energy.py](energy/energy.py) registra a bateria e o contador do PMIC. [probe.py](energy/probe.py) amostra a tampa, as esperas de rede e os contadores de suspensão. A versão publicada identifica um único interruptor SW_LID em gpio-keys. A coleta local usou o dispositivo conferido em cada boot. Os vínculos temporários do systemd e os registros privados ficaram no aparelho.
