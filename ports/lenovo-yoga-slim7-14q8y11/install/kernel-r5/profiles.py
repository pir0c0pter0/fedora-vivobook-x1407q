#!/usr/bin/env python3
"""Build only the two reviewed Yoga 83QR DTBs from the November base."""
import argparse
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import re
import subprocess

ORIGINAL = "92f6b329e0e0225c61d98181866669c062847594cc73061fa4af721f01ba8642"
OUTPUT = {
    310: "403dbed3a6c8d49821a7c6f94c92c1724a95ae2ab011ae857be04c11cc4d60bb",
    915: "a9bb0e0a932cf33cb84124b1bc7d8145604a2b11b97fa9ca671b4ac13005739b",
}
BASE = 'bd7e276c968d924177816cf902f7607e841e2b0e926b4c272cc63186f9d2ee8b'
FREQS = (310, 410, 572, 760, 820, 915, 1070, 1185, 1350, 1550, 1700, 1850)
TABLE = '/soc@0/gpu@3d00000/opp-table'
FDT = ct.CDLL("libfdt.so.1")
FDT.fdt_check_full.argtypes = (ct.c_void_p, ct.c_size_t)
FDT.fdt_path_offset.argtypes = (ct.c_void_p, ct.c_char_p)
FDT.fdt_nop_property.argtypes = (ct.c_void_p, ct.c_int, ct.c_char_p)
FDT.fdt_strerror.restype = ct.c_char_p
FDT.fdt_nop_node.argtypes = (ct.c_void_p, ct.c_int)
FDT.fdt_setprop_inplace.argtypes = (ct.c_void_p, ct.c_int, ct.c_char_p,
                                      ct.c_void_p, ct.c_int)


def check(result):
    if result < 0:
        raise ValueError(FDT.fdt_strerror(result).decode())
    return result


def to_dts(blob):
    check(FDT.fdt_check_full(blob, len(blob)))
    return subprocess.check_output(
        ["dtc", "-qq", "-s", "-I", "dtb", "-O", "dts"], input=blob
    ).decode()


def lid(base):
    if sha256(base).hexdigest() != ORIGINAL:
        raise ValueError("DTB de partida não corresponde ao Yoga de 17/11/2026")
    before = to_dts(base)
    dt = ct.create_string_buffer(base, len(base))
    node = check(FDT.fdt_path_offset(dt, b"/gpio-keys/switch-lid"))
    check(FDT.fdt_nop_property(dt, node, b"wakeup-event-action"))
    after = to_dts(dt.raw)
    action = "\t\t\twakeup-event-action = <0x02>;\n"
    if before.count(action) != 1 or after != before.replace(action, ""):
        raise ValueError("Diferença inesperada no DTB principal")
    return dt.raw


def expected_dts(before, ceiling):
    """Independently constrain the semantic diff to the requested OPP edits."""
    start = before.index('\t\tgpu@3d00000 {')
    end = before.index('\n\t\t};', start)
    body = before[start:end]
    found = []

    def replace(match):
        mhz = int(match[1])
        found.append(mhz)
        if mhz > ceiling:
            return ''
        block = match[0].replace('opp-supported-hw = <0x0f>;',
                                 'opp-supported-hw = <0x1f>;')
        if mhz >= 760:
            block = re.sub(r'\n\t+qcom,opp-acd-level = [^;]+;', '', block)
        return block

    body = re.sub(r'\n\n\t{4}opp-(\d+)000000 \{[^{}]+\};', replace, body)
    if sorted(found) != list(FREQS):
        raise ValueError('Unexpected GPU OPPs')
    return before[:start] + body + before[end:]


def profile(base, ceiling):
    if sha256(base).hexdigest() != BASE or ceiling not in (310, 915):
        raise ValueError('Unexpected DTB or GPU ceiling')
    before = to_dts(base)
    dt = ct.create_string_buffer(base, len(base))
    for mhz in FREQS:
        path = f'{TABLE}/opp-{mhz}000000'.encode()
        node = check(FDT.fdt_path_offset(dt, path))
        if mhz > ceiling:
            # Keep the ceiling even when the kernel defaults to speed bin 0.
            check(FDT.fdt_nop_node(dt, node))
            continue
        check(FDT.fdt_setprop_inplace(dt, node, b'opp-supported-hw',
                                      (0x1f).to_bytes(4, 'big'), 4))
        if mhz >= 760:
            check(FDT.fdt_nop_property(dt, node, b'qcom,opp-acd-level'))
    after = to_dts(dt.raw)
    if after != expected_dts(before, ceiling):
        raise ValueError('Unexpected DTB difference')
    return dt.raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Original Yoga audio/DMIC DTB")
    parser.add_argument("out", type=Path, help="New output directory")
    args = parser.parse_args()
    corrected = lid(args.base.read_bytes())
    boards = {mhz: profile(corrected, mhz) for mhz in OUTPUT}
    for mhz, board in boards.items():
        if sha256(board).hexdigest() != OUTPUT[mhz]:
            raise ValueError(f"Unexpected {mhz} MHz DTB")
    args.out.mkdir()
    for mhz, board in boards.items():
        dest = args.out / f"board-{mhz}.dtb"
        with dest.open("xb") as f:
            f.write(board)
        print(OUTPUT[mhz], dest)


if __name__ == "__main__":
    main()
