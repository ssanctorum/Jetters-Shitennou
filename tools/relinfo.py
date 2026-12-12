#!/usr/bin/env python3
"""Chat 1: leitor de .rel (OSModule, GameCube). Cabecalho, secoes, imports e relocacoes.
Uso: python3 tools/relinfo.py arquivo.rel [...] [-o saida.json]"""
import struct, sys, json, collections
TIPOS = {0:'NONE',1:'ADDR32',2:'ADDR24',3:'ADDR16',4:'ADDR16_LO',5:'ADDR16_HI',6:'ADDR16_HA',7:'ADDR14',8:'ADDR14_BRTAKEN',
         9:'ADDR14_BRNTAKEN',10:'REL24',11:'REL14',201:'DOLPHIN_NOP',202:'DOLPHIN_SECTION',203:'DOLPHIN_END',204:'DOLPHIN_MRKREF'}
def parse(path):
    d = open(path, 'rb').read(); u = lambda o: struct.unpack('>I', d[o:o+4])[0]
    h = dict(id=u(0), next=u(4), prev=u(8), nsec=u(12), sec_off=u(16), name_off=u(20), name_size=u(24), versao=u(28),
             bss=u(32), rel_off=u(36), imp_off=u(40), imp_size=u(44))
    h['prolog_sec'], h['epilog_sec'], h['unres_sec'], h['bss_sec'] = d[48], d[49], d[50], d[51]
    h['prolog'], h['epilog'], h['unresolved'] = u(52), u(56), u(60)
    if h['versao'] >= 2: h['align'], h['bss_align'] = u(64), u(68)
    if h['versao'] >= 3: h['fix_size'] = u(72)
    secs = []
    for i in range(h['nsec']):
        o, l = struct.unpack('>II', d[h['sec_off']+i*8:h['sec_off']+i*8+8])
        secs.append(dict(idx=i, off=o & ~3, exec=bool(o & 1), len=l, bss=(o & ~3) == 0 and l > 0))
    imps = []
    for i in range(h['imp_size'] // 8):
        mid, off = struct.unpack('>II', d[h['imp_off']+i*8:h['imp_off']+i*8+8])
        imps.append(dict(modulo=mid, off=off))
    # relocacoes por import
    tipos = collections.Counter(); por_mod = {}
    for k, im in enumerate(imps):
        fim = imps[k+1]['off'] if k+1 < len(imps) else None
        p = im['off']; sec = None; n = 0
        while True:
            if p + 8 > len(d): break
            o16, t, s, add = struct.unpack('>HBBI', d[p:p+8]); p += 8
            tipos[TIPOS.get(t, t)] += 1; n += 1
            if t == 203: break
            if fim is not None and p >= fim: break
        por_mod[im['modulo']] = por_mod.get(im['modulo'], 0) + n
    h['name'] = d[h['name_off']:h['name_off']+h['name_size']].decode('latin1') if h['name_off'] else ''
    return dict(arquivo=path, tamanho=len(d), cab=h, secoes=secs, imports=imps, reloc_por_modulo=por_mod, reloc_tipos=dict(tipos))
if __name__ == '__main__':
    args = sys.argv[1:]; saida = None
    if '-o' in args: i = args.index('-o'); saida = args[i+1]; args = args[:i] + args[i+2:]
    res = [parse(a) for a in args]
    for r in res:
        c = r['cab']; ex = sum(s['len'] for s in r['secoes'] if s['exec']); dados = sum(s['len'] for s in r['secoes'] if not s['exec'] and not s['bss'])
        print('%s: %d B | id %d | v%d | %d secoes | codigo %d B | dados %d B | bss %d B | imports %s | prolog sec%d+0x%x epilog sec%d+0x%x' % (
            r['arquivo'].split('/')[-1], r['tamanho'], c['id'], c['versao'], c['nsec'], ex, dados, c['bss'],
            r['reloc_por_modulo'], c['prolog_sec'], c['prolog'], c['epilog_sec'], c['epilog']))
    if saida: json.dump(dict(versao=1, modulos=res), open(saida, 'w'), indent=1)
