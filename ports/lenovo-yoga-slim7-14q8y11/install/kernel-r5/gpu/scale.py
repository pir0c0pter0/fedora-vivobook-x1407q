#!/usr/bin/python3
"""Qualify Adreno X2-45 OPPs after the Yoga 83QR's 310 MHz GPU startup test."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

MHZ = 1_000_000
STEPS = (310, 410, 572, 760, 820, 915)
DF = Path('/sys/class/devfreq/3d00000.gpu')
DT = Path('/proc/device-tree/soc@0/gpu@3d00000/opp-table')
THERMAL = Path('/sys/class/thermal')
REPORT = Path('/run/yoga-gpu-scale.json')
BENCH = Path(__file__).resolve().with_name('bench.py')
LIMIT = 75_000  # Limite conservador apenas para a qualificação curta.
ERR = re.compile(r'missing support for speed-bin|GPU fault|GPU hang|GPU lockup|'
                 r'(?:adreno|3d00000|3da0000|msm_gpu|gmu).*?(?:fault|hung|hangcheck|timed? ?out|failed to set|reset failed)',re.I)


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def read(path):
    return path.read_text().strip()


def write_limit(name, mhz):
    require(mhz in STEPS, 'Frequência fora do perfil')
    (DF/name).write_text(f'{mhz * MHZ}\n')


def release(cap):
    # Zero remove o pedido mínimo de teste. O governador e a proteção térmica continuam ativos.
    try:
        (DF/'min_freq').write_text('0\n')
    finally:
        write_limit('max_freq', cap)


def platform_check():
    require(os.uname().release == '7.4.0-yoga-omarchy-r5', 'Kernel inesperado')
    require(read(Path('/sys/class/dmi/id/product_name')) == '83QR', 'Modelo inesperado')
    require(read(Path('/sys/devices/soc0/soc_id')) == '729', 'SoC inesperado')
    require((DT.parent/'compatible').read_bytes().split(b'\0')[0] == b'qcom,adreno-44060000',
            'GPU inesperada')
    require(read(DF/'governor') == 'simple_ondemand', 'Governador inesperado')


def table_check(steps):
    require(sorted(map(int,read(DF/'available_frequencies').split())) ==
            [m*MHZ for m in steps], 'Tabela do driver inesperada')
    require({d.name for d in DT.glob('opp-*')} == {f'opp-{m*MHZ}' for m in steps},
            'Tabela do DT inesperada')
    for m in steps:
        node = DT/f'opp-{m*MHZ}'
        require(int.from_bytes((node/'opp-hz').read_bytes(),'big') == m*MHZ and
                int.from_bytes((node/'opp-supported-hw').read_bytes(),'big') == 31,
                f'OPP inválido em {m}')
        if m >= 760:
            require(not (node/'qcom,opp-acd-level').exists(), 'Correção ACD ausente')
    require(int(read(DF/'max_freq')) == 310*MHZ, 'Teste precisa iniciar a 310 MHz')


def thermal_paths(count):
    zones = [z for z in THERMAL.glob('thermal_zone*') if read(z/'type').startswith('gpu')]
    coolers = [d for d in THERMAL.glob('cooling_device*') if read(d/'type')=='devfreq-3d00000.gpu']
    require(zones and len(coolers)==1 and int(read(coolers[0]/'max_state')) == count-1,
            'Controle térmico da GPU indisponível')
    return zones, coolers[0]


def temperature(paths):
    zones, cooling = paths
    temps = [int(read(z/'temp')) for z in zones]
    require(min(temps)>0 and max(temps)<LIMIT and read(cooling/'cur_state')=='0',
            f'Temperatura ou restrição térmica ({max(temps)/1000} °C)')
    return max(temps)/1000


def gpu_check():
    log = subprocess.check_output(['/usr/bin/journalctl','-b','-k','-p','err','-o','cat',
                                   '--no-pager','-q'],text=True,timeout=3)
    for line in log.splitlines():
        require(not ERR.search(line), line[:240])


def render():
    nodes = list((DF/'device/drm').glob('renderD*'))
    require(len(nodes)==1, 'Render node ausente ou ambíguo')
    cmd = ['/usr/local/bin/mesa-x2-45-env','/usr/bin/python3','-I',str(BENCH),
           '/dev/dri/'+nodes[0].name,'1920','1200']
    opts = dict(user='nobody',group='render',extra_groups=[]) if os.geteuid()==0 else {}
    result = subprocess.run(cmd,env={'PATH':'/usr/bin:/bin','HOME':'/nonexistent',
                                   'MESA_SHADER_CACHE_DISABLE':'true'},
                            cwd='/',capture_output=True,text=True,timeout=5,**opts)
    require(not result.returncode, (result.stdout+result.stderr)[-500:])
    return json.loads(result.stdout.splitlines()[-1])


def qualified(mhz, measurement):
    return (abs(measurement['measured_mhz'] - mhz) <= mhz * .10 and
            measurement['pixel'] == [0,255,122,255] and measurement['active_ms'] >= 1)


def run(baseline=False):
    steps = STEPS[:1] if baseline else STEPS
    table_check(steps)
    paths = thermal_paths(len(steps))
    gpu_check()
    best, ceiling = 310, 310
    samples = []
    try:
        for m in steps:
            temperature(paths)
            if not baseline:
                write_limit('max_freq',m)
                write_limit('min_freq',m)
                time.sleep(.12)
            require(int(read(DF/'max_freq')) == m*MHZ, 'Máximo indisponível')
            result = render()
            result.update(requested_mhz=m, gpu_c=temperature(paths))
            gpu_check()
            samples.append(result)
            print(json.dumps(result), flush=True)
            if not qualified(m, result):
                require(m!=310, 'A referência falhou')
                print(f'Frequência ou imagem divergente em {m} MHz. Retorno a {best} MHz.',flush=True)
                break
            best = m
        ceiling = best
    finally:
        if not baseline:
            release(ceiling)
    if not baseline:
        require(int(read(DF/'max_freq')) == ceiling*MHZ, 'Falha ao confirmar teto')
        report = {'boot':read(Path('/proc/sys/kernel/random/boot_id')),
                  'max_mhz':ceiling,'governor':read(DF/'governor'),'samples':samples}
        REPORT.write_text(json.dumps(report,indent=2)+'\n')
        print(f'Teto dinâmico de {ceiling} MHz, governador simple_ondemand',flush=True)


if __name__ == '__main__':
    require(sys.argv[1:] in (['--baseline'],['--reset'],['--scale']), 'Opção inválida')
    platform_check()
    if sys.argv[1]=='--baseline':
        run(True)
    else:
        require('yoga.gpu.scale=915' in read(Path('/proc/cmdline')).split(), 'Fora do boot de teste')
        if sys.argv[1]=='--reset':
            release(310)
        else:
            run()
