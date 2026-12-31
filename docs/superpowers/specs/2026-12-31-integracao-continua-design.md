# Integração contínua

## Objetivo

Impedir que código quebrado, segredos ou dados financeiros cheguem à `main`. É o item "Integração contínua com testes e lint" da fase 2 de [todos.md](../../todos.md).

## Entra

Um workflow do GitHub Actions, em todo PR e em todo push na `main`, com quatro jobs:

- **Backend:** `ruff check`, `ruff format --check` e `pytest`, com PostgreSQL 16 e o site compilado. Sem o site, os testes dele seriam pulados.
- **Frontend:** `npm ci`, `npm test` e `npm run build`.
- **Secrets:** Gitleaks no histórico, e falha se algum commit incluiu um arquivo coberto pelo `.gitignore`, como planilhas, `.env` e backups.
- **Docker:** monta a imagem, sem publicar, só quando mudam o `Dockerfile`, o `.dockerignore` ou as dependências.

Também entram:

- Dependabot mensal e agrupado para uv, npm, Docker e Actions.
- Proteção da `main`: os quatro jobs precisam passar, inclusive para o dono do repositório.

## Não entra

- Deploy. O servidor é um PC pessoal, e um runner nele, em repositório público, poderia executar código de terceiros.
- Benchmarks do LLM e de voz, que dependem da placa de vídeo e de dados reais.

## Regras

- O workflow só tem permissão de leitura e não usa segredos. A senha do banco de teste é descartável.
- Actions fixadas por SHA; o Gitleaks, por versão e SHA-256.
- O job Docker sempre roda e decide por dentro se monta a imagem, para o check obrigatório nunca ficar pendente.

## Abordagens

- **Um workflow com quatro jobs (escolhida):** os jobs rodam em paralelo e cada um vira um check obrigatório.
- **Um job único:** mais simples, porém mais lento, e a primeira falha esconde as outras.
- **Validação com deploy:** descartada pelo motivo acima.
