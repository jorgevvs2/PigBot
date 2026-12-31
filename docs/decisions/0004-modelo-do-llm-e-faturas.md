# 0004: Modelo do LLM e faturas dos cartões

- Status: aceita
- Data: 2026-12-30
- Completa a [0002](0002-llm-hospedagem-dominio-e-site.md), que deixou o modelo em aberto.

## Contexto

O LLM vai rodar em um servidor sem GPU. Três modelos foram comparados com 47 mensagens inventadas, 21 delas não usadas no ajuste das instruções. Tempo e memória foram medidos sem GPU, em um i5-13400F.

| Modelo | Mensagens novas | Mensagens do ajuste | Tempo mediano | Memória |
| --- | --- | --- | --- | --- |
| qwen3.5:0.8b | 11 de 21 | não medido | 2,6 s | 0,5 GB |
| qwen3.5:2b | 20 de 21 | 23 de 26 | 5,3 s | 2,4 GB |
| qwen3.5:4b | 20 de 21 | 26 de 26 | 6,2 s | 3,1 GB |

Além disso, uma compra no cartão conta no mês em que a fatura vence, e o site não guarda as datas dos cartões.

## Decisão

1. **Modelo:** `qwen3.5:4b`.
2. **Faturas:** o fechamento e o vencimento de cada cartão são cadastrados uma vez, e a aplicação calcula o mês da compra.

## Consequências

- O servidor precisa de cerca de 3 GB de RAM livres só para o modelo.
- O tempo no servidor ainda não foi medido. Se for lento demais, o 2b é a alternativa e basta trocar `LLM_MODEL`.
- O 2b às vezes registra só um de dois gastos da mesma mensagem, um erro mais difícil de notar do que uma recusa.
