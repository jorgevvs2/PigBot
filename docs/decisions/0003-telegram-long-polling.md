# 0003: Telegram por long polling

- Status: aceita
- Data: 2026-12-30
- Substitui em parte a [0001](0001-stack-inicial.md): o bot deixa de usar webhook.

## Contexto

A 0001 previa receber as mensagens por webhook, o que exige uma URL pública com HTTPS também no desenvolvimento. O bot atende duas pessoas, e o servidor definitivo ainda não foi implantado.

## Decisão

O bot busca as mensagens no Telegram por long polling, com aiogram 3, em um processo separado da API: `python -m app.bot`.

## Consequências

- O bot funciona em qualquer máquina com acesso à internet, sem URL pública nem túnel.
- Há um processo a mais. No Docker, é o serviço `bot`, ativado pelo profile de mesmo nome.
- O Telegram aceita um só processo de polling por token. O bot não pode rodar em duas máquinas ao mesmo tempo.
- Ao iniciar, o bot remove um webhook registrado antes, porque ele impediria o polling.
- `TELEGRAM_WEBHOOK_SECRET` fica sem uso.
