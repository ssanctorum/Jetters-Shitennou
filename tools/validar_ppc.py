#!/usr/bin/env python3
"""Valida tools/ppc.py contra o objdump (binutils, modo raw, -m powerpc:750) em TODO o codigo JP (DOL + 11 .rel).
Uso: python3 tools/validar_ppc.py jap_main.dol pasta_dos_rel/   (requer powerpc-linux-gnu-objdump)"""
import sys, struct, subprocess, os, collections, glob
sys.path.insert(0, os.path.dirname(__file__))
from ppc import decode
import relinfo
src = open(os.path.join(os.path.dirname(__file__), 'dolinfo.py')).read().replace('\nmain()\n', '\n'); ns = {}; exec(src, ns); Dol = ns['Dol']
palavras = []
d = Dol(sys.argv[1])
for s in d.sections:
    if s['kind'] == 'text': palavras += [(s['addr'] + 4 * k, w) for k, w in enumerate(d.words(s))]
for p in sorted(glob.glob(os.path.join(sys.argv[2], '*.rel'))):
    r = relinfo.parse(p); b = open(p, 'rb').read()
    for s in r['secoes']:
        if s['exec']:
            n = s['len'] // 4
            palavras += [(0, w) for w in struct.unpack('>%dI' % n, b[s['off']:s['off'] + n * 4])]
open('/tmp/_all.bin', 'wb').write(b''.join(struct.pack('>I', w) for _, w in palavras))
out = subprocess.run(['powerpc-linux-gnu-objdump', '-D', '-b', 'binary', '-m', 'powerpc:750', '-EB', '-M', 'raw', '/tmp/_all.bin'],
                     capture_output=True, text=True).stdout.splitlines()
ref = {}
for l in out:
    p = l.split('\t')
    if len(p) >= 3 and p[0].strip().endswith(':'):
        ref[int(p[0].strip()[:-1], 16) // 4] = p[2].split()[0] if p[2].split() else ''
iguais = dif = so_obj = so_meu = 0; ex = collections.Counter(); cnt = collections.Counter()
for k, (a, w) in enumerate(palavras):
    meu = decode(w, a).mn; o = ref.get(k, '.long'); o = None if o == '.long' else o
    if meu == o: iguais += 1
    elif meu is None: so_obj += 1; cnt[('so_objdump', w >> 26, o)] += 1
    elif o is None: so_meu += 1; cnt[('so_meu', w >> 26, meu)] += 1
    else: dif += 1; cnt[('diferente', meu, o)] += 1
print('palavras: %d | iguais: %d | so objdump decodifica: %d | so meu decodifica: %d | mnemonicos diferentes: %d' % (len(palavras), iguais, so_obj, so_meu, dif))
for k, n in cnt.most_common(25): print('  ', n, k)
