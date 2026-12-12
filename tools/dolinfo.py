#!/usr/bin/env python3
"""Marco 1: leitor de DOL (GameCube). Seções, entry point, descoberta de funções e strings do SDK.
Uso: python3 tools/dolinfo.py caminho/main.dol [saida.json]"""
import struct, sys, re, json

class Dol:
    def __init__(self, path):
        self.d = open(path, 'rb').read()
        h = struct.unpack('>18I18I18I3I', self.d[:0xE4 - 4 * 0] + b'\0' * 0)[:57] if False else None
        off = struct.unpack('>18I', self.d[0:72]); addr = struct.unpack('>18I', self.d[72:144])
        size = struct.unpack('>18I', self.d[144:216])
        self.bss_addr, self.bss_size, self.entry = struct.unpack('>3I', self.d[216:228])
        self.sections = [dict(kind='text' if i < 7 else 'data', idx=i if i < 7 else i - 7,
                              off=off[i], addr=addr[i], size=size[i]) for i in range(18) if size[i]]

    def read(self, a, n):
        for s in self.sections:
            if s['addr'] <= a < s['addr'] + s['size']:
                o = s['off'] + a - s['addr']
                return self.d[o:o + n]
        return None

    def words(self, s):
        n = s['size'] // 4
        return struct.unpack('>%dI' % n, self.d[s['off']:s['off'] + n * 4])

def sx(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v

def find_functions(dol):
    texts = [s for s in dol.sections if s['kind'] == 'text']
    lo = min(s['addr'] for s in texts); hi = max(s['addr'] + s['size'] for s in texts)
    funcs = {dol.entry}; bl_calls = 0
    for s in texts:
        for k, w in enumerate(dol.words(s)):
            if (w >> 26) == 18 and (w & 3) == 1:  # bl
                pc = s['addr'] + k * 4
                t = (pc + sx(w & 0x03FFFFFC, 26)) & 0xFFFFFFFF
                bl_calls += 1
                if lo <= t < hi: funcs.add(t)
    return sorted(funcs), bl_calls

def sdk_strings(dol):
    pats = [rb'Dolphin SDK[^\0]{0,80}', rb'[A-Za-z0-9_]+\.c\b', rb'(?:SDK|DOLPHIN|MSL|Metrowerks|CodeWarrior|libc)[^\0]{0,60}',
            rb'<< [^\0]{4,80}']
    out = {}
    for p in pats:
        for m in re.finditer(p, dol.d):
            s = m.group().decode('latin1')
            if 6 <= len(s) <= 100: out.setdefault(s, m.start())
    return out

def main():
    dol = Dol(sys.argv[1])
    funcs, bl = find_functions(dol)
    strs = sdk_strings(dol)
    print('arquivo:', sys.argv[1], len(dol.d), 'bytes')
    print('entry : 0x%08x | bss 0x%08x +0x%x' % (dol.entry, dol.bss_addr, dol.bss_size))
    for s in dol.sections:
        print('  %s%d off 0x%07x addr 0x%08x size 0x%07x' % (s['kind'][0].upper(), s['idx'], s['off'], s['addr'], s['size']))
    print('chamadas bl: %d | funcoes candidatas (alvos de bl + entry): %d' % (bl, len(funcs)))
    sdk = {k: v for k, v in strs.items() if 'SDK' in k or 'Dolphin' in k or 'DOLPHIN' in k or 'release build' in k or k.startswith('<<')}
    print('strings de versao/SDK:')
    for k in list(sdk)[:12]: print('   0x%06x %s' % (sdk[k], k))
    cfiles = sorted(k for k in strs if k.endswith('.c'))
    print('arquivos .c citados (%d):' % len(cfiles), ', '.join(cfiles[:25]))
    if len(sys.argv) > 2:
        json.dump(dict(entry=dol.entry, bss=[dol.bss_addr, dol.bss_size], sections=dol.sections,
                       functions=funcs, sdk_strings=sdk, c_files=cfiles), open(sys.argv[2], 'w'), indent=1)
if __name__ == '__main__':
    main()
