# 0007: Comprovantes de Pix por foto

- Status: aceita
- Data: 2026-12-31

## Contexto

Um comprovante de Pix já traz valor, data e quem recebeu. Enviar a imagem evita digitar esses dados. Ela tem dados pessoais e financeiros, e a [0002](0002-llm-hospedagem-dominio-e-site.md) já definiu que as mensagens não saem do servidor para serem interpretadas.

## Decisão

1. O `qwen3.5:4b`, já usado para texto, também lê as imagens. Não há outro modelo nem dependência nova.
2. Cada imagem é lida duas vezes: uma transcrição e uma extração. Valor e data só valem se aparecerem nas duas.
3. O bot só aceita Pix enviados, por foto. Recusa Pix recebido, Pix agendado, PDF e imagem enviada como arquivo.
4. A legenda vira a descrição e sugere a categoria. Sem legenda, o bot pergunta a categoria.
5. O ID da transação Pix fica salvo com o gasto e impede registrar o mesmo comprovante duas vezes.

O desenho completo está em [superpowers/specs](../superpowers/specs/2026-12-31-comprovantes-pix-design.md).

## Medição

Feita em 2026-12-31, na RTX 4060, com `app/parsing/receipt_benchmark.py` e imagens reduzidas para 1280 px.

| Imagens | Resultado |
| --- | --- |
| 8 comprovantes reais | 8 aceitos, com valor e data iguais nas duas leituras |
| ID da transação | lido em 7 dos 8 |
| Imagem vazia, foto comum, Pix recebido e Pix agendado (os dois últimos inventados) | 4 de 4 recusadas |
| Tempo | mediana de cerca de 5 s; a primeira imagem, com o modelo descarregado, demora mais |

Em um teste anterior, só com a extração, uma imagem vazia resultou em "R$ 100,00, João Silva". A transcrição evita esse caso.

Ainda falta:

- a pessoa conferir os valores lidos com os comprovantes
- testar um Pix recebido e um agendado reais
- testar pelo Telegram e medir a memória da placa com a transcrição de voz carregada

## Consequências

- A imagem e a transcrição ficam só na memória, nunca em disco, no banco ou no log.
- As duas leituras usam o mesmo modelo e podem errar igual. Quem confirma precisa conferir o valor.
- Sem ID legível, o gasto é aceito, mas sem proteção contra repetição.
- O comprovante de quem pagou você parece um Pix enviado. O nome de quem recebeu aparece no topo da mensagem para ajudar a perceber.
- Se a leitura falhar com outros bancos, a alternativa é um OCR dedicado.
