#!/usr/bin/env python3
"""Censo do gerador de C++ (Chat 2e): passa por TODAS as funcoes dos 12 modulos e mede o que gen() nao traduz.
Uso: python3 tools/censo_gerar.py pasta_dumps out/censo_2e.json
Saida (so estatisticas, nada do codigo do jogo): palavras/funcoes por modulo, mnemonicos sem traducao (palavras, funcoes afetadas e funcoes que
SO esse mnemonico bloqueia = ganho de implementa-lo), e excecoes do gerador. Uma palavra e 'sem traducao' quando gen() devolve None ou levanta excecao."""
import sys, os, json, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funcoes import carregar, relocar
from gerar_cpp import gen
import ppc
def main():
    pasta, saida = sys.argv[1], sys.argv[2]
    img, mods, dol = carregar(pasta); relocar(img, mods)
    fj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'jp_funcoes.json')))
    nome = {m['id']: m['nome'] for m in fj['modulos']}
    mod = collections.defaultdict(lambda: dict(funcoes=0, funcoes_ok=0, palavras=0, palavras_ok=0))
    gan = collections.Counter(); spr_r = collections.Counter(); spr_w = collections.Counter()
    palavras = collections.Counter(); funcs = collections.Counter(); unico = collections.Counter(); exc = collections.Counter(); ex_ex = {}
    for mid, a, b, _ in fj['funcoes']:
        lab = lambda t, a=a, b=b: 'L_%08x' % t if a <= t < b else None
        faltam = set(); m = mod[nome[mid]]; m['funcoes'] += 1
        for pc in range(a, b, 4):
            w = img.w32(pc); m['palavras'] += 1
            try: s = gen(w, pc, lab); erro = None
            except Exception as e: s = None; erro = '%s: %s' % (type(e).__name__, e)
            if s is not None:
                m['palavras_ok'] += 1
                for k, rot in (('call_indirect(', 'call_indirect'), ('psq_l(', 'psq_l'), ('psq_st(', 'psq_st'), ('syscall_(', 'sc'), ('rfi_(', 'rfi'), ('trap_(', 'tw/twi'), ('c.msr', 'mfmsr/mtmsr'), ('c.sr[', 'mfsr/mtsr'), ('g_tb', 'tempo (TB)'), ('dcbz_(', 'dcbz/dcbz_l')):
                    if k in s: gan[rot] += 1
                for x in re.findall(r'mfspr_\(c, (\d+)\)', s): spr_r[int(x)] += 1
                for x in re.findall(r'mtspr_\(c, (\d+),', s): spr_w[int(x)] += 1
                continue
            mn = ppc.decode(w, pc).__repr__().strip('<>').split()[-1]
            if erro: exc[erro] += 1; ex_ex.setdefault(erro, '%s %08x' % (nome[mid], pc))
            palavras[mn] += 1; faltam.add(mn)
        for mn in faltam: funcs[mn] += 1
        if not faltam: m['funcoes_ok'] += 1
        elif len(faltam) == 1: unico[next(iter(faltam))] += 1
    tot = {k: sum(v[k] for v in mod.values()) for k in ('funcoes', 'funcoes_ok', 'palavras', 'palavras_ok')}
    res = dict(total=tot, por_modulo=dict(mod), sem_traducao=[dict(mnemonico=k, palavras=v, funcoes=funcs[k], bloqueia_sozinho=unico[k]) for k, v in palavras.most_common()],
               runtime_precisa=dict(ganchos_palavras=dict(gan), spr_lidos=dict(sorted(spr_r.items())), spr_escritos=dict(sorted(spr_w.items()))),
               excecoes=[dict(erro=k, vezes=v, exemplo=ex_ex[k]) for k, v in exc.most_common()])
    json.dump(res, open(saida, 'w'), indent=1, ensure_ascii=False)
    print('funcoes 100%% traduziveis: %d de %d (%.1f%%) | palavras: %d de %d (%.2f%%)' % (tot['funcoes_ok'], tot['funcoes'], 100 * tot['funcoes_ok'] / tot['funcoes'], tot['palavras_ok'], tot['palavras'], 100 * tot['palavras_ok'] / tot['palavras']))
    for n, v in mod.items(): print('  %-7s funcoes %4d/%4d  palavras %6d/%6d' % (n, v['funcoes_ok'], v['funcoes'], v['palavras_ok'], v['palavras']))
    print('sem traducao (%d mnemonicos):' % len(palavras))
    for k, v in palavras.most_common(25): print('  %-10s %6d palavras  %5d funcoes  (bloqueia sozinho: %d)' % (k, v, funcs[k], unico[k]))
    print('o runtime precisa prover (palavras): %s | SPRs distintos: %d lidos, %d escritos' % (dict(gan), len(spr_r), len(spr_w)))
    if exc: print('EXCECOES DO GERADOR:'); [print('  %5dx %s  (ex.: %s)' % (v, k, ex_ex[k])) for k, v in exc.most_common(10)]
if __name__ == '__main__': main()
