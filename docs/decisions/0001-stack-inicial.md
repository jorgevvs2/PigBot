# 0001: Stack inicial

- Status: aceita, com o site substituído pela [0002](0002-llm-hospedagem-dominio-e-site.md) e o webhook, pela [0003](0003-telegram-long-polling.md)
- Data: 2026-12-30

## Contexto

O Pig Bot precisa receber mensagens do Telegram por webhook, validar a saída de um LLM contra um schema fixo, persistir gastos em um banco relacional e servir um site simples com o resumo mensal. São dois usuários.

## Decisão

- Python 3.12, gerenciado com uv
- aiogram 3 para o bot, via webhook
- FastAPI e Uvicorn para webhook, API e páginas
- Jinja2 e HTMX para o site, sem build de frontend
- Pydantic v2 e pydantic-settings para schemas e configuração
- SQLAlchemy 2.0, psycopg 3 e Alembic para persistência e migrações
- PostgreSQL 16 via Docker Compose
- pytest, pytest-asyncio e httpx para testes
- ruff para lint e formatação

## Consequências

- Bot, API e site compartilham uma linguagem e um processo, o que simplifica desenvolvimento e implantação.
- Os mesmos modelos Pydantic podem validar a saída do LLM e os dados da API.
- Sem build de frontend, o site fica simples, mas interações mais ricas podem exigir rever a escolha. A abordagem para o site continua em aberto, com HTMX por enquanto.
- O webhook exige uma URL pública com HTTPS, inclusive para testar com o Telegram em desenvolvimento.
- O desenvolvimento local depende de Docker para o banco.
- Esta decisão não define onde o LLM roda nem a hospedagem.
