# CHAT 5 - Áudio
Objetivo: reproduzir o áudio do jogo: bancos no jetters.samp (índice na entrada 6 do file.bin, DSP-ADPCM), streams VOICE/BGM em .dsp (par L/R), e a interface AI/DSP do SDK. Implementar decodificação DSP-ADPCM e mixer, e ligar às chamadas de som do jogo.
Entregar: src/audio/ com decodificador testado contra os WAVs de referência, e um player de linha de comando que toca qualquer som da tabela. Anexar: jetters.samp, file.bin (primeiros 20 MB), BGM/VOICE de exemplo.

> Base JP. Usar jetters.samp e o file.bin da JP (a US so para comparacao). Registrar achados em docs/ACHADOS.md.
