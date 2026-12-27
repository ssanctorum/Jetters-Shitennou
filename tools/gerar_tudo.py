#!/usr/bin/env python3
"""Gera o C++ de TODAS as funcoes dos 12 modulos (ligacao estatica: um endereco unico por modulo, ver docs/ACHADOS.md, Chat 2e).
Uso: python3 tools/gerar_tudo.py pasta_dumps pasta_saida     (pasta_saida FORA do repositorio: o C++ e derivado do codigo do jogo)
Escreve decl.h (declaracao de toda f_<endereco>), um <modulo>.cpp por modulo, despacho.cpp (tabela endereco->funcao ordenada, usada por call_indirect), e imprime/grava relatorio.json com as chamadas diretas que NAO
apontam para o inicio de uma funcao conhecida (ficariam sem definicao no link) e a contagem de saltos indiretos e de bctr sem link."""
import sys, os, json, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funcoes import carregar, relocar
from gerar_cpp import gen
def _c16(v): v &= 0xffff; return v - 0x10000 if v & 0x8000 else v
def _const(img, pc0, reg, a):
    """valor constante de 'reg' antes de pc0 (cadeia addis/addi), varrendo ate 40 palavras para tras dentro da funcao; None se nao for constante"""
    pc = pc0 - 4
    while pc >= a and pc >= pc0 - 160:
        w = img.w32(pc); op = w >> 26; D = (w >> 21) & 31; A = (w >> 16) & 31
        if op in (14, 15) and D == reg:
            imm = _c16(w) if op == 14 else _c16(w) << 16
            if A == 0: return imm & 0xffffffff
            b = _const(img, pc, A, a); return None if b is None else (b + imm) & 0xffffffff
        if op == 31 and ((w >> 1) & 0x3ff) in (266, 40, 444, 339, 23) and D == reg: return None
        pc -= 4
    return None
def alvos_bctr(img, a, b, pc):
    """Tabela de salto do CodeWarrior: ... lis/addi (base) ; lwzx rX,base,idx ; mtctr rX ; bctr. Devolve os destinos (dentro da funcao) ou None.
    A tabela termina na primeira entrada fora da funcao: se for curta demais cai no default (call_indirect), se for longa demais so sobram cases que nunca ocorrem."""
    x = None
    for q in range(pc - 4, max(a - 4, pc - 48), -4):
        w = img.w32(q)
        if (w & 0xfc1fffff) == 0x7c0903a6: x = (w >> 21) & 31; mq = q; break
    if x is None: return None
    for q in range(mq - 4, max(a - 4, mq - 48), -4):
        w = img.w32(q)
        if (w >> 26) == 31 and ((w >> 1) & 0x3ff) == 23 and ((w >> 21) & 31) == x:
            for r in ((w >> 16) & 31, (w >> 11) & 31):
                base = _const(img, q, r, a)
                if base is None: continue
                ents = []; ad = base
                while len(ents) < 4096 and ad % 4 == 0:
                    try: t = img.w32(ad)
                    except TypeError: break
                    if not (a <= t < b) or t % 4: break
                    ents.append(t); ad += 4
                if ents: return ents
            return None
    return None

# tools/hooks_jp.json: enderecos do SDK que o runtime trata (OSSaveContext volta duas vezes; OSLoadContext troca de thread). Ver docs/ACHADOS.md.
_H = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hooks_jp.json')))
_STUB = {int(k, 16): v for k, v in _H.get('stub', {}).items()}
def hook(s):
    for t in _H['salva_contexto']: s = s.replace('f_%08x(c);' % int(t, 16), 'RT_SAVECTX(c, f_%08x);' % int(t, 16))
    for t in _H['carrega_contexto']: s = s.replace('f_%08x(c);' % int(t, 16), 'g_ctxload = true; f_%08x(c);' % int(t, 16))
    return s
def main():
    pasta, saida = sys.argv[1], sys.argv[2]; os.makedirs(saida, exist_ok=True)
    img, mods, dol = carregar(pasta); relocar(img, mods)
    fj = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'jp_funcoes.json')))
    nome = {m['id']: m['nome'] for m in fj['modulos']}; definidas = {a for _, a, _, _ in fj['funcoes']}
    pend = collections.defaultdict(list); ind = collections.Counter(); arquivos = {}; sem_tabela = []
    for mid, a, b, _ in fj['funcoes']:
        lab = lambda t, a=a, b=b: 'L_%08x' % t if a <= t < b else None
        corpo = []
        for pc in range(a, b, 4):
            w = img.w32(pc); s = hook(gen(w, pc, lab))
            if w == 0x4e800420:  # bctr sem link
                al = alvos_bctr(img, a, b, pc)
                if al: s = '{ uint32_t t = c.ctr; switch (t) { %s default: call_indirect(c, t); return; } }' % ' '.join('case 0x%08xu: goto L_%08x;' % (t, t) for t in sorted(set(al))); ind['bctr_tabela_de_salto'] += 1
                else: sem_tabela.append('%s:%08x' % (nome[mid], pc))
            corpo.append((pc, s))
        usados = {m for _, s in corpo for m in re.findall(r'L_[0-9a-f]{8}', s)}
        out = arquivos.setdefault(nome[mid], [])
        out.append('void f_%08x(Cpu& c) {' % a)
        if a in _STUB: out.append('  c.r[3] = %d; return;  // stub: tools/hooks_jp.json' % _STUB[a]); corpo = []
        for pc, s in corpo:
            if 'L_%08x' % pc in usados: out.append('L_%08x:;' % pc)
            out.append('  %s  // %08x' % (s, pc))
            for t in re.findall(r'\bf_([0-9a-f]{8})\(c\)', s):
                if int(t, 16) not in definidas: pend[int(t, 16)].append((nome[mid], pc))
            if 'call_indirect(c, c.ctr); return;' in s: ind['bctr_sem_tabela'] += 1
            elif 'call_indirect(' in s and 'switch' not in s: ind['chamada_indireta'] += 1
        out.append('}')
    decl = sorted(definidas | set(pend))
    open(os.path.join(saida, 'decl.h'), 'w').write('#pragma once\n#include "runtime/cpu.h"\n' + ''.join('void f_%08x(Cpu& c);\n' % t for t in decl))
    ordem = sorted(definidas)
    open(os.path.join(saida, 'despacho.cpp'), 'w').write('#include "decl.h"\nstruct FuncEnt { uint32_t a; void (*f)(Cpu&); };\nextern const FuncEnt g_funcs[] = {\n' + ''.join('{0x%08xu, f_%08x},\n' % (t, t) for t in ordem) + '};\nextern const uint32_t g_nfuncs = %d;\n' % len(ordem))
    for n, linhas in arquivos.items(): open(os.path.join(saida, n + '.cpp'), 'w').write('#include "decl.h"\n' + '\n'.join(linhas) + '\n')
    rel = dict(funcoes=len(definidas), alvos_sem_funcao=len(pend), chamadas_para_alvo_sem_funcao=sum(len(v) for v in pend.values()),
               indiretos=dict(ind), bctr_sem_tabela=sem_tabela, exemplos=[dict(alvo='%08x' % t, chamadas=len(v), primeira='%s:%08x' % v[0]) for t, v in sorted(pend.items(), key=lambda kv: -len(kv[1]))[:30]])
    json.dump(rel, open(os.path.join(saida, 'relatorio.json'), 'w'), indent=1)
    print('funcoes %d | alvos de chamada direta sem funcao: %d (%d chamadas) | indiretos: %s' % (rel['funcoes'], rel['alvos_sem_funcao'], rel['chamadas_para_alvo_sem_funcao'], dict(ind)))
    print('arquivos em %s:' % saida, ' '.join('%s(%.1f MB)' % (n, os.path.getsize(os.path.join(saida, n + '.cpp')) / 2**20) for n in arquivos))
if __name__ == '__main__': main()
