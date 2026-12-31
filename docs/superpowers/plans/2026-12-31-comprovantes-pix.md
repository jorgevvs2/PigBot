# Comprovantes de Pix por foto: plano de implementação

> **Para quem executa:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development ou superpowers:executing-plans, tarefa por tarefa. Os passos usam caixas (`- [ ]`).

**Objetivo:** registrar um gasto enviando ao bot a foto de um comprovante de Pix.

**Arquitetura:** o bot baixa a foto para a memória e faz duas perguntas independentes ao Ollama: transcrição e extração. Um validador próprio só aceita o que aparece nas duas. O resultado vira um rascunho comum, com os botões atuais, e o ID da transação Pix impede registro repetido.

**Tecnologias:** Python 3.12, aiogram, aiohttp, Pydantic, SQLAlchemy, Alembic e Ollama com `qwen3.5:4b`. Nenhuma dependência nova.

**Spec:** [2026-12-31-comprovantes-pix-design.md](../specs/2026-12-31-comprovantes-pix-design.md)

## Restrições globais

- Dinheiro é sempre `Decimal`, nunca `float`.
- O LLM nunca persiste dados. A saída passa por Pydantic e pela confirmação da pessoa.
- Imagem e transcrição só na memória: nunca em disco, no banco ou no log. Erros são registrados só pelo tipo.
- Código e nomes em inglês; documentação e mensagens em português brasileiro.
- Legenda de até 200 caracteres. Pagamento sempre `PaymentMethod.PIX`.
- Sem data legível, recusar. Nunca assumir hoje.
- A validação de texto e voz (`validate`, `RawExpense`) não muda.
- Dados de teste sempre inventados. Comprovantes reais ficam fora do repositório.

## Foco da revisão

1. **Foto maior que o contexto do modelo:** o bot escolhe a maior versão com lado de até 1280 px (Tarefa 5).
2. **"Pix recebido por João" em um comprovante de envio:** não pode ser recusado como Pix recebido (Tarefa 2).
3. **"Tarifa R$ 0,00":** não pode gerar o aviso de mais de um valor (Tarefa 2).
4. **Gasto repetido com descrição longa:** o aviso do botão respeita os 200 caracteres do Telegram (Tarefa 5).
5. **Importar um backup antigo, sem ID, ou com um ID que já é de outro gasto:** não apaga o ID existente nem gera erro 500 (Tarefa 4).

## Arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `app/parsing/receipt.py` (novo) | tipos, conferência da transcrição e `ReceiptReader` |
| `app/parsing/receipt_prompt.py` (novo) | as duas perguntas ao modelo |
| `app/parsing/receipt_benchmark.py` (novo) | medição com comprovantes reais |
| `app/parsing/ollama.py` | enviar imagens |
| `app/persistence/models.py`, `migrations/versions/f3c9b7d2a815_pix_id.py` | coluna `pix_id` |
| `app/bot/drafts.py` | bloquear comprovante repetido |
| `app/backup.py` | exportar e importar o ID |
| `app/bot/handlers.py`, `app/bot/replies.py`, `app/bot/__main__.py` | conversa |

## Como rodar as verificações

O `uv` não está no PATH deste PC. Use o Python do `.venv`, no Git Bash. A Tarefa 1 cria `TEST_DB_SUFFIX`; depois dela, "**suíte completa**" neste plano significa:

```bash
P=.venv/Scripts/python; L=$(mktemp -d)
A="tests/test_api.py tests/test_health.py"
B="tests/test_backup.py tests/test_importer.py tests/test_cards.py"
C="tests/test_bot.py tests/test_drafts.py"
REST=$(ls tests/test_*.py | grep -vxF "$(printf '%s\n' $A $B $C)")
TEST_DB_SUFFIX=_a $P -m pytest -q -p no:cacheprovider $A >$L/a 2>&1 & p1=$!
TEST_DB_SUFFIX=_b $P -m pytest -q -p no:cacheprovider $B >$L/b 2>&1 & p2=$!
TEST_DB_SUFFIX=_c $P -m pytest -q -p no:cacheprovider $C >$L/c 2>&1 & p3=$!
TEST_DB_SUFFIX=_d $P -m pytest -q -p no:cacheprovider $REST >$L/d 2>&1 & p4=$!
S=0; for p in $p1 $p2 $p3 $p4; do wait $p || S=1; done
tail -n 3 $L/*; $P -m ruff check . && $P -m ruff format --check . || S=1; [ $S = 0 ]
```

Esperado: nenhum `failed` ou `error` nos quatro grupos, e o ruff sem avisos. Hoje são 419 testes aprovados e 1 ignorado. `REST` inclui automaticamente os arquivos de teste novos.

Cada commit termina com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

---

### Tarefa 1: Testes em paralelo

A suíte leva cerca de 1 minuto, quase todo nos testes com banco. Hoje todos os processos recriariam o mesmo banco de teste.

**Arquivos:** alterar `tests/conftest.py`.

**Produz:** variável `TEST_DB_SUFFIX`, opcional, usada só pelos testes.

- [ ] **Passo 1:** em `engine()`, trocar o nome do banco por `f"{url.database}_test{os.environ.get('TEST_DB_SUFFIX', '')}"`. Sem a variável, nada muda.
- [ ] **Passo 2:** rodar a suíte completa. Esperado: 419 aprovados e 1 ignorado, somando os grupos. Se um grupo dominar o tempo, redistribuir os arquivos.
- [ ] **Passo 3:** commit `Allow test groups to run side by side`.

### Tarefa 2: Conferência do comprovante

**Arquivos:** criar `app/parsing/receipt.py` e `tests/test_receipt.py`.

**Consome:** `ParsedExpense` de `app.parsing.schema`; `find_amounts`, `fold`, `mentions` e `MONTHS` de `app.parsing.text`.

**Produz:**

```python
MAX_CAPTION_LENGTH = 200

class ReceiptReason(StrEnum):
    NOT_PIX = "not_pix"
    RECEIVED = "received"
    SCHEDULED = "scheduled"
    UNREADABLE = "unreadable"
    CAPTION_TOO_LONG = "caption_too_long"

class ReceiptError(Exception):  # .reason: ReceiptReason

class RawReceipt(BaseModel):  # sem valores padrão, como RawExpense
    amount: str | None
    date: str | None        # AAAA-MM-DD
    recipient: str | None
    category: ...           # o mesmo Literal | None de RawExpense

@dataclass(frozen=True)
class ParsedReceipt:
    expense: ParsedExpense
    recipient: str | None
    pix_id: str | None
    other_amounts: bool

def find_money(text: str) -> list[Decimal]
def find_full_dates(text: str) -> set[date]
def find_pix_id(text: str) -> str | None
def check_kind(transcript: str) -> None   # levanta ReceiptError
def validate_receipt(raw: RawReceipt, transcript: str, caption: str | None, today: date) -> ParsedReceipt
```

- [ ] **Passo 1: testes que falham.** Usar `TODAY = date(2026, 12, 31)`, `PIX_ID = "E1823612020261230143512345678901"` e esta transcrição:

```python
TRANSCRIPT = f"""Comprovante de transferência
30 DEZ 2026 - 14:35:12
Valor
R$ 47,90
Destino
Nome
Padaria Bom Trigo Ltda
CNPJ 12.***.***/0001-**
Origem
Maria Exemplo da Silva
CPF ***.456.789-**
ID da transação
{PIX_ID}"""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("R$ 47,90", ["47.90"]),
        ("R$\n1.234,56", ["1234.56"]),
        ("R$ 50", ["50"]),
        ("8,05", ["8.05"]),
        ("CNPJ 12.345.678/0001-90", []),
        ("CPF 123.456.789-00", []),
        ("14:35:12", []),
        (PIX_ID, []),
    ],
)
def test_find_money(text, expected): ...


@pytest.mark.parametrize(
    "text",
    [
        "30 DEZ 2026",
        "30/12/2026",
        "30/12/26",
        "30-12-2026",
        "30/dez/2026",
        "30 de dezembro de 2026",
        "2026-12-30",
    ],
)
def test_find_full_dates(text):
    assert find_full_dates(text) == {date(2026, 12, 30)}


# Vazio para "30 DEZ" e "30/12" (sem ano) e para "31/02/2026".


def test_find_pix_id():
    assert find_pix_id(TRANSCRIPT) == PIX_ID
    assert find_pix_id(f"{PIX_ID[:20]}\n{PIX_ID[20:]}\nOrigem") == PIX_ID
    assert find_pix_id(PIX_ID[:-1]) is None
    assert find_pix_id(PIX_ID + "9") is None


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("VAZIO", "not_pix"),
        ("", "not_pix"),
        ("Nota fiscal R$ 10,00", "not_pix"),
        ("Pix recebido\nR$ 10,00", "received"),
        ("Pix\nVocê recebeu R$ 10,00", "received"),
        ("Transferência recebida\n" + PIX_ID, "received"),
        ("Pix agendado\nR$ 10,00", "scheduled"),
        ("Pix\nAgendado para 05/01/2027", "scheduled"),
    ],
)
def test_refused_kinds(text, reason): ...


@pytest.mark.parametrize(
    "text",
    [
        TRANSCRIPT,
        "Pix enviado\nQuem recebeu\nJoão",
        "Pix recebido por João",
        "Comprovante Pix\nRecebido por João",
    ],
)
def test_sent_pix_is_accepted(text):
    check_kind(text)
```

`receipt(**changes)` monta um `RawReceipt` com `amount="R$ 47,90"`, `date="2026-12-30"`, `recipient="Padaria Bom Trigo Ltda"` e `category="Alimentação"`. Testes de `validate_receipt`:

| Teste | Condição | Afirmação |
| --- | --- | --- |
| `test_caption_describes_the_expense` | legenda `"almoço"` | `description == "almoço"`, categoria Alimentação, Pix, `Decimal("47.90")`, 30/12/2026, `total_months` e `person` nulos, `pix_id == PIX_ID` |
| `test_without_caption` | `None` e `"  "` | descrição é quem recebeu; `category is None`, mesmo que o modelo sugira uma |
| `test_receipt_amount_wins` | legenda `"almoço 30"` | `Decimal("47.90")` |
| `test_unread_amount_is_refused` | `amount` nulo, `"R$ 100,00"`, `"R$ 47,90 R$ 5,00"`; `"R$ 0,00"` presente nos dois | `UNREADABLE` |
| `test_unread_date_is_refused` | `date` nula, `"ontem"`, `"2026-12-29"`; futura presente nos dois | `UNREADABLE` |
| `test_invented_recipient_is_dropped` | `recipient="João Silva"`, sem legenda | `recipient` e `description` nulos |
| `test_warns_about_other_amounts` | transcrição com `"Saldo R$ 912,33"`; com `"Tarifa R$ 0,00"`; com o mesmo valor repetido | `True`; `False`; `False` |
| `test_missing_pix_id` | transcrição sem o ID e com "Pix" | aceito, `pix_id is None` |

- [ ] **Passo 2:** `.venv/Scripts/python -m pytest -q tests/test_receipt.py`. Esperado: falha por módulo inexistente.
- [ ] **Passo 3: implementar.** Decisões que os testes não fixam:
  - Formato do ID: `E`, 20 dígitos e 11 letras ou números, com espaços e quebras de linha permitidos entre eles e sem caractere alfanumérico colado nas pontas. Devolver sem espaços e sem trocar maiúsculas.
  - `check_kind` testa nesta ordem: sem Pix, recebido, agendado. Pix é a palavra "pix" ou um ID válido.
  - Recebido e agendado são procurados linha por linha, em texto passado por `fold`. Recebido: "pix recebido" ou "transferencia recebida", sem "por" em seguida, e "voce recebeu". Agendado: "pix agendado", "transferencia agendada", "agendamento de pix", "agendamento realizado", "agendado para".
  - Espaços e quebras são unificados antes de procurar quem recebeu e na descrição. Nome com mais de 200 caracteres é descartado.
  - `ValidationError` ao montar `ParsedExpense` vira `UNREADABLE`.
- [ ] **Passo 4:** repetir o comando do passo 2. Esperado: tudo aprovado.
- [ ] **Passo 5:** suíte completa e commit `Validate Pix receipts against their transcript`.

### Tarefa 3: Leitura com o modelo

**Arquivos:** criar `app/parsing/receipt_prompt.py`; alterar `app/parsing/ollama.py`, `app/parsing/receipt.py` e `tests/test_receipt.py`.

**Consome:** Tarefa 2.

**Produz:**

```python
# ollama.py
MAX_TRANSCRIPT_TOKENS = 800
class IncompleteAnswer(Exception): ...
# métodos de OllamaClient
async def transcribe_receipt(self, image: bytes) -> str      # IncompleteAnswer se done_reason == "length"
async def extract_receipt(self, image: bytes, caption: str | None) -> str

# receipt.py
class ReceiptReader:
    def __init__(self, client: OllamaClient) -> None
    async def read(self, image: bytes, caption: str | None, today: date) -> ParsedReceipt
```

Textos das perguntas, a partir dos usados no teste inicial:

```python
TRANSCRIBE = (
    "Transcreva todo o texto visível nesta imagem, linha por linha, sem comentar. "
    "Se não houver texto, responda VAZIO."
)
EXTRACT = """\
Leia este comprovante de Pix. Responda só com o JSON. O que não estiver legível é null.
amount: valor transferido, copiado como aparece. Nunca o saldo nem a tarifa.
date: data do pagamento, no formato AAAA-MM-DD.
recipient: nome de quem recebeu, não de quem pagou.
category: a categoria do gasto segundo a legenda. null se não houver legenda ou se ela não indicar."""
```

Com legenda, acrescentar `\nLegenda escrita pela pessoa: {caption}`.

- [ ] **Passo 1: testes que falham.** Mover `serve` e `replies` de `tests/test_parsing.py` para `tests/ollama_server.py`, importar nos dois arquivos e permitir que `replies` receba `done_reason: str = "stop"`.

| Teste | Afirmação |
| --- | --- |
| `test_reads_the_image_twice` | 2 requisições; a imagem em base64 está em `messages[-1]["images"]` das duas; só a segunda tem `format == RawReceipt.model_json_schema()` e a legenda; nenhuma contém a transcrição; resultado com `Decimal("47.90")` |
| `test_blank_image_stops_after_the_transcript` | resposta `"VAZIO"`: `NOT_PIX` e 1 requisição |
| `test_invented_receipt_is_refused` | transcrição válida e extração com `"R$ 100,00"`: `UNREADABLE` |
| `test_retries_an_invalid_extraction_once` | JSON inválido e depois válido: aceito, 3 requisições |
| `test_two_invalid_extractions` | `UNREADABLE`, 3 requisições |
| `test_cut_transcript_is_unreadable` | `done_reason="length"`: `UNREADABLE`, 1 requisição |
| `test_long_caption_does_not_reach_the_model` | 201 caracteres: `CAPTION_TOO_LONG`, 0 requisições |
| `test_model_without_vision_is_unavailable` | HTTP 400: `LLMUnavailable` |

- [ ] **Passo 2:** `.venv/Scripts/python -m pytest -q tests/test_receipt.py tests/test_parsing.py`. Esperado: só os novos falham.
- [ ] **Passo 3: implementar.** `_chat` passa a aceitar `answer=None`, sem enviar `format`, e a devolver também `done_reason`. `extract` e `split` continuam devolvendo `str`. A tentativa extra vale só para a extração.
- [ ] **Passo 4:** repetir o comando do passo 2. Esperado: tudo aprovado.
- [ ] **Passo 5:** suíte completa e commit `Read Pix receipts with the local model`.

### Tarefa 4: ID da transação

**Arquivos:** criar `migrations/versions/f3c9b7d2a815_pix_id.py`; alterar `app/persistence/models.py`, `app/bot/drafts.py`, `app/backup.py`, `tests/test_drafts.py`, `tests/test_backup.py` e `tests/test_api.py`.

**Produz:**

```python
# drafts.py
class AlreadyRegistered(Exception):   # description: str; amount: Decimal; day: date
def create(self, id: UUID, user_id: int, expense: ParsedExpense, pix_id: str | None = None) -> Preview
# create e confirm podem levantar AlreadyRegistered

# backup.py, em Record
pixId: str | None = Field(default=None, pattern=r"^E\d{20}[A-Za-z0-9]{11}$")
```

- [ ] **Passo 1: testes que falham.**

| Teste | Afirmação |
| --- | --- |
| `test_confirm_keeps_the_pix_id` | `Entry.pix_id == PIX_ID` |
| `test_saved_receipt_is_refused` | outro rascunho com o mesmo ID: `AlreadyRegistered` com descrição, valor e data; nenhum rascunho criado |
| `test_two_drafts_of_one_receipt` | os dois são criados; o segundo `confirm` levanta `AlreadyRegistered`; 1 lançamento; o segundo rascunho continua |
| `test_simultaneous_confirmations_save_one` | dois rascunhos confirmados em threads: 1 lançamento e 1 `AlreadyRegistered` |
| `test_receipts_without_id_do_not_conflict` | dois rascunhos com `None`: 2 lançamentos |
| `test_deleted_entry_frees_the_receipt` | apagar o lançamento permite criar e confirmar de novo |
| `test_redelivery_keeps_the_draft` | mesma entrega duas vezes: 1 rascunho, edição de categoria mantida |
| `test_editing_keeps_the_pix_id` (API) | após o `PUT`, o banco mantém o ID; `pix_id` não aparece na resposta |
| `test_pix_id_survives_a_backup` | exportar, importar com `replace` e exportar: mesmo `pixId`; lançamento sem ID não tem a chave |
| `test_old_file_keeps_the_pix_id` | importar sem `replace` um registro de mesmo id e sem `pixId`: o ID continua |
| `test_pix_id_of_another_entry` | importar sem `replace`: aviso, sem o ID no novo, 1 dono do ID |
| `test_repeated_or_malformed_pix_id` | ID repetido no arquivo ou fora do formato: mesma resposta de arquivo inválido, nada gravado |

- [ ] **Passo 2:** rodar `test_drafts.py`, `test_backup.py` e `test_api.py` em paralelo, cada um com seu `TEST_DB_SUFFIX`. Esperado: só os novos falham.
- [ ] **Passo 3: modelo e migração.** `pix_id: Mapped[str | None] = mapped_column(String(32))` em `Entry` e `ExpenseDraft`. Em `Entry`, `UniqueConstraint("pix_id", name="uq_entries_pix_id")`. `down_revision = "e7a2c4d8f160"`; o `downgrade` remove a restrição e as colunas. O `command.check` do conftest confere modelo e migração.
- [ ] **Passo 4: rascunhos.** `create` procura o ID em `entries` antes de inserir. `_save` procura de novo, ignorando o lançamento com o próprio id do rascunho, e inclui `pix_id` nos valores de `repository.create_entry`, sem expô-lo em `EntryCreate`. `confirm` converte o `IntegrityError` da disputa em `AlreadyRegistered` depois do rollback; outro `IntegrityError` segue adiante. A data mostrada é `due_date(entry.start_month, entry.day)`.
- [ ] **Passo 5: backup.** Exportar `pixId` só quando existir, como `source`. Ao importar, ID repetido no arquivo é `BackupError`. Sem `replace`, registro sem ID herda o do lançamento de mesmo id, e ID de outro lançamento é descartado com `translation.warn`. Fazer isso antes de montar `ImportResult`, para o aviso aparecer também na simulação.
- [ ] **Passo 6:** repetir o passo 2, com tudo aprovado. Depois, suíte completa e commit `Refuse a Pix receipt that was already saved`.

### Tarefa 5: Fotos no Telegram

**Arquivos:** alterar `app/bot/handlers.py`, `app/bot/replies.py`, `app/bot/__main__.py` e `tests/test_bot.py`.

**Consome:** `ReceiptReader.read`, `ReceiptError`, `ParsedReceipt`, `DraftStore.create(..., pix_id)` e `AlreadyRegistered`.

**Produz:**

```python
# handlers.py
MAX_PHOTO_SIDE = 1280
def build_dispatcher(allowed_user_ids, interpreter=None, drafts=None, transcriber=None, receipts: ReceiptReader | None = None)
def best_photo(sizes: Sequence[PhotoSize]) -> PhotoSize
# replies.py
def receipt_header(receipt: ParsedReceipt) -> str
def header_in(message_text: str | None) -> str    # substitui heard_in; reconhece voz e comprovante
def already_registered(error: AlreadyRegistered) -> str
```

Textos:

| Nome | Texto |
| --- | --- |
| cabeçalho | `🧾 Comprovante: para {recipient}` ou, sem nome, `🧾 Comprovante de Pix` |
| segunda linha, se `other_amounts` | `⚠️ Há mais de um valor na imagem. Confira.` |
| `NOT_PIX` | Não reconheci um comprovante de Pix nesta imagem. |
| `RECEIVED` | Só registro Pix enviados. Para dinheiro recebido, use o site. |
| `SCHEDULED` | Este Pix está agendado. Envie o comprovante depois do pagamento. |
| `UNREADABLE` | Não li o valor e a data com segurança. Escreva o gasto, como "mercado 50 no pix". |
| `CAPTION_TOO_LONG` | A legenda é longa demais. Use até 200 caracteres. |
| `PDF_REPLY` | Ainda não leio PDF. Envie uma captura de tela do comprovante. |
| `IMAGE_FILE_REPLY` | Envie a imagem como foto, não como arquivo. |
| `PHOTO_FAILED_REPLY` | Não consegui baixar a imagem. Envie de novo daqui a pouco. |
| repetido | Este comprovante já foi registrado: {descrição}, {valor}, em {dd/mm/aaaa}. |

A descrição no aviso de repetido é cortada em `MAX_LABEL_LENGTH`. A ajuda ganha a frase "Também leio a foto de um comprovante de Pix; escreva na legenda o que foi." As respostas de tipo não aceito citam foto de comprovante quando `receipts` existe.

- [ ] **Passo 1: testes que falham,** com um `FakeReceipts` no estilo de `FakeInterpreter`. `FakeDrafts.create` passa a aceitar `pix_id`.

| Teste | Afirmação |
| --- | --- |
| `test_photo_shows_the_receipt` | texto começa com `"🧾 Comprovante: para Padaria Bom Trigo Ltda\n\nalmoço\nR$ 47,90"` e tem os 3 botões |
| `test_photo_without_caption_asks_the_category` | termina com `"Qual é a categoria?"` |
| `test_receipt_header_survives_taps` | cabeçalho e aviso aparecem uma só vez após Editar e após Confirmar |
| `test_refused_receipts` | um caso por `ReceiptReason`, com o texto da tabela |
| `test_long_caption_is_not_downloaded` | sem `GetFile` |
| `test_best_photo` | de 320, 1280 e 2560, escolhe 1280; se todas passarem de 1280, a menor |
| `test_pdf_and_image_files` | as respostas próprias, sem `GetFile`; outro documento recebe a resposta geral |
| `test_photo_failures` | falha no download, `LLMUnavailable` e erro no banco têm resposta própria |
| `test_registered_receipt` | ao enviar, responde o texto; ao confirmar, `show_alert`, com até 200 caracteres para descrição de 200 |
| `test_unknown_user_photo_is_not_downloaded` | nenhuma chamada |
| `test_receipt_is_not_logged` | nome, valor e legenda ausentes de `caplog` em nível DEBUG |
| `test_photo_and_tap_save_the_entry` | com banco real: 1 lançamento, com `pix_id`, marcado como pago |

`test_non_text_gets_unsupported_reply` continua valendo sem `receipts`.

- [ ] **Passo 2:** `.venv/Scripts/python -m pytest -q tests/test_bot.py`. Esperado: só os novos falham.
- [ ] **Passo 3: implementar.** Handlers de `F.photo` e `F.document` antes de `unsupported`. Conferir a legenda antes do download. "Digitando…" cobre download e leitura. O rascunho usa o mesmo `draft_id` e `asyncio.to_thread`. Em `__main__`, `ReceiptReader` recebe o mesmo `OllamaClient` do `Interpreter`.
- [ ] **Passo 4:** repetir o passo 2, com tudo aprovado. Depois, suíte completa e commit `Accept photos of Pix receipts in the bot`.

### Tarefa 6: Medição e documentação

**Arquivos:** criar `app/parsing/receipt_benchmark.py`, `tests/test_receipt_benchmark.py` e `docs/decisions/0007-comprovantes-de-pix.md`; alterar `.gitignore`, `docs/briefing.md`, `docs/todos.md` e o status da spec.

**Produz:** `python -m app.parsing.receipt_benchmark --model M --folder PASTA`, que lê `PASTA/expected.json`:

```json
[
  {"file": "banco-a.jpg", "caption": "almoço", "amount": "47.90", "date": "2026-12-30"},
  {"file": "vazia.jpg", "error": "not_pix"}
]
```

`score(case: dict[str, Any], actual: ParsedReceipt | ReceiptError) -> Literal["right", "refused", "wrong"]`

- `wrong`: valor ou data diferente do esperado, ou imagem que deveria ser recusada e foi aceita.
- `refused`: comprovante válido recusado.
- `right`: valor e data certos, ou imagem indevida recusada por qualquer motivo.

O programa mostra o resultado por arquivo, se o ID foi lido, o tempo mediano e o pior. Sai com código 0 só se não houver `wrong` e se pelo menos 80% dos comprovantes válidos forem `right`.

- [ ] **Passo 1:** testar `score` com um caso de cada resultado e o código de saída com 4 de 5 lidos (0), 3 de 5 (1) e 1 `wrong` (1). Ver falhar, implementar, ver passar.
- [ ] **Passo 2:** acrescentar `receipt-cases.local/` ao `.gitignore`, como proteção extra.
- [ ] **Passo 3: medir com imagens reais.** Depende da pessoa: de 5 a 10 comprovantes de bancos diferentes, uma imagem vazia, uma foto comum, um Pix recebido e um agendado, em uma pasta fora do repositório.

```bash
docker compose build bot
MSYS_NO_PATHCONV=1 docker compose run --rm --no-deps -v "D:/comprovantes:/receipts:ro" bot \
  python -m app.parsing.receipt_benchmark --model qwen3.5:4b --folder /receipts
```

Esperado: código 0. São cerca de 4 s por imagem, ou 1 minuto para 14. Se falhar, não liberar: ajustar as perguntas e medir de novo. Se continuar falhando, voltar à pessoa com a alternativa de OCR da spec.

- [ ] **Passo 4: conferir no Telegram.** Pedir autorização antes de atualizar os contêineres em uso, porque isso reinicia o bot e aplica a migração. Fazer antes um backup pelo site. Enviar um áudio e, em seguida, uma foto; conferir com `nvidia-smi` se a placa comporta os dois; confirmar um gasto, reenviar o comprovante e ver o bloqueio.
- [ ] **Passo 5: documentar.** Decisão 0007 com contexto, decisão, resultado da medição sem dados pessoais e consequências. No briefing, comprovante de Pix entra no registro pelo Telegram e "Foto de nota" continua fora. Nas tarefas, criar a Fase 8 e marcar só o que foi verificado.
- [ ] **Passo 6:** suíte completa e commit `Measure and document Pix receipts`.
