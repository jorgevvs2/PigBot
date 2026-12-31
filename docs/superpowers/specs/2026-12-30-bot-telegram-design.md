# Bot do Telegram: primeira entrega

## Objetivo

Ter o caminho entre o Telegram e a aplicação funcionando, para depois plugar a interpretação com LLM (fase 4) e a confirmação por botões (fase 5). É a fase 3 de [todos.md](../../todos.md).

## Entra

- Bot em aiogram 3, com long polling, em processo próprio: `python -m app.bot`.
- Allowlist por `TELEGRAM_ALLOWED_USER_IDS`, aplicada antes de qualquer resposta.
- `/start`: explica que o registro de gastos ainda não está disponível.
- Texto de quem está na allowlist: resposta simples confirmando o recebimento.
- Quem não está na allowlist não recebe resposta. O id vai para o log, sem o texto da mensagem.
- Serviço `bot` no `docker-compose.yml`, com a mesma imagem da API, sob o profile `bot`.
- Testes da allowlist e das respostas, sem chamar o Telegram.
- README e `todos.md` atualizados.

## Não entra

- Gravar no banco, LLM, botões de confirmação.
- Webhook. `TELEGRAM_WEBHOOK_SECRET` fica sem uso.

## Regras

- Só conversas privadas; mensagens em grupos são ignoradas.
- Allowlist vazia bloqueia todos.
- Sem `TELEGRAM_BOT_TOKEN`, o processo encerra com uma mensagem explicando o que falta.
- O token não aparece em logs.
- Mensagens ao usuário em português brasileiro.

## Como descobrir os ids

Com o bot rodando e a allowlist vazia, cada pessoa envia uma mensagem. O id aparece no log. Basta copiá-lo para o `.env` e reiniciar o bot.

## Abordagens consideradas

- **Long polling (escolhida):** funciona no computador de desenvolvimento, sem URL pública. Acrescenta um processo.
- **Webhook:** roda dentro da API, mas exige HTTPS público, inclusive em desenvolvimento.

A escolha substitui o webhook previsto na [decisão 0001](../../decisions/0001-stack-inicial.md) e vira a decisão 0003 na implementação.
