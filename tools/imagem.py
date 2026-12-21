#!/usr/bin/env python3
"""Chat 3: grava a imagem de memoria de trabalho (DOL + 11 .rel ja relocados, mesmos enderecos do C++ gerado) para o runtime carregar.
Uso: python3 tools/imagem.py pasta_dumps saida.img     (saida FORA do repositorio: e dado do jogo)
Formato: u32 BE n; n x [u32 addr, u32 len, bytes]. O bss (zeros) vem primeiro; o runtime copia na ordem do arquivo (data 7/8 do DOL caem dentro do bss do cabecalho)."""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funcoes import carregar, relocar
img, mods, dol = carregar(sys.argv[1]); relocar(img, mods)
segs = sorted(img.secs, key=lambda s: (s[4] != 'bss' and not (s[3] > 0 and s[4] == 6), s[0]))   # bss do DOL e dos .rel primeiro
with open(sys.argv[2], 'wb') as f:
    f.write(struct.pack('>I', len(segs)))
    for s in segs: f.write(struct.pack('>II', s[0], len(s[1]))); f.write(bytes(s[1]))
print('%d segmentos, %d bytes' % (len(segs), os.path.getsize(sys.argv[2])))
