#!/usr/bin/env python3
"""Chat 0: le o indice do file.bin dentro dos dois main.dol e alinha as entradas US vs JP.
Uso: python3 tools/comparar_indices.py usa_main.dol jap_main.dol [saida.json]
Requer tools/dolinfo.py (classe Dol). Enderecos do indice: US 0x80389384 (1237), JP 0x800f47d4 (1211)."""
import sys, struct, json, difflib, importlib.util, re
src = open('tools/dolinfo.py').read().replace('\nmain()\n', '\n')
ns = {}; exec(compile(src, 'dolinfo', 'exec'), ns); Dol = ns['Dol']
def tabela(path, addr, n):
    b = Dol(path).read(addr, n * 12)
    return [struct.unpack('>3I', b[i*12:i*12+12]) for i in range(n)]
us = tabela(sys.argv[1], 0x80389384, 1237); jp = tabela(sys.argv[2], 0x800f47d4, 1211)
a = [t[1:] for t in us]; b = [t[1:] for t in jp]
sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
iguais = sum(i2 - i1 for t, i1, i2, _, _ in sm.get_opcodes() if t == 'equal')
dif = [dict(tag=t, us=[i1, i2], jp=[j1, j2]) for t, i1, i2, j1, j2 in sm.get_opcodes() if t != 'equal']
print('US %d entradas, JP %d, identicas em ordem (tam. alinhado+real): %d, blocos diferentes: %d' % (len(us), len(jp), iguais, len(dif)))
if len(sys.argv) > 3:
    json.dump(dict(versao=1, us=us, jp=jp, iguais=iguais, blocos_diferentes=dif), open(sys.argv[3], 'w'))
