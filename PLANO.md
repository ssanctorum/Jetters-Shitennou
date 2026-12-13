# Plano em múltiplos chats (v3: base JP definitiva + localização EN)

## Decisão de base (DEFINITIVA)
Recompilar a versão JP e depois colocar o texto em inglês na camada do host.
A versão US é só referência de texto (o inglês está embutido no main.dol dela) e de conteúdo. Não há plano B com a US.

## Dependências
    Chat 0 (mapeamento JP: .rel, texto, fonte)   não é mais portão
    Chat 6 (dados/texto)        depende só do Chat 0 (onde o texto vive)
    Chat 1 (.rel JP) -> Chat 2 (recompilador) -> Chat 3 (runtime/SDK) -> Chat 4 (GX) e Chat 5 (áudio)
    Chat 8 (localização EN)     depende de Chat 6 (texto) e de Chat 3/4 (render de texto)
    Chat 7 (integração)         acompanha todos

## Status
- Chat 0 (mapeamento JP): parcial. Feito: indices do file.bin, tamanho dos .rel, censo do codigo. Falta: texto japones, fonte, listagem das pastas.
- Chat 1 (.rel): concluido para a JP (tools/relinfo.py).
- Chat 2 (recompilador): dividido em 2a a 2e. 2a (decodificador), 2b (funcoes), 2c (inteiros) e 2d (FP escalar e paired singles) concluidos; 2e (cola) parcial: instrucoes de sistema e decisao de ligacao feitas; falta rodar o gerador nos 12 modulos (precisa dos dumps JP).
- Demais chats: nao iniciados. Chat 8 (localizacao EN) tem prompt em prompts/08-localizacao-en.md.

## Ordem sugerida
1. Chat 0 (uma sessão). Registrar o mapa em docs/ACHADOS.md.
2. Chats 1 e 6 em paralelo (só JP).
3. Chat 2.
4. Chat 3.
5. Chats 4 e 5 em paralelo.
6. Chat 8.
7. Chat 7 (acompanha desde o início, fecha no fim).

## Como operar
- Abra um chat por frente. Cole prompts/CONTEXTO.md e o prompt da frente, e anexe os arquivos listados nele.
- Ao fim de cada chat, peça: "atualize docs/ACHADOS.md e entregue o zip". Guarde o zip e cole o trecho novo de ACHADOS.md no próximo chat que depender dele.
- Um chat só enxerga o que você cola ou anexa: sempre reanexe os arquivos de entrada.
- Se um chat travar, divida a frente em duas (ex.: Chat 2 em decodificador de instruções e gerador de C++).

## Riscos
- O recomp completo é projeto de meses. Marcos realistas por chat: Chat 0, 1 e 6 em poucas sessões; Chat 2 e 3 são o gargalo; GX e áudio costumam dar mais trabalho.
- Todo o trabalho exige o dump do usuário; nada do jogo entra no repositório.
- A JP tem 26 entradas a menos no file.bin que a US (1.211 vs 1.237). Aceito; Chat 0 lista o que falta.
- O código de jogo da JP está nos .rel (2,5 MB) mais o DOL (0,9 MB): ~3,4 MB no total, igual ao da US. Chats 2 e 3 seguem como gargalo.
- Texto EN pode não casar linha a linha com o JP; onde não casar, precisa de tradução/adaptação.
- Fonte JP pode não ter glifos latinos; pode exigir fonte nova, ajuste das caixas e mexer na renderização (NÃO verificado).
- Nunca misturar dol/.rel entre versões. O recomp é só JP; a US só fornece dados de texto.
