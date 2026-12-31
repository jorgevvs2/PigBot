# Fase 5: plano de implementação

> **Execução:** superpowers:executing-plans, em uma sessão, tarefa por tarefa, com testes antes do código. As tarefas dependem umas das outras.

**Objetivo:** cadastrar as datas dos cartões e gravar, após confirmação, os gastos enviados ao bot.

**Arquitetura:** a regra da fatura fica em `app/domain/`. O bot guarda o gasto interpretado como rascunho no PostgreSQL e, ao confirmar, cria o lançamento pela mesma função usada pela API. Os handlers só traduzem toques em chamadas a esse serviço.

**Stack:** a atual. Nenhuma dependência nova.

**Spec:** `docs/superpowers/specs/2026-12-30-confirmacao-telegram-design.md`

## Restrições globais

- Dinheiro em `Decimal`; valores como texto na API e no JSON do rascunho.
- O LLM não grava nada. Só o toque em Confirmar cria um lançamento, validado por `EntryCreate`.
- Código em inglês; mensagens em português.
- Texto das mensagens não vai para o log.
- Migração testada pelo `alembic check` que `tests/conftest.py` já executa.
- Nenhum commit sem pedido.

## Foco da revisão

1. Dois toques rápidos em Confirmar: um lançamento só (tarefa 3).
2. A mesma mensagem entregue duas vezes pelo Telegram: um rascunho e um lançamento só (tarefa 3).
3. Botão de uma mensagem antiga, já confirmada ou cancelada: aviso curto, sem erro (tarefa 4).
4. Datas do cartão alteradas entre a mensagem e o toque: valem as atuais, e a resposta mostra a data final (tarefa 3).
5. Banco fora do ar: aviso, e nada se perde do que já era rascunho (tarefa 4).

## Tarefa 1: Regra da fatura e cadastro na API

**Arquivos:** criar `app/domain/cards.py` e uma migração em `migrations/versions/`; alterar `app/persistence/models.py`, `app/web/schemas.py`, `app/web/api.py`, `tests/test_domain.py`, `tests/test_api.py`.

**Produz:**

- `CARD_METHODS: tuple[PaymentMethod, ...]` (Itaú, Mercado Pago, Nubank)
- `invoice_month(purchase: date, closing_day: int, due_day: int) -> date`, com `add_months` e `due_date` de `app/domain/months.py`
- modelo `Card` (tabela `cards`: `payment_method` como chave, `closing_day`, `due_day`, ambos de 1 a 31)
- `GET /api/cards`: os três cartões, com dias nulos quando não cadastrados; `PUT /api/cards/{payment_method}`

- [x] Testes de domínio: as quatro linhas da tabela do spec; dezembro para janeiro; fechamento 31 em fevereiro.
- [x] Testes da API: lista vazia de datas, gravação, troca, dia 0 e 32 recusados, "Pix" recusado com 422, acesso sem login recusado (`cards` entra na lista de caminhos do teste existente).
- [x] Ver falhar, implementar, ver passar.

## Tarefa 2: Cartões no site

**Arquivos:** criar `frontend/src/components/CardsDialog.tsx`, no padrão de `VoucherDialog.tsx`; alterar `frontend/src/api.ts` e `frontend/src/pages/finance/CardsTab.tsx`.

- [x] Botão "Fechamento e vencimento" no painel Cartões. O diálogo tem dois campos por cartão; um cartão com os dois vazios não é enviado, e com só um preenchido mostra erro.
- [x] Trocar a dica do painel: no site, use a data de vencimento; pelo bot, a fatura é calculada.
- [x] `npm test`, `npm run build` e conferência visual no navegador, em tela larga e de celular.

## Tarefa 3: Rascunho e confirmação

**Arquivos:** criar `app/bot/drafts.py` e `tests/test_drafts.py`; alterar `app/persistence/models.py`, `app/persistence/repository.py`, `app/web/api.py` e a migração da tarefa 1.

**Consome:** `ParsedExpense`, `invoice_month`, `Card`.
**Produz:**

- modelo `ExpenseDraft` (tabela `expense_drafts`: `id` UUID, `user_id` BigInteger, `data` JSONB com o `ParsedExpense`, `created_at`)
- `repository.create_entry(db, data: EntryCreate) -> bool`, extraída de `create_entry` da API, que passa a usá-la. Para a persistência não importar a camada web, recebe `values: dict`, `settled` e `reimbursed`.
- `draft_id(update_id: int, chat_id: int, message_id: int) -> UUID` (UUID5)
- `DraftStore(engine: Engine)`, com métodos síncronos `create`, `get`, `set_category`, `set_payment`, `confirm` e `cancel`, todos filtrados por `user_id`. `get` e as alterações devolvem `Preview` (gasto e vencimento, se houver). Exceções: `DraftNotFound`, `DraftIncomplete` e `CardNotConfigured`.

- [x] Testes, com o banco `_test`:
  - Pix cria lançamento único, na data da compra e pago
  - cartão em 3x cria parcelado no mês da fatura, pendente, com o valor da parcela
  - boleto e "Outro" ficam pendentes; Alelo fica pago
  - terceiro fica com `person` e sem reembolso
  - confirmar duas vezes, em sequência e em duas threads, cria um lançamento só
  - `create` repetido com o mesmo id mantém um rascunho e não desfaz uma edição
  - cartão sem datas levanta `CardNotConfigured` e mantém o rascunho; após o cadastro, confirma
  - sem categoria ou pagamento levanta `DraftIncomplete`
  - outro usuário recebe `DraftNotFound`
  - categoria que não é de gasto é recusada
  - rascunho com mais de 30 dias é apagado no próximo `create`
- [x] Ver falhar, implementar com `SELECT ... FOR UPDATE` no rascunho, ver passar.

## Tarefa 4: Botões no Telegram

**Arquivos:** criar `app/bot/keyboards.py`; alterar `app/bot/handlers.py`, `app/bot/replies.py`, `app/bot/__main__.py`, `tests/test_bot.py`.

**Consome:** `DraftStore`. **Produz:** `build_dispatcher(allowed_user_ids, interpreter=None, drafts=None)`.

- `CallbackData` do aiogram com ação, id e índice da opção, dentro do limite de 64 bytes do Telegram.
- A allowlist passa a cobrir também `callback_query`, pela mesma função.
- Chamadas ao `DraftStore` em `asyncio.to_thread`, porque o SQLAlchemy usado é síncrono.
- Todo toque recebe `callback.answer()`. "Message is not modified" é ignorado; `SQLAlchemyError` vira aviso.
- Resultados: "✅ Salvo" com o resumo e a data em que conta; "Cancelado. Nada foi salvo."
- `HELP_REPLY` e as demais respostas deixam de dizer que nada é salvo.

- [x] Testes, com `DraftStore` falso: botões certos em cada estado; opções de pagamento e categoria; Editar e voltar; confirmar; cancelar; rascunho inexistente; cartão sem datas; banco fora do ar; toque de desconhecido ignorado; `callback_data` com no máximo 64 bytes.
- [x] Um teste de ponta a ponta com `DraftStore` e banco reais: mensagem, toque e lançamento gravado.
- [x] Ver falhar, implementar, ver passar.

## Tarefa 5: Docker e documentação

- `docker-compose.yml`: o `bot` recebe `DATABASE_URL` e espera o `app` ficar saudável, porque é o `app` que roda as migrações.
- `README.md`: cadastro dos cartões, uso dos botões, regra de pago e pendente, e o bot agora depende do banco.
- `docs/todos.md`: marcar a fase 5. `docs/briefing.md`: conferir se a etapa do Telegram continua correta.

## Verificação

1. Testes em paralelo: grupo com banco (um processo, porque todos usam o mesmo `_test`), grupo sem banco, e frontend. Depois, `ruff check` e `ruff format --check`.
2. **Backup do banco com `pg_dump` antes de atualizar os contêineres**, porque a migração roda sobre os dados reais. Ela só cria duas tabelas. O arquivo fica fora do Git, já coberto por `*.sql`.
3. Reconstruir `app` e `bot`, e conferir a saúde e os logs.
4. Teste real, com você: cadastrar os cartões, enviar "mercado 50 no pix" e "tênis 300 em 3x no nubank", confirmar e ver no site; depois, apagar os lançamentos de teste no site.
