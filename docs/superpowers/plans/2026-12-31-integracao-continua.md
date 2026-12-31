# Integração contínua: plano

**Spec:** [2026-12-31-integracao-continua-design.md](../specs/2026-12-31-integracao-continua-design.md)

## Tarefa 1: Workflow e Dependabot

Arquivos: `.github/workflows/ci.yml` e `.github/dependabot.yml`.

- [ ] Rodar localmente os comandos de cada job.
- [ ] Conferir, em um repositório temporário, que a checagem de arquivos falha com uma planilha adicionada e depois apagada, inclusive com acento no nome, e passa sem ela.
- [ ] Abrir o PR e conferir que os quatro jobs passam e que só o teste esperado é pulado.

## Tarefa 2: Documentação

Arquivos: `README.md` e `docs/todos.md`.

- [ ] Explicar o CI na seção de testes do README e marcar o item da fase 2.

## Tarefa 3: Proteção da `main`

- [ ] Com os jobs verdes, exigir `Backend`, `Frontend`, `Secrets` e `Docker`.
- [ ] Ler a configuração de volta e conferir.
