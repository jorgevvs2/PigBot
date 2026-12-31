# Gastos por mensagem de voz

> Execução nesta sessão, tarefa por tarefa, com testes antes do código. Substitui o plano da fase 4, já concluído e copiado em `docs/superpowers/plans/`.

## Context

O bot já registra gastos por texto, com confirmação por botões. Falar é mais rápido que digitar, então ele passa a aceitar mensagens de voz. O áudio vira texto no próprio servidor e segue o fluxo que já existe: interpretação, botões e gravação.

Suas decisões:

- **Escopo:** só o áudio, completo. A fase 2 (servidor, backup automático, login) fica para outro plano.
- **Fluxo:** uma só mensagem, com o que foi ouvido, o gasto e os botões.
- **Servidor:** configuração desconhecida. O modelo de transcrição é configurável, e você o escolhe depois de uma comparação sem placa de vídeo.

## Como vai ficar

```
🎤 Ouvi: "Mercado cinquenta reais no Pix."

Mercado
R$ 50,00
Categoria: Mercado
Pagamento: Pix
Data: 31/12/2026

[Confirmar] [Editar] [Cancelar]
```

| Caso | Resposta do bot |
|---|---|
| Áudio com mais de 60 segundos | Pede um mais curto, sem baixar o arquivo |
| Silêncio ou nada reconhecido | "Não ouvi nada. Grave de novo ou escreva." |
| Ouviu, mas não entendeu o gasto | Mostra o que ouviu e o motivo, como já faz com texto |
| Transcrição desligada ou com falha | Avisa e pede o gasto por escrito |

## Decisões técnicas

- **Transcrição:** `faster-whisper` 1.2.1, dentro do processo do bot, em CPU com `int8`. Não precisa instalar o FFmpeg e não é mais um serviço para manter ([PyPI](https://pypi.org/project/faster-whisper/)).
- **Privacidade:** o áudio fica só na memória, nunca em disco nem no log. A internet é usada apenas para baixar o modelo, uma vez.
- **Números por extenso:** convertidos pela aplicação, não pelo LLM. Vale também para texto digitado, então "mercado cinquenta reais" deixa de ser recusado.
- **Dependência nova:** o `uv` não está instalado neste PC. Uso o contêiner oficial dele para atualizar `pyproject.toml` e `uv.lock`, sem instalar nada no Windows nem mexer no `.venv`.
- **Sem `WHISPER_MODEL`**, o bot continua só com texto.

## Tarefa 1: Números por extenso

**Criar:** `app/parsing/numbers.py` e `tests/test_numbers.py`. **Alterar:** `app/parsing/interpreter.py`, `app/parsing/cases.json`.

`normalize_numbers(text: str) -> str`, aplicada no `Interpreter` antes do LLM e de `validate`. O limite de 500 caracteres continua sobre o texto original.

| Entrada | Saída |
|---|---|
| cinquenta reais | 50 reais |
| cento e vinte e três | 123 |
| dois mil e quinhentos | 2500 |
| doze e noventa | 12,90 |
| trinta e dois e cinquenta | 32,50 |
| cinquenta reais e trinta centavos | 50,30 reais |
| 12 reais e 90 centavos | 12,90 reais |
| trezentos em três vezes | 300 em 3 vezes |
| dia cinco | dia 5 |
| uma pizza de quarenta | uma pizza de 40 |
| na segunda | na segunda |

- "Um" e "uma" só viram número dentro de um número maior ou antes de "real", "vez" ou "parcela".
- Números ditos em sequência sem "e", como "dois cinquenta", ficam como estão. O bot pede o valor em números em vez de adivinhar.
- O caso "padaria vinte reais no pix" em `cases.json` passa a esperar 20 em vez de erro.

## Tarefa 2: Transcrição

**Criar:** `app/voice/transcriber.py` e `tests/test_voice.py`. **Alterar:** `app/config.py` (`whisper_model`, `whisper_model_dir`), `pyproject.toml`, `uv.lock`.

- `Transcriber(model: str, model_dir: str | None).transcribe(audio: bytes) -> str`, síncrono e com uma transcrição por vez. Falhas viram `TranscriptionUnavailable`.
- Português fixo, detecção de silêncio ligada e uma dica com os nomes que o modelo costuma errar: Pix, Nubank, Itaú, Alelo, Mercado Pago, iFood.
- A biblioteca só é importada ao carregar o modelo. Assim, os testes rodam sem ela, com um modelo falso.
- Confirmar no código instalado que ela aceita áudio em memória, ponto que a página do projeto não informa.

## Tarefa 3: Voz no Telegram

**Alterar:** `app/bot/handlers.py`, `app/bot/replies.py`, `app/bot/__main__.py`, `tests/test_bot.py`.

- `build_dispatcher(..., transcriber=None)` e um handler para `F.voice`, antes do que responde "só entendo texto".
- Extrair de `text` a parte comum (interpretar, criar rascunho, tratar erros) para os dois handlers usarem. Reaproveita `draft_id`, `draft_screen` e `ERROR_REPLIES`.
- "Digitando…" cobre o download, a transcrição e a interpretação. A transcrição roda em `asyncio.to_thread`.
- O modelo carrega em segundo plano quando o bot inicia, sem atrasar as mensagens de texto.
- Ao tocar nos botões, a linha "Ouvi" é mantida a partir da própria mensagem. Não exige mudança no banco.
- **Testes:** áudio do começo ao fim com banco real; cada linha da tabela de casos; "Ouvi" preservado em Editar e Confirmar; desconhecido não provoca download; transcrição e áudio ausentes do log; mensagens de texto sem mudança.

## Tarefa 4: Comparação de modelos

**Criar:** `app/voice/benchmark.py`, no estilo de `app/parsing/benchmark.py`.

- Modelos: `base`, `small` e `large-v3-turbo`, em CPU, no contêiner do bot. **Serão baixados**, cerca de 2 GB no total.
- Mede o que importa para gastos: se valor, parcelas e forma de pagamento foram ouvidos certo. Também mostra tempo e pico de memória, com o LLM carregado junto.
- **Áudios sintéticos:** cerca de 15 frases geradas com as vozes em português do Windows (Maria e Daniel). Servem para uma primeira triagem, porque são mais limpas que a fala real.
- **Áudios seus:** peço que vocês gravem umas 10 frases que eu forneço, com o barulho normal do dia a dia. O resultado deles pesa mais. Ficam em `voice-cases.local/`, fora do Git.
- No fim, mostro a tabela com uma recomendação, e **você escolhe o modelo**.

## Tarefa 5: Docker e documentação

- `Dockerfile` e `docker-compose.yml`: volume para os modelos de transcrição, com permissão para o usuário `pigbot`, e as variáveis novas no serviço `bot`.
- `.env.example`, `.gitignore` e `README.md`: configuração, uso e comparação.
- `docs/briefing.md`: áudio sai de "Fora de escopo agora"; foto de nota continua lá.
- `docs/decisions/0005-mensagens-de-voz.md`: transcrição local e, após a sua escolha, o modelo com a tabela.
- `docs/todos.md`: fase 6, com o modelo como decisão em aberto até você escolher.
- `docs/superpowers/plans/2026-12-31-mensagens-de-voz.md`: cópia deste plano.

## Riscos

- **Valor ouvido errado:** "sessenta" e "setenta" são parecidos, e nenhum código detecta a troca. A proteção é a linha "Ouvi" junto do valor, antes de confirmar.
- **Memória do servidor:** o Ollama usa hoje cerca de 4 GB no contêiner. O autor do `faster-whisper` mediu cerca de 1,5 GB para o `small`. Com 8 GB, o `large-v3-turbo` pode não caber.
- **Imagem maior:** a biblioteca e suas dependências aumentam a imagem de `app` e `bot`. Informo quanto.

## Verificação

1. Testes em grupos paralelos (com e sem banco), `ruff check` e `ruff format --check`.
2. Comparação do LLM repetida com os 47 casos, para garantir que a conversão de números não piorou nada. Hoje o 4b acerta 46.
3. Reconstruir e subir `app` e `bot`, conferindo saúde, logs e memória. Não há migração.
4. Teste real, com você: enviar por voz "mercado cinquenta reais no Pix", "tênis trezentos reais em três vezes no Nubank" e um áudio em silêncio. Confirmar um, ver no site e excluir os lançamentos de teste.

Nenhum commit sem você pedir.
