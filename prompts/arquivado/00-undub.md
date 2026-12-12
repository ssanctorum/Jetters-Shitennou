# ARQUIVADO: undub da US (não usado; a base é JP)
Mover para prompts/arquivado/00-undub.md. Texto original abaixo.

# CHAT 0 - Undub (trilha independente, ganho rápido)
Objetivo: base ISO US com vozes JP. VOICE/H4M/BGM da JP já foram trocados e funcionam. Faltam as vozes curtas (título e ações), que ficam no jetters.samp.
Plano: parear voz US<->JP (planilha mapa_de_vozes.xlsx preenchida por mim, aba JP e US, coluna Descrição), gerar jetters.samp novo e editar as linhas da entrada 6 do file.bin da US (offset, taxa, amostras, w5/w6, coeficientes copiados da JP). O tamanho da entrada 6 não muda, então o TOC não muda. NÃO tocar em main.dol nem .rel.
Entregar: script apply_undub.py (entrada: file.bin US, samp US/JP, file.bin JP, lista de pares), verificação (releitura da tabela), e instruções para remontar a ISO e gerar patch xdelta.
Incertos: significado de w5/w6; se o ID usado pelo código é o índice da linha.
Anexar: usa_file.bin e jap_file.bin (completos ou 20 MB iniciais), jetters.samp e jetters_1.samp, mapa_de_vozes.xlsx preenchido.
