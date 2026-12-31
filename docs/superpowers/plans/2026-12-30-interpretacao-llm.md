# Fase 4: interpretação de gastos com LLM local

> Execução nesta sessão, tarefa por tarefa, com testes antes do código. Substitui o plano da fase 3, já concluído e copiado em `docs/superpowers/plans/2026-12-30-bot-telegram.md`.

## Context

O bot já recebe mensagens e responde, mas não entende gastos. Nesta fase ele passa a interpretar textos como "mercado 50 no pix" e mostra o que entendeu. **Nada é salvo:** os botões de confirmação e a gravação são a fase 5.

Suas decisões:

- O LLM vai rodar no servidor, sem GPU. Logo, o modelo precisa ser pequeno.
- Escopo: gastos únicos e parcelados.
- Sem forma de pagamento, o bot avisa que ela falta, em vez de supor.

A RAM e o processador do servidor ainda não são conhecidos. Por isso o modelo é configurável e a escolha sai de um teste comparativo, com decisão sua no fim.

## Como vai funcionar

```
mensagem → Ollama (só extrai campos) → validação Pydantic e conferência com o texto → resposta
```

Exemplo, para "tênis 300 em 3x no nubank ontem":

```
Entendi assim:
Tênis
3x de R$ 100,00 (total R$ 300,00)
Categoria: Compras pessoais
Pagamento: Nubank
Data: 29/12/2026

Ainda não sei salvar gastos, então nada foi registrado.
```

Modelos pequenos erram contas e inventam dados. Por isso a aplicação faz a parte exata:

- **Valor:** o LLM diz qual número é o valor e se é o total ou a parcela. A aplicação lê os números do texto ("1.234,56", "12,50", "2 mil") e recusa um valor que não esteja na mensagem. A divisão em parcelas é em `Decimal`, arredondada para centavos.
- **Parcelas:** "300 em 3x" conta como total; "3x de 100", como valor da parcela.
- **Data:** o LLM só classifica (hoje, ontem, anteontem ou dia/mês citado). A aplicação calcula, no fuso `America/Sao_Paulo`, a partir da hora da mensagem. "Dia 5" sem mês é o dia 5 mais recente que já passou.
- **Pessoa:** só vale se o nome estiver no texto. Vazio significa família.
- **Categoria e pagamento:** só das listas de `app/domain/enums.py`. Se faltar algum, a resposta diz qual.

Respostas quando não dá para interpretar:

| Caso | Resposta do bot |
|---|---|
| Não é um gasto, ou é receita, fixo ou aporte | Explica o que entende, com um exemplo |
| Vários gastos na mesma mensagem | Pede um por vez |
| Sem valor, ou valor por extenso | Pede o valor em números |
| Mais de 500 caracteres | Pede uma mensagem mais curta, sem chamar o LLM |
| Resposta inválida do LLM | Tenta mais uma vez; depois, pede para reescrever |
| Ollama fora do ar ou demora acima de 120 s | Avisa que a interpretação está indisponível |

## Restrições globais

- Dinheiro em `Decimal`. A saída do LLM traz o valor como texto, nunca `float`.
- O bot continua sem acesso ao banco.
- Texto das mensagens e resposta do LLM não vão para o log.
- Sem `LLM_MODEL`, o bot mantém a resposta atual, e o site não muda.
- Nenhuma dependência nova: o cliente usa `aiohttp`, que já vem com o aiogram. Os comandos usam `.venv`, porque o `uv` não foi encontrado nesta máquina.
- Nenhum commit sem você pedir.

## Tarefa 1: Leitura exata e validação

**Criar:** `app/parsing/schema.py`, `app/parsing/text.py`, `tests/test_parsing.py`.

- `text.py`: `find_amounts(text: str) -> list[Decimal]` e `resolve_date(when, day, month, today: date) -> date | None`.
- `schema.py`:
  - `RawExpense`: saída do LLM, com `intent` (`expense`, `multiple`, `other`), `description`, `category`, `payment_method`, `amount: str`, `amount_is` (`total`, `installment`), `installments`, `when`, `day`, `month`, `person`. O JSON Schema enviado ao Ollama sai deste modelo.
  - `ParsedExpense`: valor unitário, parcelas, data da compra e propriedades `kind: EntryKind` e `missing: tuple[str, ...]`. Reaproveita `Amount` e `ShortText` de `app/web/schemas.py`.
  - `validate(raw, text, today) -> ParsedExpense`, que levanta `ParsingError` com o motivo.
- **Testes:** formatos de número; valor ausente do texto recusado; total e parcela; 100 em 3x dá 33,33; parcelas fora de 2 a 120 ou ausentes do texto recusadas; categoria fora da lista e categoria de receita recusadas; virada de mês e de ano; 31 em mês curto; pessoa inventada descartada; pagamento ausente aparece em `missing`.

## Tarefa 2: Cliente do Ollama

**Criar:** `app/parsing/ollama.py`, `app/parsing/interpreter.py`. **Alterar:** `app/config.py` (`llm_base_url`, padrão `http://127.0.0.1:11434`).

- `OllamaClient(base_url, model, *, cpu_only=False).extract(text: str) -> str`: `POST /api/chat` com `format` (JSON Schema), `think: false`, `stream: false`, temperatura 0 e `keep_alive` de 30 minutos. Falha de rede, tempo esgotado ou modelo não baixado viram `LLMUnavailable`.
- `Interpreter(client).interpret(text: str, today: date) -> ParsedExpense`: instruções e exemplos em português, uma segunda tentativa se o JSON for inválido e, depois, `validate`.
- Há um relato de que o Ollama 0.17.6 ignora `format` no Qwen 3.5 com `think: false` ([issue 14645](https://github.com/ollama/ollama/issues/14645)). A validação protege contra isso, e a tarefa 4 confere na versão instalada.
- **Testes:** servidor HTTP falso do `aiohttp`: conteúdo da requisição, nova tentativa, duas respostas inválidas, HTTP 404 e 500, tempo esgotado.

## Tarefa 3: Resposta no Telegram

**Alterar:** `app/bot/handlers.py`, `app/bot/__main__.py`, `tests/test_bot.py`. **Criar:** `app/bot/replies.py`, que formata a resposta e os valores em reais.

- `build_dispatcher(allowed_user_ids, interpreter: Interpreter | None = None)`; os testes atuais continuam valendo.
- "Digitando…" enquanto o LLM trabalha (`ChatActionSender`), já que sem GPU pode levar vários segundos.
- `START_REPLY` passa a explicar o que o bot entende e que nada é salvo ainda.
- **Testes:** resposta completa, resposta com pagamento faltando, cada linha da tabela de erros, e desconhecido que não chega ao LLM.

## Tarefa 4: Comparação de modelos

**Criar:** `app/parsing/benchmark.py` e `app/parsing/cases.json`, com cerca de 25 mensagens inventadas em português, incluindo ambíguas e fora do escopo.

- `python -m app.parsing.benchmark --model qwen3.5:4b [--cpu] [--cases arquivo]` mostra acertos por campo, respostas inválidas, tempo mediano e pior tempo.
- Rodar com `--cpu` neste PC os modelos `qwen3.5:4b` (já instalado), `qwen3.5:2b` e `qwen3.5:0.8b`. **Os dois últimos serão baixados**, alguns GB no total. O Ollama precisa estar aberto; se não estiver, eu o inicio.
- O tempo neste PC é só referência. Como o comando também funciona no contêiner, você o repete no servidor.
- Mensagens reais suas são melhores que as inventadas: podem ir em `parsing-cases.local.json`, incluído no `.gitignore`.
- Ajusto as instruções só com base em erros gerais, sem copiar os casos do teste para os exemplos.
- No fim, mostro a tabela com uma recomendação, e **você escolhe o modelo**.

## Tarefa 5: Docker e documentação

- `docker-compose.yml`: serviço `ollama` no profile `llm`, com volume para os modelos e sem porta publicada. O `bot` recebe `LLM_MODEL` e `LLM_BASE_URL` (padrão `http://ollama:11434`).
- `.env.example`, `.gitignore`, `README.md`: configuração, download do modelo e comparação.
- `docs/todos.md`: marcar a fase 4 conforme o que ficar pronto. O modelo só sai das decisões em aberto depois da sua escolha.
- `docs/todos.md`, nova decisão em aberto para a fase 5: **compra no cartão conta no mês de vencimento da fatura**, mas o site não guarda fechamento nem vencimento dos cartões. Será preciso decidir se o bot pergunta ou se cadastramos esses dias.
- `docs/superpowers/plans/2026-12-30-interpretacao-llm.md`: cópia deste plano.

## Verificação

1. Suíte completa, em dois grupos paralelos (com e sem banco), `ruff check` e `ruff format --check`.
2. `docker compose config --services`: `ollama` só aparece com o profile `llm`.
3. Comparação dos três modelos, com a tabela de resultados.
4. Teste real com você: `.venv\Scripts\python -m app.bot` com `LLM_MODEL` no `.env`, enviando "mercado 50 no pix", "tênis 300 em 3x no nubank", "mercado 50", "bom dia" e uma mensagem com o Ollama fechado.

## Mudança durante a execução

O primeiro teste mostrou erros do LLM em data, parcelas e forma de pagamento. Esses campos passaram a ser lidos do texto pela aplicação (`app/parsing/text.py`). O LLM ficou com intenção, descrição, categoria, valor e pessoa, e só escolhe a forma de pagamento quando a mensagem cita mais de uma.
