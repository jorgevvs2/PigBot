# Bot do Telegram, primeira entrega: plano de implementação

> **Execução:** superpowers:executing-plans, nesta sessão, tarefa por tarefa, com testes antes do código. São três tarefas pequenas e dependentes entre si, então subagentes não compensam.

## Context

O site já substituiu a planilha. Falta a entrada de gastos pelo Telegram (fases 3 a 5 de `docs/todos.md`). O bot foi criado no BotFather e o token está no `.env`. Esta entrega cobre só a fase 3: o bot recebe mensagens por long polling, reconhece quem está na allowlist e responde. Isso valida o caminho de ponta a ponta antes de plugar o LLM.

**Spec aprovado:** `docs/superpowers/specs/2026-12-30-bot-telegram-design.md`

**Arquitetura:** processo próprio (`python -m app.bot`), separado da API. Um módulo monta o `Dispatcher` a partir da allowlist, sem ler configuração nem rede, o que permite testá-lo. O ponto de entrada lê `Settings` e inicia o polling.

**Stack:** aiogram 3.34 (já instalado), pytest-asyncio em modo `auto`. Nenhuma dependência nova.

## Restrições globais

- Código em inglês; mensagens e documentação em português brasileiro.
- Nada é gravado no banco. O bot não importa `app.persistence`.
- Token e texto das mensagens nunca vão para o log.
- Allowlist vazia bloqueia todos. Só conversas privadas.
- Nenhum commit: o repositório ainda não tem histórico e você não pediu.

## Foco da revisão

Casos que o spec não cita, cada um com teste ou tratamento na tarefa indicada:

1. Foto, áudio ou figurinha de quem é permitido: responde que só entende texto (tarefa 1).
2. Mensagem em grupo, mesmo de quem é permitido: silêncio (tarefa 1).
3. `/start` de um desconhecido: silêncio, igual a qualquer texto (tarefa 1).
4. Token malformado ou revogado: mensagem clara, sem traceback e sem mostrar o token (tarefa 2).
5. Webhook registrado antes para o mesmo bot: impediria o polling, então é removido ao iniciar (tarefa 2).

## Tarefa 1: Dispatcher com allowlist e respostas

**Arquivos:** criar `app/bot/handlers.py` e `tests/test_bot.py`.

**Produz:** `build_dispatcher(allowed_user_ids: frozenset[int]) -> Dispatcher` e as constantes `START_REPLY`, `TEXT_REPLY`, `UNSUPPORTED_REPLY`.

Textos:

- `START_REPLY`: "Oi! Eu sou o Pig Bot. O registro de gastos por aqui ainda não está disponível. Por enquanto, use o site."
- `TEXT_REPLY`: "Recebi sua mensagem. Ainda não sei registrar gastos, então nada foi salvo."
- `UNSUPPORTED_REPLY`: "Por enquanto, só entendo mensagens de texto."

Passos:

- [x] Escrever os testes. Um `BaseSession` falso guarda os métodos enviados, e cada teste chama `dispatcher.feed_update(bot, update)` com um token fictício (`123456:test`):
  - `test_allowed_user_text_gets_reply`: um `SendMessage` com `TEXT_REPLY` para o chat certo
  - `test_start_explains_status`: `START_REPLY`
  - `test_non_text_gets_unsupported_reply`: `UNSUPPORTED_REPLY`
  - `test_unknown_user_is_ignored`, parametrizado com texto e `/start`: nada enviado; o id está em `caplog.text` e o texto da mensagem não
  - `test_empty_allowlist_blocks_everyone`: nada enviado
  - `test_group_message_is_ignored`: usuário permitido em um grupo, nada enviado
- [x] Rodar `uv run pytest tests/test_bot.py` e ver falhar por falta do módulo.
- [x] Implementar. A allowlist é um middleware externo (`dispatcher.message.outer_middleware`), para rodar antes de todos os handlers, inclusive os das próximas fases. Ele descarta em silêncio o que não é conversa privada; depois, descarta quem não está na lista, com `logger.warning` contendo só o id. Os handlers seguem a ordem `CommandStart()`, `F.text` e o restante.
- [x] Rodar de novo e ver passar.

## Tarefa 2: Processo do bot

**Arquivos:** criar `app/bot/__main__.py`; acrescentar testes em `tests/test_bot.py`.

**Consome:** `build_dispatcher` e `Settings` (`app/config.py`, sem alterações).
**Produz:** `async def run(settings: Settings) -> None` e `main() -> int`, no mesmo estilo de `app/cli.py` (erro em stderr e código 1).

Passos:

- [x] Escrever os testes, com `Settings` substituído por valores fixos para não ler o `.env` real:
  - `test_missing_token_exits_with_message`: retorna 1 e stderr cita `TELEGRAM_BOT_TOKEN`
  - `test_malformed_token_is_not_printed`: retorna 1 e stderr não contém o valor do token
  - `test_rejected_token_exits_with_message`: `run` levanta `TelegramUnauthorizedError`; retorna 1 com mensagem clara
  - `test_run_removes_webhook_before_polling`: `delete_webhook` é chamado antes de `start_polling`
- [x] Rodar e ver falhar.
- [x] Implementar. `logging.basicConfig` em nível INFO; aviso no log se a allowlist estiver vazia, explicando como obter o id; `delete_webhook(drop_pending_updates=False)`; depois `start_polling`. `TokenValidationError` e `TelegramUnauthorizedError` viram mensagens em português. A sessão do bot é fechada também em caso de erro.
- [x] Rodar e ver passar.

## Tarefa 3: Docker e documentação

**Arquivos:**

- `docker-compose.yml`: serviço `bot` com `build: .`, `profiles: [bot]`, `restart: unless-stopped`, `command: ["python", "-m", "app.bot"]` e as variáveis `TELEGRAM_BOT_TOKEN` e `TELEGRAM_ALLOWED_USER_IDS`, com padrão vazio para não quebrar quem só usa o site. Sem dependência do banco.
- `.env.example`: explicar que `COMPOSE_PROFILES` aceita `bot`, `tunnel` ou `tunnel,bot`, e que o webhook secret não é usado com long polling.
- `docs/decisions/0003-telegram-long-polling.md`: contexto, decisão e consequências, no formato das anteriores. Substitui em parte a 0001; o status da 0001 passa a apontar para ela.
- `docs/briefing.md`: a regra "O webhook exige allowlist e secret token" passa a "O bot só atende quem está na allowlist".
- `docs/todos.md`: mover a decisão para as tomadas e marcar os dois itens da fase 3.
- `README.md`: seção curta sobre rodar o bot e descobrir os ids, linha de `app/bot/` na tabela e remoção da decisão em aberto. Avisar para não rodar o bot no PC e no servidor ao mesmo tempo, porque o Telegram só aceita um polling por token.
- `docs/superpowers/plans/2026-12-30-bot-telegram.md`: cópia deste plano.

## Verificação

1. `docker compose up -d db`, depois `uv run pytest`: toda a suíte passa.
2. `uv run ruff check .` e `uv run ruff format --check .`: sem erros.
3. `docker compose config --services` não lista `bot`; com `--profile bot`, lista.
4. Teste real, com você: rodar `uv run python -m app.bot`, enviar uma mensagem, copiar o id do log para `TELEGRAM_ALLOWED_USER_IDS`, reiniciar e conferir as respostas a `/start`, a um texto e a uma foto. O `.env` é editado por você; eu não o abro.
