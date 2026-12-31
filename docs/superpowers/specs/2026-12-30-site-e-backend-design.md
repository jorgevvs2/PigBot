# Site e backend: primeira versão

## Objetivo

Aposentar a planilha: cadastrar, confirmar e acompanhar as finanças do casal em um site, com os dados em PostgreSQL. O Telegram e o LLM ficam para depois.

## Entra

- Gastos únicos, parcelados e fixos; receitas avulsas e fixas; aportes e saldo inicial
- Confirmação por mês (pago, recebido, guardado)
- Compras de terceiros e reembolsos
- Saldo do Alelo, limites por categoria e metas
- Resumo do mês e do ano
- Login com usuário e senha
- Importação única da planilha, conferindo os totais de cada mês

## Não entra

- Telegram e LLM
- Investimentos (a aba está vazia na planilha)
- Distinção entre gasto pessoal e do casal (a planilha só separa família e terceiros)

## Abordagens consideradas

- **SPA servida pelo FastAPI (escolhida):** um só contêiner e a mesma origem para site e API.
- **SPA em contêiner próprio:** permite publicar separado, mas traz mais um serviço sem ganho para dois usuários.

SPA em React, Vite e TypeScript.

## Modelo

- `entries`: o lançamento como foi cadastrado. As ocorrências mensais são calculadas, não gravadas.
- `settlements`: um registro por lançamento e mês confirmado. A chave única torna a confirmação idempotente.
- `voucher_config` e `voucher_credits`: Alelo.
- `category_limits`, `goals`, `users`, `sessions`.

O id do lançamento é um UUID criado pelo cliente. Repetir o mesmo envio não duplica o gasto.

## Cálculos do mês

Iguais aos da planilha. Compras de terceiros ficam fora de todos eles.

- Saldo previsto = entradas − saídas − metas + gastos no Alelo
- Saldo real = recebido − pago − guardado + pago no Alelo
- Economia = (recebido − pago + pago no Alelo) ÷ recebido
- Alelo disponível = saldo anterior + crédito recebido − gasto confirmado
- O saldo de um mês não passa para o seguinte, exceto o do Alelo.
