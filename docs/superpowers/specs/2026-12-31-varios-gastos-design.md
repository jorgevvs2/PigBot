# Fase 7: vários gastos em uma mensagem

- Status: desenho aprovado em 2026-12-31

## Objetivo

Aceitar até 8 gastos em um texto ou áudio, conferir tudo em uma lista e confirmar com um toque, sem perder nem misturar valores em silêncio.

## Conversa

1. O bot lista os gastos, com o total. Os botões são Confirmar os N, Editar e Cancelar tudo.
2. Editar escolhe um gasto e troca a categoria ou o pagamento, ou remove o gasto. Remover o último equivale a cancelar.
3. Se faltar a categoria, o bot pergunta item por item. Se faltar o pagamento, pergunta uma vez para todos os que não têm.
4. O que não foi entendido vai em outra mensagem, com o trecho e o motivo.

## Interpretação

1. A primeira pergunta ao LLM não mudou. Só quando ele responde `multiple` há uma segunda, que continua a mesma conversa e pede os itens. Cada item traz o trecho da mensagem, copiado.
2. A aplicação confere a separação. Os trechos precisam estar na mensagem, em ordem e sem sobreposição, e cada valor precisa estar em um só trecho. Se sobrar valor, parcela, data ou pagamento sem dono, a mensagem toda é recusada.
3. Data ou pagamento citado uma só vez, antes do primeiro valor ou depois do último, vale para os gastos que não têm o seu. A pessoa nunca é compartilhada.
4. Cada item passa pela mesma validação de um gasto único, com o próprio trecho.

| Mensagem | Resultado |
| --- | --- |
| gasolina 120, pedágio 14 e lanche 30 no débito | os 3 no débito |
| ontem mercado 50 e farmácia 30 | os 2 com data de ontem |
| mercado 50 no pix e farmácia 30 | só o mercado no Pix; o bot pergunta o da farmácia |
| mercado 50 e farmácia 30, total 80 | recusa: sobra um valor |

## Gravação

- Os rascunhos da mensagem compartilham `batch_id`. O id de cada um é derivado do id da mensagem e da posição nela.
- Confirmar grava todos ou nenhum, na mesma transação. Reenvio e toque repetido não duplicam.
- Reenviar a mesma entrega não desfaz edições nem remoções enquanto restar algum rascunho.

## Medição

Feita em 2026-12-31 com `qwen3.5:4b`, sem placa de vídeo, em mensagens inventadas.

- 12 de 14 mensagens certas, com tempo mediano de 13 s. As duas que falharam estão nas limitações, e nenhuma troca valores.
- O pior tempo, com 8 gastos, foi de 33 s. O tempo no servidor ainda não foi medido.
- Uma instrução que descrevia os campos não funcionou: o modelo copiava a descrição. Um exemplo resolvido funcionou.

## Limitações conhecidas

- Em "mercado 50 e recebi 200", a primeira resposta do modelo é que não se trata de um gasto, e a mensagem toda é recusada. O caso continua em `cases.json`.
- "ela me paga depois" às vezes faz o modelo não ver um gasto. Nesse caso, o item vai para o aviso do que ficou de fora.
- "mercado 50 e 30 de farmácia" é lido como 50,30, porque a mesma forma serve para centavos. A pessoa vê o valor antes de confirmar.
- Se o modelo responder que há um só gasto, a separação não acontece.

## Não entra

- Juntar várias mensagens seguidas
- Editar valor, data ou descrição

## Abordagens consideradas

- **Uma lista só (escolhida):** um toque salva tudo. Exige um campo a mais nos rascunhos.
- **Uma mensagem por gasto:** reaproveitaria a tela atual, mas exigiria um toque por gasto.
