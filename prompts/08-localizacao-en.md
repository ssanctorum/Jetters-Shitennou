# CHAT 8 - Localizacao em ingles (depois de Chat 6 e Chat 3/4)
Objetivo: colocar o texto em ingles na JP pela camada do host (sem patch de ISO).
Ja verificado: o DOL da US tem 201 frases ASCII de 4+ palavras (dialogos de cutscene e debug) em docs/ACHADOS.md item 5; a US tem 26 entradas a mais no file.bin.
Tarefas: (1) extrair o ingles da US (DOL e file.bin) para JSON; (2) mapear linha a linha com o japones extraido no Chat 6 (por ID/posicao), listando o que NAO casa e precisa de traducao propria; (3) fonte: ver se a fonte JP tem glifos latinos; se nao, fonte nova e ajuste de largura das caixas; (4) camada de substituicao de texto no runtime.
Incertos: casamento linha a linha; codificacao; ajuste da renderizacao de texto.
Anexar: out/us.json, usa_main_1.dol, file.bin das duas versoes, saida do Chat 6, docs/ACHADOS.md.
