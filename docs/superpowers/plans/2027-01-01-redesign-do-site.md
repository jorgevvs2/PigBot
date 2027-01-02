# Redesign do site: plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development ou superpowers:executing-plans para executar tarefa por tarefa. Os passos usam caixas (`- [ ]`).

**Objetivo:** deixar o site igual às telas 01 a 43 do Figma, no computador e no celular, claro e escuro, com as regras de dinheiro que o design exige.

**Arquitetura:** primeiro o servidor passa a calcular o que as telas mostram (`app/domain/`), somando campos novos à API sem tirar os antigos. Depois o site troca a casca e cada página, uma por vez. A demonstração passa a usar os números das telas, o que permite comparar cada página com o PNG. No fim, o código antigo sai.

**Tecnologias:** FastAPI, SQLAlchemy, Alembic, Pydantic, pytest; React 19, TypeScript, Vite, React Router, TanStack Query, Vitest. CSS puro, sem biblioteca de componentes.

**Spec:** `pigbot-design/LEIA-ME.md` e `pigbot-design/docs/1-telas.md` a `5-o-que-falta-no-site.md`. Figma: arquivo `DWMwjbsk3Utwgz4rJfpyW4`, página "Telas finais"; o link recebido abre a tela 19 (`98:1742`).

## Decisões do Jorge (01/01/2027)

1. **Histórico:** recalcular tudo. Uma regra só para todos os meses, mesmo que os já fechados mudem.
2. **Categorias:** reduzir para as do design, convertendo os lançamentos existentes.
3. **Telas 19 a 43:** aprovadas. Valem como finais, apesar de o pacote ainda dizer "proposta".

## Para confirmar na revisão deste plano

O design não resolve estes pontos. O plano segue com a coluna "Adotado".

| Ponto | Adotado |
|---|---|
| Destino das 19 categorias | Tabela da Tarefa 2. Além das 6, ficam **Educação** (está na tela 16) e **Outras** (o Figma tem a cor "Categoria/Outras") |
| Ícones de Educação e Outras | Não estão em `assets/icones/`. Educação: exportar do Figma (tela 16, `65:6881`). Outras: `pontos.svg` até a Sâmylla indicar outro |
| "Novo lançamento" não tem data, número de parcelas nem dia do fixo | Acrescentar "Quando foi?" e, conforme o tipo, "Em quantas vezes?" e "Quantas já foram pagas?", no estilo dos outros campos. Em parcelado, o valor é o de cada parcela, como hoje |
| Não há tela para cadastrar salário | Mesmo painel, com título "Adicionar salário" e os campos valor, nome e dia. Abre pelo Início vazio e pela aba Receitas |
| Formas de pagamento fora das 6 das telas | Dinheiro, Boleto e Transferência também aparecem como fichas. "Outro" só ao editar um lançamento que já o usa |
| "Editar vale" não tem tela | Painel com os campos do `VoucherDialog` atual |
| Importar e Exportar | Continuam só em JSON, como manda `2-regras.md`. Período, conteúdo e formato da tela 40 não aparecem |
| Investimentos | Os registros ficam como estão no banco; o saldo investido é somado em "Sem meta" |
| Alelo fora de Mercado ou sem saldo | O formulário do site recusa com o texto do protótipo. O bot e a API não bloqueiam |
| Cartões criados no site | O bot continua reconhecendo só Itaú, Mercado Pago e Nubank. Fica como pendência em `docs/todos.md` |
| Sobra anterior ao primeiro lançamento | Começa em zero. Para informar outra, lance "Dinheiro extra" no primeiro mês |

## Restrições globais

- Dinheiro é `Decimal` no Python e texto na API. No site, `Number` só para exibir.
- Os cálculos ficam em `app/domain/`. Exceção no site: prévia enquanto a pessoa digita e soma do que está filtrado na tela, em centavos inteiros.
- O LLM nunca grava direto: validação Pydantic e confirmação da pessoa continuam.
- Testes obrigatórios para validação e idempotência. Código em inglês; textos em português. As variáveis CSS mantêm os nomes de `tokens.css`, para comparar com o pacote.
- `uv` para dependências. Nada de segredos nem planilhas reais em commits.
- Se houver diferença: `2-regras.md` vale para cálculo e comportamento, o PNG para aparência, o protótipo para movimento, hover, outras larguras e acessibilidade.
- O protótipo é estudo: não copiar os números de `dados.js` nem o "hoje é dia 18" para o site. Só a demonstração usa esses dados.
- Não inventar ícones, ilustrações nem variações do porquinho.
- Larguras: computador a partir de 1140 px, intermediária de 820 a 1139 px, celular até 819 px. `--u: clamp(.76px, min(100vw / 1440, 100dvh / 780), 1.4px)`.
- Painéis em `<dialog>` com 520 px à direita; no celular sobem de baixo. Fecham com Esc, "Fechar" e toque fora. Toque mínimo de 44 px. Foco visível de 3 px.
- Situação e categoria sempre com texto, nunca só cor. Com "reduzir movimento", nada anima e os valores aparecem prontos.
- `pigbot-design/` está no `.gitignore`, e o CI recusa arquivos ignorados: nunca dar `git add -f`. A pasta não existe em worktrees; lá, use o caminho absoluto `d:\codes\PigBot\pigbot-design`.

## Foco da revisão

1. **Compra no cartão perto da virada do mês, parcelada ou com parte já paga:** cada parcela conta uma vez no dinheiro e aparece na fatura certa (Tarefa 3).
2. **Último dia do mês, mês sem renda e saldo negativo:** "por dia" e humor não dividem por zero nem mostram valor sem sentido (Tarefa 6).
3. **Botões antigos do Telegram com categoria extinta:** continuam funcionando, convertidos (Tarefa 2).
4. **Servidor em UTC às 22h do Brasil:** "hoje", salário e vencimento usam America/Sao_Paulo (Tarefa 6).
5. **Importar um backup antigo, com as 19 categorias:** converte e não duplica (Tarefa 2).

## Estrutura de arquivos

**Servidor, novos:** `app/clock.py` (hoje no Brasil), `app/domain/money.py` (dinheiro que temos), `app/domain/invoices.py` (faturas), `app/domain/bills.py` (contas do mês), `app/domain/insights.py` (humor e frases), `app/domain/year.py` (página Ano), três migrações.

**Servidor, alterados:** `enums.py`, `cards.py`, `schedule.py`, `summary.py`, `models.py`, `repository.py`, `api.py`, `schemas.py`, `backup.py`, `importer.py`, `bot/`, `parsing/`, `tools/demo*.py`.

**Site, em `frontend/src/`:**

| Caminho | Responsabilidade |
|---|---|
| `styles/tokens.css`, `base.css`, `parts.css` e um CSS por página | Substituem `styles.css` |
| `assets/` | Cópia dos ícones, logo, estampa, relevo, céu e partes do porquinho |
| `shell/` | `Header`, `MobileNav`, `Footer`, `BackToTop`, `Logo`, `ThemeToggle`, `MoreMenu` |
| `ui/` | `SidePanel`, `SelectMenu`, `Chips`, `MoneyInput`, `MoneyText`, `CategoryIcon`, `StatusPill`, `EntryRow`, `EmptyState` |
| `pigbot/` | `engine.ts`, `PigbotWindow.tsx`, `moods.ts`, `coin-sound.ts` |
| `cards/` | `Card3D.tsx`, `CardStack.tsx`, `MiniCard.tsx`, `colors.ts` |
| `panels/` | Um arquivo por painel lateral |
| `pages/home/`, `ledger/`, `cards/`, `goals/`, `year/`, `LoginPage.tsx` | Uma pasta por página |

---

## Fase 0: preparação

### Tarefa 1: base, decisão e cópia de segurança

**Arquivos:** criar `docs/decisions/0008-redesign-e-regras-de-dinheiro.md`; alterar `CLAUDE.md` e `docs/todos.md`.

- [ ] **Passo 1:** terminar e juntar `feat/newest-entries-first` na `main`. Ela tem mudanças sem commit, e este plano depende de `occurred_on` e da migração `a8d4e6c1b527`. Não fazer commit delas sem o Jorge pedir.
- [ ] **Passo 2:** criar `feat/redesign` a partir da `main`. Só volta para a `main` no fim: cada push na `main` publica a demonstração.
- [ ] **Passo 3:** escrever a decisão 0008: as três decisões acima, a tabela "Adotado", a tabela de categorias e a fórmula do dinheiro. Registrar que ela substitui, na 0002, as regras "compra no cartão entra no mês de vencimento" e "o saldo não passa de mês", e a lista de categorias.
- [ ] **Passo 4:** em `CLAUDE.md`, trocar "Os cálculos do mês seguem a planilha" por "Os cálculos do mês seguem a decisão 0008" e acrescentar a seção Design do LEIA-ME, com `pigbot-design/` no lugar de `design/` e sem a frase sobre propostas. Em `docs/todos.md`, criar a "Fase 9: Redesign" com as tarefas deste plano e a pendência dos cartões novos no bot.
- [ ] **Passo 5:** commit `docs: record the redesign decisions`.

**Antes de aplicar as migrações no banco de uso** (só na Tarefa 22): exportar o JSON pelo site e rodar `pg_dump`. A redução de categorias não tem volta pelo Alembic.

---

## Fase 1: regras no servidor

### Tarefa 2: categorias do design

**Arquivos:** alterar `app/domain/enums.py`, `app/backup.py`, `app/importer.py`, `app/bot/handlers.py`, `app/parsing/prompt.py`, `app/parsing/cases.json`, `tools/demo_data.py`, `frontend/src/pages/finance/IncomeTab.tsx` (se citar categoria extinta); criar `migrations/versions/b2f7c1d9e034_design_categories.py`; testes em `tests/test_domain.py`, `test_backup.py`, `test_bot.py`, `test_migration_categories.py`.

**Produz:** `Category` de gasto com `HOME="Casa"`, `GROCERIES="Mercado"`, `TRANSPORT="Transporte"`, `LEISURE="Lazer"`, `PETS="Pets"`, `HEALTH="Saúde"`, `EDUCATION="Educação"`, `OTHER="Outras"`, nesta ordem em `EXPENSE_CATEGORIES`; `RETIRED_CATEGORIES: dict[str, Category]`; `current_category(name: str, payment_method: str | None = None) -> str`.

| Antes | Depois |
|---|---|
| Moradia, Energia e água, Internet e telefone, Casa e decoração, Investimento para Casa | Casa |
| Mercado | Mercado |
| Alimentação, Delivery, Lazer, Jogos, Assinaturas, Viagem | Lazer |
| Transporte | Transporte |
| Gatas | Pets |
| Saúde | Saúde |
| Educação | Educação |
| Compras pessoais, Presentes, Reserva de emergência, Outros | Outras |

Qualquer uma delas paga com **Alelo** vira Mercado: no design, o vale só serve para alimentação. Receitas usam Salário e Outras. Metas, "Guardado sem meta" e "Investimentos" não mudam.

- [ ] **Passo 1: testes que falham**

```python
@pytest.mark.parametrize(
    ("old", "method", "new"),
    [
        ("Energia e água", "Boleto", "Casa"),
        ("Delivery", "Nubank", "Lazer"),
        ("Delivery", "Alelo", "Mercado"),
        ("Gatas", None, "Pets"),
        ("Presentes", "Pix", "Outras"),
        ("Meta: Casa", None, "Meta: Casa"),
        ("Saúde", "Pix", "Saúde"),
    ],
)
def test_retired_categories_become_the_ones_of_the_design(old, method, new) -> None:
    assert current_category(old, method) == new


def test_every_retired_category_has_a_destination() -> None:
    assert set(RETIRED_CATEGORIES.values()) <= set(EXPENSE_CATEGORIES)
```

Em `test_backup.py`, `test_importing_an_old_file_converts_categories_and_limits`: um arquivo com "Moradia" (limite 1000) e "Energia e água" (limite 200) resulta em lançamentos "Casa" e um limite `1200.00`; importar duas vezes deixa `created == 0` na segunda. Em `test_bot.py`, `test_old_category_button_still_works`: o botão com a opção "Gatas" salva "Pets". Em `test_migration_categories.py`, subir até `a8d4e6c1b527` em um banco de `scratch_database`, inserir um lançamento "Delivery" no Alelo, um limite de "Jogos" (50) e um de "Lazer" (100) e um rascunho com `data.category = "Gatas"`; subir até `b2f7c1d9e034` e conferir "Mercado", um só limite de "Lazer" de 150 e "Pets".

- [ ] **Passo 2:** `uv run pytest tests/test_domain.py tests/test_backup.py tests/test_bot.py tests/test_migration_categories.py`. Esperado: falhas pelos nomes novos.
- [ ] **Passo 3: implementar.** `current_category` devolve o próprio nome quando não há conversão. Migração em SQL puro, sem importar `app`: atualiza `entries.category` (kinds de gasto e receita), `expense_drafts.data->>'category'` e `category_limits`, somando os limites que se juntam. O downgrade levanta `NotImplementedError` com a instrução de restaurar o backup. `backup.py`, `importer.py` e o tratamento do botão no `handlers.py` passam os nomes por `current_category`; no importador, limites que se juntam são somados.
- [ ] **Passo 4:** reescrever as linhas de `category` em `prompt.py` com as 8 categorias e as palavras da tabela; "Outras" se nenhuma servir. Ajustar `EXAMPLES`, `SPLIT_ANSWER` e os esperados em `cases.json`.
- [ ] **Passo 5:** rodar `uv run python -m app.parsing.benchmark` com o Ollama ligado e comparar com a `main`. Não pode piorar; se piorar, ajustar só as instruções. Se o modelo não estiver disponível, registrar que a medição ficou pendente, sem dá-la por feita.
- [ ] **Passo 6:** `uv run pytest` e lint passam. Commit `feat: reduce the categories to the ones of the design`.

### Tarefa 3: quando a compra conta e o dinheiro que temos

**Arquivos:** criar `app/domain/money.py`, `tests/test_money.py`; alterar `app/domain/cards.py`, `schedule.py`, `summary.py`.

**Produz:**

```python
# cards.py
def is_card(
    method: str | None,
) -> bool: ...  # verdadeiro para todo método que não está em PaymentMethod ou está em CARD_METHODS


# schedule.py
def counting_shift(entry: EntryLike) -> int: ...
def counted_occurrence(entry: EntryLike, month: date) -> date | None: ...


# money.py
@dataclass(frozen=True)
class MoneyMonth:
    month: date
    carried: Decimal  # sobra do mês anterior
    salary: Decimal  # já caiu
    salary_pending: Decimal  # a cair
    extra: Decimal
    saved: Decimal
    fixed: Decimal
    installments: Decimal
    single: Decimal
    by_category: dict[str, Decimal]
    forecast: bool  # mês que ainda não começou
    # propriedades: received = salary + extra; spent = fixed + installments + single;
    # balance = carried + received - saved - spent


def money_timeline(
    entries, settled: Settled, until: date, today: date
) -> dict[date, MoneyMonth]: ...
def voucher_month(rules, credits, entries, month: date, today: date) -> VoucherMonth | None: ...


# VoucherMonth: carried, credit, credit_received, credit_day, spent, balance
```

**Regras:**

- `start_month` continua sendo o mês da fatura, então o bot, o backup e as faturas não mudam. `counting_shift` diz quantos meses a compra veio antes da primeira fatura: `months_between(first_day(occurred_on), add_months(start_month, -paid_before))`, nunca negativo. É 0 se não for gasto no cartão ou se `occurred_on` for desconhecido; nesse caso a compra conta no mês da fatura.
- `counted_occurrence(entry, month)` devolve o mês da agenda que conta em `month`, ou `None`. Confirmações e reembolsos continuam gravados por esse mês da agenda.
- Todo gasto do mês desconta desde o dia 1, pago ou não. Compras de terceiros e no Alelo ficam fora.
- Receita conta quando a data dela é `<= today`, sem confirmação. Em mês futuro conta tudo, com `forecast=True`, e a sobra que ele recebe é a do mês atual com os salários que faltam.
- `saved` é aporte mais aplicação, menos resgate, só os confirmados. `OPENING_BALANCE` e `YIELD` não mexem no dinheiro do mês.
- A linha do tempo começa no primeiro mês com algo que conta, com sobra 0.
- Alelo: o crédito entra no dia `credit_day`, sem olhar `received`; o valor ajustado de um mês continua valendo; toda compra desconta na hora.
- `summarize_month` não muda: a importação da planilha ainda confere os totais com ela.

- [ ] **Passo 1: testes que falham**, com o `FakeEntry` de `test_domain.py` movido para `tests/fakes.py`:

```python
OCT, NOV, DEC = date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)
TODAY = date(2026, 10, 18)


def test_card_purchase_counts_when_it_is_made() -> None:
    bought = FakeEntry(
        EntryKind.SINGLE,
        Decimal("90"),
        start_month=NOV,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    assert counted_occurrence(bought, OCT) == NOV
    assert counted_occurrence(bought, NOV) is None


def test_each_installment_counts_once() -> None:
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("50"),
        start_month=NOV,
        total_months=3,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    months = [add_months(date(2026, 9, 1), n) for n in range(6)]
    assert [m for m in months if counted_occurrence(bought, m)] == [OCT, NOV, DEC]


def test_installments_paid_before_keep_the_same_shift() -> None:
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("50"),
        start_month=NOV,
        total_months=5,
        paid_before=2,
        payment_method="Nubank",
        occurred_on=date(2026, 8, 10),
    )
    assert counting_shift(bought) == 1
    assert counted_occurrence(bought, OCT) == NOV


def test_boleto_counts_when_it_is_due() -> None:
    bill = FakeEntry(
        EntryKind.SINGLE,
        Decimal("90"),
        start_month=NOV,
        payment_method="Boleto",
        occurred_on=date(2026, 10, 10),
    )
    assert counted_occurrence(bill, NOV) == NOV
```

Mais estes, cada um com valores exatos:
`test_money_of_the_design`: sobra 420, salário 3800 no dia 5, extra 300, guardado 200 e gastos 2860 dão `balance == 1460`, com um segundo salário de 2400 no dia 20 em `salary_pending`;
`test_salary_enters_on_its_day`: no dia 19 não conta, no dia 20 conta;
`test_what_is_left_goes_to_the_next_month`;
`test_future_month_expects_every_salary`;
`test_other_people_and_voucher_stay_out`;
`test_accumulated_money_does_not_leave_the_month`;
`test_voucher_credit_enters_alone`: sobra 92, crédito 600 e gastos 280 dão 412.

- [ ] **Passo 2:** `uv run pytest tests/test_money.py`. Esperado: falha de importação.
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** `uv run pytest tests/test_money.py tests/test_domain.py` passa.
- [ ] **Passo 5:** commit `feat: compute the money we have`.

### Tarefa 4: cartões cadastráveis e faturas

**Arquivos:** criar `app/domain/invoices.py`, `migrations/versions/c6a3e8f2b751_cards_and_invoices.py`, `tests/test_invoices.py`; alterar `models.py`, `repository.py`, `api.py`, `schemas.py`, `cards.py`, `app/bot/drafts.py`, `tests/test_api.py`.

**Produz:**

```python
class CardColor(StrEnum):
    ORANGE = "orange"
    BLUE = "blue"
    YELLOW = "yellow"
    PURPLE = "purple"
    GREEN = "green"


class InvoiceStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    PAID = "paid"
    LATE = "late"


def invoice_dates(
    month: date, closing_day: int, due_day: int
) -> InvoiceDates: ...  # closes_on, due_on
def invoice_status(
    dates: InvoiceDates, paid_on: date | None, total: Decimal, today: date
) -> InvoiceStatus: ...
def invoice_progress(dates: InvoiceDates, closing_day: int, today: date) -> int: ...  # 0 a 100
def plan_purchase(
    kind: EntryKind, bought: date, card: CardDates | None
) -> tuple[date, int]: ...  # start_month, day
```

**Banco:** `cards` ganha `name` (80), `bank` (80), `color` e `inactive_since: date | None`; `closing_day` e `due_day` passam a aceitar nulo. `payment_method` continua a chave e não muda quando o nome muda. Nova tabela `invoice_payments(payment_method, month, paid_on)`, com chave `(payment_method, month)`. `settlements` e `reimbursements` ganham `settled_on: date | None`.

**Migração:** Itaú laranja, Mercado Pago amarelo, Nubank roxo. Cria a linha, sem datas, do cartão que tem lançamentos mas não estava cadastrado. Marca como paga, com `paid_on` no vencimento, toda fatura de mês anterior ao da migração com ao menos uma compra confirmada.

**API:**

| Rota | Corpo ou resposta |
|---|---|
| `GET /cards` | `CardOut[]`: `payment_method, name, bank, color, closing_day, due_day, inactive_since` |
| `POST /cards` | `id: UUID, name, bank, color, closing_day, due_day`; a chave é o nome, ou `nome 2` se ocupado |
| `PUT /cards/{payment_method}` | os mesmos campos, sem `id`; 404 se não existe |
| `PUT /cards/{payment_method}/active` | `{"active": bool}` |
| `GET /cards/{payment_method}/entries` | compras de um cartão, também inativo |
| `PUT /invoices/{payment_method}/{month}` | `{"paid": bool}`, idempotente, guarda a primeira data |

`payment_method` em `EntryData` passa a `str`; a API aceita os de `PaymentMethod` ou um cartão existente, com "Esta forma de pagamento não existe." (422). `POST /cards` guarda o `id` em `cards.request_id` (único), para o mesmo envio não criar dois.

**Regras:** fecha quando `today >= closes_on`, porque a compra do dia do fechamento já é da próxima. Paga vence qualquer outra situação. Atrasada quando `today > due_on`, sem pagamento e com total maior que zero. Mudar fechamento ou vencimento só vale para compras novas.

- [ ] **Passo 1: testes que falham**

```python
@pytest.mark.parametrize(
    ("closing", "due", "paid_on", "expected"),
    [
        (23, 30, None, InvoiceStatus.OPEN),
        (15, 22, None, InvoiceStatus.CLOSED),
        (18, 25, None, InvoiceStatus.CLOSED),  # fecha hoje
        (8, 15, date(2026, 10, 14), InvoiceStatus.PAID),
        (8, 15, None, InvoiceStatus.LATE),
        (11, 18, None, InvoiceStatus.CLOSED),  # vence hoje, ainda não atrasou
    ],
)
def test_invoice_status(closing, due, paid_on, expected) -> None:
    dates = invoice_dates(date(2026, 10, 1), closing, due)
    assert invoice_status(dates, paid_on, Decimal("10"), date(2026, 10, 18)) is expected


def test_empty_invoice_is_never_late() -> None: ...  # total 0, vencida: CLOSED
def test_progress_of_the_design() -> None: ...  # fecha dia 23, hoje 18/10: 83
def test_invoice_that_is_due_the_month_after_it_closes() -> None: ...  # fecha 28, vence 5
```

Em `test_api.py`: `test_adding_the_same_card_twice_keeps_one`; `test_renaming_a_card_keeps_its_purchases`; `test_inactive_card_keeps_its_history_and_can_return`; `test_paying_an_invoice_is_idempotent_and_reversible`; `test_unknown_payment_method_is_refused`; `test_purchase_on_a_new_card_is_accepted`.

- [ ] **Passo 2:** rodar e ver falhar.
- [ ] **Passo 3:** implementar. `drafts.py` passa a usar `plan_purchase`, sem mudar o comportamento; cartão sem datas continua levantando `CardNotConfigured`.
- [ ] **Passo 4:** `uv run pytest` passa; `uv run alembic downgrade -1` seguido de `upgrade head` funciona em um banco de teste.
- [ ] **Passo 5:** commit `feat: manage cards and their invoices`.

### Tarefa 5: metas com origem, conta e valor por mês

**Arquivos:** criar `migrations/versions/d9b4f6a1c872_savings_origin.py`; alterar `models.py`, `schemas.py`, `api.py`, `backup.py`, `tests/test_api.py`, `tests/test_backup.py`.

**Produz:** `Entry.saved_from: str | None` (de onde saiu); a conta em que está usa o `payment_method` do próprio lançamento, com "Dinheiro" exibido como "Dinheiro em casa". "Dinheiro acumulado" é `kind="opening_balance"`, sem `saved_from`. `Goal.monthly: Decimal | None`.

`GoalOut` ganha `monthly, remaining, percent, months_left`. `GoalsOut` ganha `accounts: [{account: str | None, total}]` e `history: [{entry_id, date, goal, saved_from, account, amount}]`, do mais novo para o mais antigo. `without_goal` e `total` passam a incluir `invested_balance`. Conta desconhecida vem como `null` e o site escreve "Não informado".

**Regras:** `months_left = ceil(remaining / monthly)`; nulo sem `monthly` ou sem alvo; 0 quando completa. `percent` vai de 0 a 100, arredondado. `saved_from` só vale em `contribution`. Excluir a meta já move o dinheiro para "Guardado sem meta".

- [ ] **Passo 1: testes que falham:** `test_goal_forecast_rounds_up` (faltam 1800, 200 por mês: 9; 1801: 10); `test_saved_money_tells_where_it_came_from_and_where_it_is`; `test_accumulated_money_is_saved_without_leaving_the_month`; `test_investments_appear_without_a_goal` (saldo inicial 20, aplicação 300, resgate 100: 220 em "Sem meta"); `test_saved_from_is_refused_in_expenses`; em `test_backup.py`, `test_savings_origin_and_monthly_survive_a_round_trip` (campos `savedFrom` e `monthly`, opcionais na leitura).
- [ ] **Passo 2:** rodar e ver falhar. **Passo 3:** implementar. **Passo 4:** `uv run pytest` passa.
- [ ] **Passo 5:** acrescentar também ao backup os cartões (`cards`) e as faturas pagas (`invoicePayments`), opcionais na leitura, com teste de ida e volta. `replace=true` também apaga essas tabelas.
- [ ] **Passo 6:** commit `feat: record where the savings come from and are kept`.

### Tarefa 6: API do mês

**Arquivos:** criar `app/clock.py`, `app/domain/bills.py`, `app/domain/insights.py`, `tests/test_insights.py`, `tests/test_bills.py`; alterar `api.py`, `schemas.py`, `tests/test_api.py`, `pyproject.toml` (`uv add tzdata`).

**Produz:** `clock.local_today() -> date`, em America/Sao_Paulo, usado como dependência do FastAPI (`Today = Annotated[date, Depends(local_today)]`). Usá-lo também em `backup.py`.

`MonthOut` ganha, sem perder os campos atuais:

```python
today: date
money: MoneyOut  # os campos de MoneyMonth, mais received, spent, balance e mood
salaries: list[SalaryOut]  # entry_id, description, amount, due_date, received
movements: list[MovementOut]  # o que conta no mês: OccurrenceOut + settle_month, charged_on
spending: list[SpendingOut]  # category, spent, limit, remaining
kinds: list[KindTotalOut]  # kind, total, count, examples (até 3 nomes)
invoices: list[
    InvoiceOut
]  # card, month, status, closes_on, due_on, paid_on, progress, total, ours, others, entries
vale: VoucherMonthOut | None
upcoming_installments: list[MonthAmountOut]  # os 3 meses seguintes
receivables: list[
    ReceivableOut
]  # entry_id, settle_month, person, description, payment_method, amount, received, received_on
bills: list[
    BillOut
]  # key, kind ("fixed" ou "invoice"), name, category, card, due_on, paid, paid_on, amount, late
remarks: list[RemarkOut]  # kind, category, amount, month; no máximo 3
```

Rotas novas: `POST /expenses` com `id, kind, description, category, payment_method, amount, occurred_on, total_months, paid_before, person`, em que o servidor calcula `start_month` e `day` com `plan_purchase`; `PUT /limits` com `{"limits": {categoria: valor ou null}}`, gravado de uma vez. Cartão sem datas: 422 "Informe o fechamento e o vencimento deste cartão antes de lançar."

**Regras:**

- `EntryData` passa a aceitar `occurred_on` em gasto fixo **no cartão**: é a primeira cobrança. Assim "Streaming, dia 10" conta no mês da cobrança e aparece na fatura certa.
- `bills`: gastos fixos fora de cartão, mais as faturas com total maior que zero. Ordem: atrasadas, próximas pela data, pagas. No mês atual entram também as não pagas de meses anteriores.
- `receivables`: tudo que falta receber até o mês, mais o que foi recebido nele.
- `mood`, com `ratio = balance / received`: `balance <= 0` é `scared`; até 10%, `sad`; até 25%, `neutral`; até 60%, `calm`; acima, `happy`. Sem renda e sem gastos: `calm`. Sem renda e com gastos: divide pela sobra anterior.
- `remarks`: pesos e condições de `frasesDoMes` (`prototipo/js/app.js`), ordenados pelo peso. `kind`: `over_limit`, `near_limit`, `per_day`, `out_of_money`, `less_than_before`, `more_than_before`, `month_closed`. O texto é montado no site.
- "Por dia" divide por `max(1, último dia − hoje)` e arredonda para baixo.

- [ ] **Passo 1: testes que falham**

```python
@pytest.mark.parametrize(
    ("balance", "received", "carried", "spent", "mood"),
    [
        ("1460", "4100", "420", "2860", "calm"),
        ("180", "4100", "0", "3920", "sad"),
        ("410", "4100", "0", "3690", "sad"),  # exatamente 10%
        ("0", "4100", "0", "4100", "scared"),
        ("-5", "4100", "0", "4105", "scared"),
        ("0", "0", "0", "0", "calm"),
        ("100", "0", "1000", "900", "sad"),  # só a sobra anterior
        ("3000", "4100", "0", "1100", "happy"),
    ],
)
def test_mood(balance, received, carried, spent, mood) -> None: ...


def test_daily_amount_of_the_design() -> None: ...  # 1460 em 18/10: 112
def test_daily_amount_on_the_last_day() -> None: ...  # 31/10: o saldo inteiro, sem dividir por zero
def test_at_most_three_remarks_by_weight() -> None: ...
def test_paying_a_bill_does_not_change_the_money(client) -> None: ...
def test_late_bills_come_first(client) -> None: ...
def test_unpaid_invoice_of_last_month_is_still_listed(client) -> None: ...
def test_server_decides_the_invoice_of_a_card_purchase(client) -> None: ...
def test_sending_the_same_expense_twice_keeps_one(client) -> None: ...
def test_limits_are_saved_together_or_not_at_all(client) -> None: ...
def test_today_is_the_brazilian_day() -> None: ...  # 2026-10-19T01:00Z ainda é dia 18
```

- [ ] **Passo 2:** rodar e ver falhar. **Passo 3:** implementar. **Passo 4:** `uv run pytest` e lint passam.
- [ ] **Passo 5:** commit `feat: answer everything the new pages show`.

### Tarefa 7: API do ano

**Arquivos:** criar `app/domain/year.py`, `tests/test_year.py`; alterar `api.py`, `schemas.py`.

**Produz:** `GET /years/{year}/overview -> YearOverviewOut`:

```python
carried: Decimal
received: Decimal
spent: Decimal
saved: Decimal
balance: Decimal
average: Decimal  # gasto até hoje ÷ meses decorridos
most_expensive: MonthAmountOut | None
cheapest: MonthAmountOut | None  # só meses fechados
installment_share: int
receivable: Decimal
groups: list[
    GroupOut
]  # "income", "home", "other": lines com name, icon, until_today, monthly, until_december, separate
months: list[YearMonthMoneyOut]  # MoneyMonth + state: "closed" | "current" | "forecast"
categories: list[...]  # category, total, percent, monthly
upcoming: list[...]  # 3 meses: month, free, committed
```

**Regras:** totais até hoje. `free` é salário esperado menos fixos e parcelas, sem a sobra. `home` são os fixos da categoria Casa; `other`, parcelas somadas e os demais fixos. O vale vem com `separate=True` e fora da soma. Linha que ainda não caiu usa o valor do lançamento em `monthly`. Ano passado usa 12 meses; ano futuro não tem média nem extremos. `icon` é um nome de `assets/icones/`, por palavra da descrição (energia, água, internet, academia, streaming), senão o da categoria.

- [ ] **Passo 1: testes que falham:** `test_year_totals_stop_today`; `test_extremes_ignore_the_current_month`; `test_voucher_is_shown_but_not_added`; `test_next_months_cross_the_year` (em outubro: novembro, dezembro, janeiro); `test_free_money_ignores_what_is_left` (6200 − 1910 = 4290); `test_year_without_entries` (sem divisão por zero, listas vazias).
- [ ] **Passos 2 a 4:** ver falhar, implementar, `uv run pytest` passa.
- [ ] **Passo 5:** commit `feat: answer the year page`.

### Tarefa 8: demonstração com os números das telas

**Arquivos:** reescrever `tools/demo_data.py`; alterar `tools/demo.py`, `tests/test_demo.py`, `frontend/src/demo.ts` (`DEMO_TODAY = "2026-10-18"`) e `demo.test.ts`.

A demonstração vira a referência de comparação. Base: `pigbot-design/prototipo/js/dados.js`.

- [ ] **Passo 1: testes que falham**

```python
def test_october_matches_the_design(recorded) -> None:
    month = recorded["months/2026-10"]
    money = month["money"]
    assert [money[k] for k in ("carried", "salary", "extra", "saved", "spent", "balance")] == [
        "420.00",
        "3800.00",
        "300.00",
        "200.00",
        "2860.00",
        "1460.00",
    ]
    assert {c["category"]: c["spent"] for c in month["spending"] if c["spent"] != "0.00"} == {
        "Casa": "1210.00",
        "Mercado": "540.00",
        "Transporte": "390.00",
        "Lazer": "310.00",
        "Pets": "230.00",
        "Saúde": "180.00",
    }
    assert {i["card"]: (i["total"], i["status"]) for i in month["invoices"]} == {
        "Itaú": ("640.00", "open"),
        "Mercado Pago": ("380.00", "closed"),
        "Nubank": ("520.00", "paid"),
    }
    assert month["vale"]["balance"] == "412.00"
    assert [m["amount"] for m in month["upcoming_installments"]] == ["430.00", "310.00", "180.00"]
```

- [ ] **Passo 2:** ver falhar.
- [ ] **Passo 3:** escrever os dados: Caio e Ana, salários nos dias 5 e 20, cartões (23/30, 15/22 e 8/15), limites, metas, origens, contas, um cartão inativo e o Alelo. `seed` e `record` substituem `local_today` por `TODAY` e gravam as rotas novas.
- [ ] **Passo 4:** onde `dados.js` se contradiz, valem os totais do teste e as faturas. Exemplos: Petiscos faz Pets somar 255 e não 230; Gasolina aparece nos dias 2 e 15. Completar os totais com compras pequenas. No Ano, Entrou, Saiu e Sobrou de cada mês seguem `ANO`; as linhas dos grupos podem diferir das telas, porque lá os fixos somam 1.342 e não 1.480.
- [ ] **Passo 5:** `uv run pytest tests/test_demo.py`, `npm test` e `npm run build:demo` passam. Commit `feat: use the numbers of the design in the demo`.

---

## Fase 2: base visual do site

**Como conferir cada tela, daqui em diante:** compilar a demonstração, gravar `demo.json` e abrir no navegador em 1440 × 780 e 390 × 844, claro e escuro. Comparar lado a lado com os PNG citados e as medidas de `especificacoes/`. Aceite: mesma ordem, textos, cores e fontes, com até 2 px de diferença nas caixas principais. Registrar no commit as telas conferidas e as diferenças que ficaram.

### Tarefa 9: cores, fontes, arte e casca

**Arquivos:** criar `styles/`, `assets/`, `shell/`, `theme.ts`, `theme.test.ts`, `routes.ts`, `routes.test.ts`; alterar `main.tsx`, `App.tsx`, `index.html`, `public/icon.svg`, `package.json`, `README.md`. Referência: telas 01 e 37 e a parte `topo`, `rodapé` e `voltar ao topo` de `prototipo/css/app.css`.

**Produz:** `useTheme(): { dark: boolean; toggle(origin: DOMRect): void }`; `PAGES: { path, name, shortName?, icon, activeIcon? }[]`; `pathOf(month, page)`; `redirectOf(section): string | null`; `<Icon name>` com os nomes de `assets/icones/`.

- [ ] **Passo 1: testes que falham**

```ts
test.each([
  ["lancamentos", "movimentacoes"],
  ["calendario", "movimentacoes"],
  ["receitas", "movimentacoes?aba=receitas"],
  ["reembolsos", "cartoes"],
  ["investimentos", "metas"],
])("old address %s goes to %s", (old, next) => expect(redirectOf(old)).toBe(next));

test("the theme survives a reload, and blocked storage does not break it", () => { /* localStorage que lança */ });
```

- [ ] **Passo 2:** `npm install @fontsource-variable/figtree @fontsource/bitcount-prop-single`, copiar `pigbot-design/assets/` para `src/assets/` (nomes dos arquivos iguais) e `tokens.css` para `src/styles/`. Acrescentar `--banco-azul: #2a62b8`, `--banco-azul-borda: #1b4282` e `--banco-azul-texto: #fff`, que só existem na tela 17.
- [ ] **Passo 3:** implementar a casca. Cabeçalho de 66 × `--u`; "Mais" com Importar, Exportar e Sair; no celular, menu fixo embaixo ("Movimentos") e botão de três pontos em **todas** as páginas. Rodapé com os textos da tela 01. Tema em `data-tema` no `<html>`, aplicado antes da primeira pintura; sem escolha salva, segue o aparelho. `theme-color` acompanha.
- [ ] **Passo 4:** rotas `/mes/:mes`, `/mes/:mes/movimentacoes`, `/cartoes/:cartao?`, `/metas`, `/ano`. Até cada página nova ficar pronta, a rota mostra a aba antiga dentro da casca nova. O aviso da demonstração e o link do repositório ficam logo abaixo do cabeçalho.
- [ ] **Passo 5:** na `README.md`, a seção de direitos do LEIA-ME: o repositório é público e a arte tem todos os direitos reservados. Não colocar a arte sob nenhuma licença do código.
- [ ] **Passo 6:** `npm test`, `npm run build` e conferência visual da casca. Commit `feat: new shell, colors and fonts`.

### Tarefa 10: peças de formulário e painéis

**Arquivos:** criar `ui/*`, `money-input.ts`, `money-input.test.ts`, `select-keys.ts`, `select-keys.test.ts`; alterar `format.ts`. Referência: telas 12, 15 e 28; `.listaP` e `menuProprio` no protótipo.

**Produz:**

```ts
<SidePanel title onClose placement="side" | "bottom" | "center">   // rodapé e faixa de erro via props
<SelectMenu label value options={{ value, label, art }[]} onChange />
<Chips label options value onChange multiple? />
<MoneyInput label value onChange error? />        // valor em texto decimal: "62.00"
<MoneyText value cents? />                        // "R$ 1.460"; cents mostra ",00"
<CategoryIcon category /> <StatusPill status /> <EntryRow ... /> <FieldError id text />
export function typeMoney(digits: string): string // "6200" -> "62.00"
export function roundMoney(value: string): string
export function addMoney(a: string, b: string): string
```

- [ ] **Passo 1: testes que falham:** `typeMoney("6200") === "62.00"`, `typeMoney("") === "0.00"`, `typeMoney("9999999999999")` limitado a 9.999.999.999,99 (máximo da API); `addMoney("0.10", "0.20") === "0.30"`; `addMoney("1460.00", "-62.00") === "1398.00"`; no `SelectMenu`, setas, Home, End e busca pela primeira letra escolhem o item certo.
- [ ] **Passo 2:** ver falhar. **Passo 3:** implementar. As telas mostram reais inteiros: `MoneyText` arredonda na exibição e deixa o valor exato no `title` e no leitor de tela. `SidePanel` usa `overflow: clip` e devolve o foco ao botão que o abriu. `SelectMenu` usa `popover="auto"` com `role="listbox"`.
- [ ] **Passo 4:** `npm test` passa; testar com teclado e com leitor de tela do sistema. Commit `feat: add the form pieces and side panels`.

### Tarefa 11: porquinho

**Arquivos:** criar `pigbot/engine.ts`, `PigbotWindow.tsx`, `moods.ts`, `moods.test.ts`, `coin-sound.ts`. Base: `prototipo/js/porquinho.js` e `janela()` em `app.js`.

**Produz:**

```ts
type Mood = "scared" | "sad" | "neutral" | "calm" | "happy";
export function goalMood(percent: number): Mood | "full";   // 15, 35, 55, 80, 99, 100
<PigbotWindow mood gauge={percent | undefined} ref={PigbotHandle} />
interface PigbotHandle { play(g: "wave" | "lose" | "celebrate"): void; dropCoin(): Promise<void>; }
```

- [ ] **Passo 1: teste que falha:** `goalMood` nos limites 0, 15, 16, 35, 36, 55, 56, 80, 81, 99 e 100.
- [ ] **Passo 2:** portar o motor para TypeScript, com as mesmas coordenadas e molas. Um `requestAnimationFrame` por janela, parado quando ela sai da tela, a aba fica oculta ou há "reduzir movimento". Remover ouvintes e áudio ao desmontar (`StrictMode` monta duas vezes). Os humores que não estão em uso carregam depois da página.
- [ ] **Passo 3:** conferir os cinco humores com a tela 43, a barriga com a tela 10 e as reações ao toque com o protótipo. Commit `feat: bring Pigbot to the site`.

### Tarefa 12: cartão 3D e pilha

**Arquivos:** criar `cards/*`, `cards/stack.test.ts`. Base: `liga3d`, `pilha`, `cartao` e `mini` em `app.js`; seções "cartões 3D" e "Alelo" do CSS.

**Produz:** `<Card3D card size="mini" | "full" label amount />`, `<CardStack cards front onPick />`, `<MiniCard color />`, `bringToFront(order: string[], id: string): string[]`, `CARD_COLORS` (cor, borda e texto dos cinco).

- [ ] **Passo 1: teste que falha:** `bringToFront(["a","b","c"], "a")` é `["b","c","a"]`; com id desconhecido, a ordem não muda.
- [ ] **Passo 2:** implementar, com texto escuro em laranja e amarelo e branco nos demais. Nome longo corta com reticências. A pilha aceita de 1 a 8 cartões.
- [ ] **Passo 3:** comparar com as telas 01, 05 e 06. Commit `feat: draw the cards`.

---

## Fase 3: páginas

Cada tarefa remove a aba antiga que substitui.

### Tarefa 13: Início

**Arquivos:** criar `pages/home/{HomePage,Hero,QuickEntry,SpendingDonut,KindBars,Remarks}.tsx`, `category-hints.ts`, `remark-text.ts` e testes; remover `OverviewTab.tsx`. Telas 01, 13 e 42.

**Consome:** `MonthOut` (Tarefa 6), `POST /expenses`. **Produz:** `guessCategory(text: string): string | null`; `remarkText(r: Remark, month: string): string`; `<CardPanel>` para a tela 13.

- [ ] **Passo 1: testes que falham:** `guessCategory("pizza com amigos") === "Lazer"`, `"gasolina"` é Transporte, `"racao"` e `"ração"` são Pets, `"xyz"` é `null`; `remarkText` para os sete tipos, com os textos exatos de `frasesDoMes`.
- [ ] **Passo 2:** implementar. A categoria se escolhe enquanto a pessoa escreve, até ela tocar em uma. No lançamento rápido aparecem as 6 das telas; no gráfico e na lista, Educação e Outras entram só quando têm gasto ou limite. Só a lista comanda a fatia em destaque.
- [ ] **Passo 3:** "Lançar gasto" gera o `id` ao começar a preencher e o mantém ao tentar de novo, para o reenvio não duplicar. Depois de salvar, só o número e a barra mudam.
- [ ] **Passo 4:** tocar em um cartão abre o painel da tela 13 no computador; no celular, traz o cartão para a frente com as compras abaixo. Ordem do celular: a de `1-telas.md`. Mês futuro mostra "Previsão".
- [ ] **Passo 5:** comparar 01, 13 e 42 nas quatro versões. Commit `feat: new home page`.

### Tarefa 14: Novo lançamento e edição

**Arquivos:** criar `panels/EntryPanel.tsx`, `SalaryPanel.tsx`, `panels/entry-form.ts`, `entry-form.test.ts`; remover `EntryDialog.tsx`, `AddEntry.tsx`. Telas 12, 15, 28 e 29.

**Produz:** `validateEntry(form): Partial<Record<Field, string>>`; `previewAfter(form, money, vale): { label: string; amount: string }`.

- [ ] **Passo 1: testes que falham:** sem valor, "Escreva quanto foi."; sem nome, "Escreva o que foi, para achar depois."; Alelo fora de Mercado, "O Alelo só vale para alimentação. Troque a categoria ou o cartão."; Alelo sem saldo, "O Alelo tem R$ 412. Use outro cartão ou um valor menor."; prévia de 62 sobre 1460 é "Depois dele, vamos ter" e 1398; de outra pessoa, continua 1460; dinheiro extra, "Com ele, vamos ter"; no Alelo, "Depois dele, o Alelo fica com".
- [ ] **Passo 2:** implementar. Erro embaixo do campo, foco no primeiro com problema, some ao corrigir. Falha ao salvar: faixa "Não deu para salvar", campos intactos, botão "Tentar de novo", mesmo `id`.
- [ ] **Passo 3:** editar usa o mesmo painel, com "Excluir" (pede confirmação) e, para fixos, "Encerrar em {mês}", como hoje. Tipos que o painel não oferece (aplicação, resgate, rendimento) abrem só com valor, nome, data e excluir, sem perder os demais campos.
- [ ] **Passo 4:** comparar 12, 15, 28 e 29. Commit `feat: new entry panel`.

### Tarefa 15: limites e contas do mês

**Arquivos:** criar `panels/LimitsPanel.tsx`, `BillsPanel.tsx`, `panels/due-text.ts`, `due-text.test.ts`; remover `AmountDialog.tsx`. Telas 16 e 36.

**Produz:** `dueText(bill, today): string`, `invoiceText(invoice, today): string`.

- [ ] **Passo 1: testes que falham:** "Venceu dia 16", "Vence em 4 dias, dia 22", "Vence amanhã, dia 19", "Vence hoje", "Paga no dia 5", "Paga" (data desconhecida), "Fecha em 5 dias, dia 23", "Venceu há 3 dias, dia 15", "Venceu há 1 dia, dia 17".
- [ ] **Passo 2:** implementar. Limites: uma linha por categoria, "Tirar limite" na que está em foco, total embaixo, salvar de uma vez com `PUT /limits`. Contas: marcar uma fatura usa `PUT /invoices`; uma conta fixa, `PUT /entries/{id}/settlements/{mês}`. O link do Início diz "1 conta a pagar", "4 contas a pagar" ou "Todas as contas pagas".
- [ ] **Passo 3:** comparar 16 e 36. Commit `feat: limits and bills panels`.

### Tarefa 16: Movimentações

**Arquivos:** criar `pages/ledger/{LedgerPage,Calendar,DayList,LedgerList}.tsx`, `panels/FiltersPanel.tsx`, `filters.ts`, `filters.test.ts`; remover `LedgerTab.tsx`, `CalendarTab.tsx`, `IncomeTab.tsx`, `EntryList.tsx`. Telas 02, 03, 04, 23, 30 e 31.

**Produz:** `matches(m: Movement, f: Filters): boolean`, `dotSize(amount: string): number` (`clamp(14 + min(v, 320) × 0,1, 16, 46)`), `dayTotals(movements)`.

- [ ] **Passo 1: testes que falham:** dentro do grupo vale qualquer opção, entre grupos todas; sem filtro, tudo passa; busca ignora maiúsculas e acentos; compra de outra pessoa não soma em "Saiu"; `dotSize` nos limites; "Falta receber" só traz reembolso pendente.
- [ ] **Passo 2:** implementar. Abre no calendário; buscar ou filtrar vai para a lista, e limpar volta à preferência. Semana começa no domingo. Filtros, aba e busca ficam no endereço, para o botão voltar funcionar. Compra de cartão sem data conhecida entra no dia do vencimento, com "Data da compra não informada".
- [ ] **Passo 3:** a linha aberta explica por que contou, com Editar e Excluir. A aba Receitas tem "Adicionar salário".
- [ ] **Passo 4:** comparar as seis telas. Commit `feat: new ledger page`.

### Tarefa 17: Cartões

**Arquivos:** criar `pages/cards/{CardsPage,CardsSummary,OpenCard,Invoice,UpcomingInstallments,Receivables,InactiveCards}.tsx`, `panels/CardPanel.tsx`, `VoucherPanel.tsx`; remover `CardsTab.tsx`, `RefundsTab.tsx`, `CardsDialog.tsx`, `VoucherDialog.tsx`, `Banks.tsx`. Telas 05 a 09, 17, 18, 34 e 35.

- [ ] **Passo 1:** resumo e pilha. O total soma só faturas, nunca o Alelo. Abrir um cartão muda o endereço (`/cartoes/:cartao`); "Todos os cartões", Esc e voltar retornam. Esc não sai da página quando há painel ou menu aberto.
- [ ] **Passo 2:** fatura em papel, clara também no modo escuro; Alelo com extrato e saldo. "Marcar fatura como paga" é contornado, cheio se Atrasada e oculto se Paga.
- [ ] **Passo 3:** parcelas, para receber (usa `settle_month` no reembolso), cartões inativos com "Ver compras" e "Reativar".
- [ ] **Passo 4:** painéis Adicionar e Editar com prévia ao vivo, cinco cores e "Compras feitas a partir do dia 12 entram na fatura seguinte.". Cartão sem datas mostra "Informe o fechamento e o vencimento" no lugar da situação.
- [ ] **Passo 5:** comparar as nove telas; para 34 e 35, usar um banco local com fatura vencida. Commit `feat: new cards page`.

### Tarefa 18: Metas

**Arquivos:** criar `pages/goals/GoalsPage.tsx`, `panels/SavePanel.tsx`, `GoalPanel.tsx`, `goal-forecast.ts`, `goal-forecast.test.ts`; remover `GoalsTab.tsx`, `InvestmentsTab.tsx`, `GoalDialog.tsx`. Telas 10, 14, 32 e 33.

**Produz:** `forecastText(remaining: string, monthly: string, month: string): string`.

- [ ] **Passo 1: testes que falham:** 1800 a 200 por mês, em 2026-10: "Guardando R$ 200 por mês, fica pronta em julho de 2027, daqui a 9 meses."; singular com 1 mês; faltando 0, "Meta completa. Conseguimos!"; valor por mês 0, texto vazio.
- [ ] **Passo 2:** implementar. Guardar envia `contribution` com `settled: true`, ou `opening_balance` para "Dinheiro acumulado". Recusas do protótipo: sem valor, meta completa, mais do que falta e mais do que o dinheiro que temos. A moeda só cai depois que o servidor confirma.
- [ ] **Passo 3:** excluir a meta pede confirmação e avisa que o dinheiro vai para "Sem meta". Meta sem alvo não mostra porcentagem.
- [ ] **Passo 4:** comparar as quatro telas. Commit `feat: new goals page`.

### Tarefa 19: Ano

**Arquivos:** criar `pages/year/{YearPage,GoodToKnow,Groups,MonthTiles,MonthTable,CategoryTiles,NextMonths,Timeline}.tsx`, `timeline.ts`, `timeline.test.ts`; remover `YearTab.tsx`, `Charts.tsx`. Tela 11.

**Produz:** `timelineScale(values: number[], onlyInstallments: boolean): { top: number; step: number }`.

- [ ] **Passo 1: testes que falham:** pico 3890 dá topo 5000 e passo 1000; só parcelas, passo 250; tudo zero não gera topo 0.
- [ ] **Passo 2:** implementar. Gráfico com setas do teclado, linha cheia até hoje e tracejada depois. Ano passado inteiro em linha cheia. No celular, cada caixa de grupo abre ao toque. A seta do ano mantém a página.
- [ ] **Passo 3:** comparar a tela 11 nas quatro versões. Commit `feat: new year page`.

---

## Fase 4: entrada, estados e movimento

### Tarefa 20: login, vazios, erro e menu Mais

**Arquivos:** reescrever `LoginPage.tsx`; criar `ui/EmptyState.tsx`, `ui/PatternBand.tsx`, `panels/{MorePanel,ImportPanel,ExportPanel,SignOutPanel}.tsx`, `empty.ts`, `empty.test.ts`; remover `BackupActions.tsx`, `LoadError.tsx`, `Cat.tsx`. Telas 19 a 27 e 37 a 41.

- [ ] **Passo 1: testes que falham:** `isBrandNew(month, entries, cards)` só é verdadeiro sem lançamentos e sem cartões; mês sem nada em conta com histórico mostra a tela 22, não a 21.
- [ ] **Passo 2:** login com "Mostrar" senha e mensagem única "Usuário ou senha não conferem. Tente de novo.", campos preservados e porquinho triste. Queda de conexão no login tem mensagem própria, para não parecer senha errada.
- [ ] **Passo 3:** vazios com os textos de `VAZIAS` e a estampa aprovada, sem mudar a opacidade. Erro ao carregar troca a página inteira e **nunca** mostra R$ 0; se já havia dados na tela, eles ficam e um aviso discreto aparece.
- [ ] **Passo 4:** importar mantém a conferência antes de gravar, "Substituir tudo" com backup automático e os avisos atuais, no desenho das telas 38 e 39: "São novos" é `created`; "Já estavam aqui" é `updated`; os possíveis repetidos têm aviso próprio. Exportar baixa o JSON. Sair pede confirmação.
- [ ] **Passo 5:** comparar as telas com banco vazio e servidor parado. Commit `feat: login, empty states and the more menu`.

### Tarefa 21: movimentos

**Arquivos:** reescrever `motion.ts` e `Splash.tsx`; criar `motion/{useCountUp,useArrivals,smooth-scroll}.ts`, `ui/Skeleton.tsx`, `motion.test.ts`; remover `CheckBurst.tsx`. Referência: `docs/4-movimentos.md`, com as durações exatas.

- [ ] **Passo 1: teste que falha:** com "reduzir movimento", `countUp` entrega o valor final na primeira chamada.
- [ ] **Passo 2:** todas as páginas: abertura de cerca de 1 s (só ao entrar, pula ao tocar), logo, entrada das partes só na primeira visita, troca de página em 150 ms, tema em círculo em 750 ms, voltar ao topo com anel, esqueleto no formato do conteúdo que só aparece se demorar mais de 300 ms.
- [ ] **Passo 3:** por página: dinheiro caindo gasto por gasto, gráfico em 1300 ms, voo do cartão (ida 900, volta 800), abertura em Cartões em 700 ms, moeda com som em Metas, números e linha do Ano.
- [ ] **Passo 4:** rolagem com inércia só na roda do mouse, sem atrapalhar trackpad, zoom e teclado. Não trazer de volta a etiqueta que se soltava do gasto.
- [ ] **Passo 5:** conferir com e sem "reduzir movimento". Commit `feat: add the motion of the design`.

### Tarefa 22: limpeza, revisão e entrada em uso

- [ ] **Passo 1:** remover `styles.css`, `Art.tsx`, `Hero.tsx`, `Panel.tsx`, `FinancePage.tsx`, as fontes antigas e os campos da API que ninguém mais lê (`summary`, `payments`, `people`, `invested`, `PUT /investments`, `GET /years/{year}`). Manter `summarize_month`, usado pelo importador. Buscar cada nome antes de apagar.
- [ ] **Passo 2:** bot: revisar `app/bot/replies.py`. A data mostrada para cartão é a da fatura; o texto não pode dizer que o gasto só conta lá. Testes atualizados.
- [ ] **Passo 3:** percorrer as 43 telas com `docs/1-telas.md` como lista, nas quatro versões, mais 820, 1000 e 1139 px. Testar só com teclado, contraste AA nos dois modos, zoom de 200%, nomes longos e valores de seis dígitos.
- [ ] **Passo 4:** `uv run pytest`, `uv run ruff check . && uv run ruff format --check .`, `npm test`, `npm run build` e `npm run build:demo` passam.
- [ ] **Passo 5:** atualizar `README.md`, `docs/briefing.md` e `docs/todos.md`. Commit e PR para a `main`, com capturas da demonstração.
- [ ] **Passo 6, com o Jorge:** exportar o JSON e rodar `pg_dump` do banco de uso; restaurar o dump em um banco temporário, aplicar as migrações lá e comparar os totais antes e depois. Só então aplicar no banco de uso. Conferir "Dinheiro que temos" com o saldo real e, se preciso, lançar a sobra inicial.

## Ordem e dependências

As tarefas 2 a 8 são em sequência. Depois da 8, a 9 vem primeiro; 10, 11 e 12 são independentes. 13 precisa das três; 14 e 15 precisam da 10; 16 da 14; 17 da 12 e da 15; 18 da 11; 19 só da 10. 20 a 22 fecham.
