# Fase 8: comprovantes de Pix por foto

- Status: desenho aprovado em 2026-12-31

## Objetivo

Registrar um gasto enviando ao bot a foto ou a captura de tela de um comprovante de Pix, sem digitar valor nem data. A imagem não sai do servidor, e nada é salvo sem confirmação.

O pior resultado seria registrar um valor que não está no comprovante. Na dúvida, o bot recusa e pede o gasto por texto.

## Conversa

1. A pessoa envia a foto, com ou sem legenda.
2. O bot mostra o gasto, com os botões atuais: Confirmar, Editar e Cancelar.
3. Sem legenda, ou se ela não indicar a categoria, o bot pergunta a categoria antes, com os botões que já existem.

Foto com a legenda "almoço":

```
🧾 Comprovante: para Padaria Bom Trigo Ltda

almoço
R$ 47,90
Categoria: Alimentação
Pagamento: Pix
Data: 30/12/2026
```

A primeira linha continua na tela quando os botões mudam a mensagem, como já ocorre com "🎤 Ouvi".

| Campo | Origem |
| --- | --- |
| Valor e data | comprovante |
| Descrição | legenda; sem ela, o nome de quem recebeu |
| Categoria | sugerida pelo LLM a partir da legenda; sem legenda, sempre perguntada |
| Pagamento | sempre Pix, definido pela aplicação |

O valor do comprovante sempre prevalece sobre números na legenda. A legenda aceita até 200 caracteres. Em um álbum, cada foto é um gasto separado.

## Quando o bot recusa

| Situação | Resposta |
| --- | --- |
| Pix recebido | só registra Pix enviados; para receitas, use o site |
| Pix agendado | envie o comprovante depois do pagamento |
| Imagem sem texto ou que não é de um Pix | não reconheceu um comprovante de Pix |
| Valor ou data ilegível, ou leituras diferentes | não leu com segurança; escreva o gasto |
| Comprovante já registrado | mostra descrição, valor e data do gasto salvo |
| PDF | envie uma captura de tela |
| Imagem enviada como arquivo | envie como foto |
| Legenda longa demais | use até 200 caracteres |

O Telegram reduz as fotos, mas não os arquivos. Aceitar só fotos evita imagens que não caibam no contexto do modelo e dispensa uma biblioteca de imagens.

## Leitura e validação

São duas perguntas ao `qwen3.5:4b`, ambas com a imagem e independentes entre si:

1. **Transcrição:** copiar todo o texto visível. Se faltar sinal de Pix, ou se o Pix for recebido ou agendado, o processo para aqui.
2. **Extração:** responder em JSON com valor, data, quem recebeu e categoria. A legenda entra nesta pergunta. A resposta passa por um schema Pydantic próprio, separado de `RawExpense`.

Depois, a aplicação confere:

- **Sinal de Pix:** a transcrição tem a palavra "Pix" ou um ID de transação no formato do Pix.
- **Pix recebido:** procura expressões como "Pix recebido" e "você recebeu". A palavra "recebeu" sozinha não basta, porque "quem recebeu" aparece em comprovantes de envio.
- **Valor:** o valor extraído precisa estar na transcrição como dinheiro, com `R$` ou centavos. Números de CPF, CNPJ e ID não contam. A conversão é direto para `Decimal`.
- **Mais de um valor:** se houver outro valor diferente, como o saldo, a primeira linha da tela avisa: "⚠️ Há mais de um valor na imagem. Confira."
- **Data:** a data extraída precisa estar na transcrição e não pode ser futura. Aceita também "30 DEZ 2026". Sem data, recusa; nunca assume hoje.
- **Quem recebeu:** precisa estar na transcrição. Se não estiver, o nome é descartado.

A validação de texto e voz não muda. Ela foi feita para frases curtas e confundiria, por exemplo, o banco de destino com a forma de pagamento.

Resposta fora do formato tem uma nova tentativa, como hoje. Transcrição cortada pelo limite de tamanho é tratada como ilegível.

## Repetição

Há dois casos diferentes:

- **O Telegram entrega a mesma mensagem de novo:** já resolvido pelo id do rascunho, derivado do `update_id`.
- **A pessoa envia o mesmo comprovante de novo:** resolvido pelo ID da transação Pix, que tem 32 caracteres e começa com `E`.

O ID é lido da transcrição pela aplicação, mesmo quando quebrado em duas linhas. Uma migração adiciona o campo opcional `pix_id` a `expense_drafts` e a `entries`, único em `entries`.

- Se o ID já estiver em um gasto salvo, o bot avisa e não cria rascunho.
- Se dois rascunhos tiverem o mesmo ID, só o primeiro confirmado é salvo. O segundo recebe um aviso.
- Editar o gasto no site mantém o ID. Apagar o gasto libera o comprovante para ser enviado de novo.
- A exportação em JSON inclui o ID quando ele existe, e a importação o restaura. Arquivos antigos continuam válidos.
- Sem ID legível, o gasto segue normalmente, sem essa proteção.

## Privacidade

A imagem e a transcrição ficam só na memória, nunca em disco, no banco ou no log. São guardados apenas os campos do gasto e o ID da transação. A allowlist já vale para fotos, porque roda antes de todos os handlers.

## Testes

Automáticos, com respostas do modelo simuladas e dados inventados:

- cada recusa da tabela e cada conferência da validação
- resposta inventada para uma imagem vazia
- nova entrega da mesma mensagem, comprovante repetido e confirmação de dois rascunhos com o mesmo ID
- exportação e importação com e sem `pix_id`

Medição com o modelo real, por um comando que recebe uma pasta fora do repositório:

- 5 a 10 comprovantes reais de bancos diferentes, com os valores esperados em um arquivo na mesma pasta
- imagens que devem ser recusadas: vazia, foto comum, Pix recebido e Pix agendado
- memória da placa com o `large-v3-turbo` também carregado

**Critério para liberar:** nenhum valor ou data errado aceito, nenhuma imagem indevida aceita e pelo menos 80% dos comprovantes reais lidos.

## Teste inicial

Feito em 2026-12-31, na RTX 4060, com três comprovantes inventados, limpos e de layout parecido.

- Valor, data e quem recebeu certos nos três.
- Cerca de 1,5 s para a extração e 2,5 s para a transcrição. A primeira imagem levou 18 s.
- 4,9 de 8 GB usados na placa. O uso simultâneo com a voz não foi medido.
- Com uma imagem vazia, a extração inventou "R$ 100,00, João Silva". A transcrição respondeu "VAZIO". Por isso são duas leituras.

## Limitações conhecidas

- As duas leituras usam o mesmo modelo e podem errar igual. A pessoa precisa conferir o valor.
- Se a imagem também mostrar o saldo, o modelo pode escolher o valor errado. O aviso ajuda, mas não corrige.
- O comprovante que outra pessoa fez ao pagar você parece um Pix enviado. O bot não sabe quem é o dono da conta; o nome na primeira linha ajuda a perceber.
- Pix pago com cartão de crédito aparece como Pix. É preciso trocar o pagamento em Editar.

## Não entra

- PDF, nota fiscal, boleto e comprovante de cartão
- Pix recebido como receita
- Vários gastos em uma imagem
- Editar valor, data ou descrição
- Guardar a imagem do comprovante

## Abordagens consideradas

- **Duas leituras com o modelo atual (escolhida):** barrou o gasto inventado no teste e não adiciona dependências. Custa cerca de 2,5 s a mais.
- **Uma leitura só:** mais simples e rápida, mas aceitaria o gasto inventado.
- **OCR dedicado mais o LLM:** daria uma segunda leitura realmente independente, mas aumentaria a imagem Docker e a manutenção. É a alternativa se a medição não atingir o critério.

## Documentação a atualizar na implementação

- Decisão `0007`, com o resultado da medição
- `docs/briefing.md`: comprovante de Pix entra no escopo; foto de nota continua fora
- `docs/todos.md`: Fase 8
- Mensagens de ajuda do bot
