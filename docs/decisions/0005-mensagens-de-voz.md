# 0005: Mensagens de voz

- Status: aceita
- Data: 2026-12-31

## Contexto

Falar um gasto é mais rápido do que digitar. O áudio tem dados pessoais e financeiros, e a [0002](0002-llm-hospedagem-dominio-e-site.md) já definiu que as mensagens não saem do servidor para serem interpretadas.

## Decisão

1. O bot transcreve o áudio no próprio servidor, sem placa de vídeo, com `faster-whisper`. Depois, segue o mesmo caminho das mensagens de texto.
2. A transcrição roda no processo do bot, sem um serviço a mais.
3. O bot mostra o que ouviu junto do gasto, antes da confirmação.
4. Números por extenso são convertidos pela aplicação, não pelo LLM. Vale também para texto digitado.
5. O modelo é o `large-v3-turbo`, definido em `WHISPER_MODEL`.

## Comparação dos modelos

Feita em 2026-12-31, em CPU, com gravações reais de dez frases de gastos. Um áudio conta como certo quando valor, parcelas e forma de pagamento estão certos.

| Modelo | Áudios certos | Tempo por áudio | Pico de memória |
|---|---|---|---|
| `base` | 12 de 18 | 0,5 s | 0,5 GB |
| `small` | 15 de 18 | cerca de 1 s | 0,9 GB |
| `large-v3-turbo` | 19 de 19 | 4,2 s | 2,1 GB |

O 19º áudio entrou depois e só foi conferido com o modelo escolhido. Tempo e memória de `base` e `small` vêm de um teste anterior, com vozes sintéticas. O `small` chegou a ouvir "duzentos e dez reais" como "e 10 reais", um erro que passa por valor válido.

## Consequências

- O áudio fica só na memória, nunca em disco nem no log. A internet é usada apenas para baixar o modelo.
- O modelo de transcrição ocupa memória além da usada pelo LLM, que é de cerca de 4 GB. Falta conferir se o servidor comporta os dois. Se não comportar, a alternativa é o `small`.
- A imagem Docker, compartilhada pelo site e pelo bot, passou de 322 MB para 826 MB.
- Uma troca como "sessenta" por "setenta" não pode ser detectada. Quem confirma precisa conferir o valor.
- Áudios de até 60 segundos.
