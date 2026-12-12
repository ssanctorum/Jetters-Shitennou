# CHAT 2d - Gerador de C++ (ponto flutuante e paired singles)
Objetivo: estender o gerador de 2c para lfs/lfd/stfs/stfd, fp59/fp63, fcmp*, frsp, fctiwz, fsel, mtfsf/mffs e paired singles (ps_*, psq_l/psq_st com GQR).
Exigir: testes de semantica; atencao a arredondamento, NaN/denormais, quantizacao de GQR (tipos u8/u16/s8/s16/float) e CR1 com Rc em FP.
Incertos: precisao exata de fres/frsqrte/ps_res/ps_rsqrte (tabelas do hardware).

Cole prompts/CONTEXTO.md antes. Entregue codigo testado e zip. Atualize docs/ACHADOS.md. Diga o que NAO foi verificado.
Anexar sempre: tools/ppc.py, tools/relinfo.py, tools/dolinfo.py, out/jp_rel.json, jap_main.dol e os 11 .rel da JP (jap_rel.rar).
