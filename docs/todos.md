# Tarefas

## Decisões em aberto

Nenhuma no momento.

## Decisões tomadas

Registradas em [0002](decisions/0002-llm-hospedagem-dominio-e-site.md):

- [x] Onde o LLM roda: modelo local com Ollama
- [x] Hospedagem: servidor próprio com Alpine Linux, em Docker
- [x] Categorias: as da planilha de referência
- [x] Parcelamento: um lançamento com N parcelas, cada uma contada no seu mês
- [x] Site: SPA, em React, Vite e TypeScript
- [x] Primeira versão: site e backend para aposentar a planilha; Telegram depois

Registrada em [0003](decisions/0003-telegram-long-polling.md):

- [x] Conexão com o Telegram: long polling

Registradas em [0004](decisions/0004-modelo-do-llm-e-faturas.md):

- [x] Modelo do Ollama: `qwen3.5:4b`
- [x] Compra no cartão: cadastrar fechamento e vencimento de cada cartão

Registrada em [0005](decisions/0005-mensagens-de-voz.md):

- [x] Modelo de transcrição de áudio: `large-v3-turbo`

## Fase 0: Fundação

- [x] Estrutura do repositório e documentação inicial
- [x] Dependências, lint e testes configurados
- [x] Configuração por variáveis de ambiente
- [x] Rota `GET /health`
- [x] PostgreSQL no Docker Compose
- [x] Alembic inicializado, sem migrações

## Fase 1: Site e backend

- [x] Lançamentos, parcelas, fixos, receitas, aportes e terceiros
- [x] Confirmação por mês, idempotente
- [x] Saldo do Alelo, limites por categoria e metas
- [x] Resumo do mês e do ano
- [x] Login com usuário e senha
- [x] Importação da planilha com conferência dos totais
- [x] Contêiner único com API e site
- [x] Exportação e importação dos dados em JSON, no formato do Samyllab
- [x] Seções do Samyllab: calendário, cartões, reembolsos, metas livres, investimentos e gráficos do ano

## Fase 2: Servidor

- [ ] Implantação em Docker no servidor Alpine
- [ ] Conferir se a memória comporta o LLM e o `large-v3-turbo` juntos; se não, usar o `small`
- [ ] Backup automático e teste de restauração
- [ ] HTTPS, se o site for acessado de fora de casa
- [x] Mínimo de 8 caracteres na senha (`MIN_PASSWORD_LENGTH`)
- [ ] Trocar as senhas criadas antes do mínimo de 8 caracteres
- [ ] Limite de tentativas de login
- [ ] Integração contínua com testes e lint

## Fase 3: Bot do Telegram

- [x] Allowlist por id do Telegram
- [x] Resposta simples a mensagens de texto

## Fase 4: Interpretação com LLM

- [x] Schema Pydantic da saída do LLM
- [x] Cliente do Ollama
- [x] Comparação de modelos com mensagens inventadas (`app/parsing/benchmark.py`)
- [ ] Comparação no servidor, com mensagens reais em português
- [x] Tratamento de respostas inválidas ou ambíguas

## Fase 5: Confirmação pelo Telegram

- [x] Cadastro de fechamento e vencimento dos cartões
- [x] Botões Confirmar, Editar e Cancelar
- [x] Persistência idempotente pelo `update_id` do Telegram
- [x] Testes de idempotência

## Fase 6: Mensagens de voz

- [x] Números por extenso, em texto e em áudio
- [x] Transcrição local com `faster-whisper`
- [x] Mensagens de voz no bot
- [x] Comparação com áudios reais e escolha do modelo

## Depois

- [ ] Importar a aba Investimentos da planilha (está vazia; no site, os investimentos já existem)
