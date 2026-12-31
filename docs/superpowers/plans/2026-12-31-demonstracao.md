# Demonstração no GitHub Pages: plano

**Spec:** [2026-12-31-demonstracao-design.md](../specs/2026-12-31-demonstracao-design.md)

## Tarefa 1: Dados gravados

Arquivos: `tools/scratch_database.py`, `tools/demo_data.py`, `tools/demo.py`, `tests/conftest.py` e `tests/test_demo.py`.

- [x] Mover a criação do banco temporário dos testes para `tools/`, para o gerador usar a mesma.
- [x] Testar que todas as abas têm dados, que nada depois da data da demonstração está pago e que todo caminho lido pelo site foi gravado.
- [x] Gerar com `uv run python -m tools.demo frontend/dist-demo/demo.json`.

## Tarefa 2: Modo de demonstração no site

Arquivos: `frontend/src/demo.ts`, `demo.test.ts`, `api.ts`, `format.ts`, `main.tsx`, `App.tsx`, `pages/FinancePage.tsx` e `styles.css`.

- [x] Testar que leituras vêm da gravação, que mudanças são recusadas e que uma falha ao carregar permite tentar de novo.
- [x] Faixa de aviso, data parada, só o ano de 2026 e sem o botão Sair.
- [x] Conferir no navegador todas as abas, no computador e no celular, e que a compilação normal não tem nada da demonstração.

## Tarefa 3: Publicação

Arquivos: `.github/workflows/pages.yml`, `.github/workflows/ci.yml`, `README.md` e `docs/todos.md`.

- [x] Workflow de publicação, com actions fixadas por SHA, e compilação da demonstração também nos PRs.
- [ ] Ativar o Pages no repositório e conferir o endereço publicado.
