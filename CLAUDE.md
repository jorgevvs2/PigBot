# Regras para agentes

Contexto em `docs/briefing.md`, andamento em `docs/todos.md`, decisões em `docs/decisions/`.

## Regras

- Dinheiro é sempre `Decimal`, nunca `float`.
- O LLM nunca persiste dados diretamente. Toda saída dele passa por validação Pydantic e por confirmação do usuário.
- Valores monetários trafegam como texto na API. No site, `Number` serve só para exibir.
- Os cálculos do mês seguem a decisão 0008 e ficam em `app/domain/`. O site não os refaz.
- Nunca faça commit de segredos nem de planilhas com dados reais. Configuração vem apenas de variáveis de ambiente.
- Testes são obrigatórios para regras de validação e para idempotência.
- Código e nomes em inglês. Documentação e mensagens ao usuário em português brasileiro.
- Use uv para dependências (`uv add`, `uv run`), nunca pip direto.
- Não resolva por conta própria as decisões em aberto listadas em `docs/todos.md`. Pergunte.

## Design

O novo visual do site está em `pigbot-design/`. Leia `pigbot-design/LEIA-ME.md` antes de mexer em qualquer tela.
Cores vêm de `pigbot-design/tokens/tokens.css`. Não invente ícones, ilustrações nem variações do porquinho.

## Comandos

- Testes: `uv run pytest`
- Lint e formatação: `uv run ruff check . && uv run ruff format --check .`
- Aplicação: `uv run uvicorn app.main:app --reload`
- Banco: `docker compose up -d db` (os testes da API precisam dele)
- Site: em `frontend/`, `npm run dev`, `npm test` e `npm run build`
