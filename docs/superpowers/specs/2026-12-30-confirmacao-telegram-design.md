# Fase 5: cartões, confirmação e gravação pelo Telegram

- Status: desenho aprovado em 2026-12-30

## Objetivo

Registrar gastos pelo Telegram do começo ao fim: a pessoa manda a mensagem, confere, confirma e o gasto aparece no site, no mês certo.

## Cartões

O site guarda o dia de fechamento e o de vencimento do Itaú, do Mercado Pago e do Nubank, na seção Cartões.

- Compra **antes** do dia do fechamento entra na fatura que fecha naquele mês. Compra **no dia ou depois** vai para a seguinte.
- Se o vencimento é maior que o fechamento, a fatura vence no mês em que fecha. Se é igual ou menor, no mês seguinte.
- Se o dia não existe no mês, vale o último dia, como no resto do sistema.

| Fecha | Vence | Compra | Conta em |
| --- | --- | --- | --- |
| 3 | 10 | 02/01/2027 | 10/01/2027 |
| 3 | 10 | 03/01/2027 | 10/02/2027 |
| 28 | 5 | 27/01/2027 | 05/02/2027 |
| 28 | 5 | 28/01/2027 | 05/03/2027 |

## Conversa

1. O bot mostra o que entendeu, com a data da compra e, no cartão, a do vencimento (ou da 1ª parcela).
2. Se faltar a categoria ou o pagamento, mostra as opções em botões. Confirmar só aparece quando não falta nada.
3. Com tudo preenchido, os botões são Confirmar, Editar e Cancelar.
4. Editar troca categoria ou pagamento. Valor, data e descrição se corrigem cancelando e enviando de novo.
5. Depois de confirmar ou cancelar, a mensagem mostra o resultado e perde os botões.

Só quem está na allowlist usa os botões, e só quem enviou a mensagem responde a ela.

## Gravação

- O gasto a confirmar fica em uma tabela própria, fora das contas do mês, e sobrevive a reinícios do bot.
- O id do lançamento é derivado do `update_id`, do chat e da mensagem. Repetir a entrega ou o toque não duplica.
- Gravar o lançamento e apagar o rascunho acontecem na mesma transação.
- Pix, débito, dinheiro, transferência e Alelo entram como pagos. Cartão e boleto entram como pendentes.
- Compra de terceiro segue a mesma regra de pagamento. O reembolso entra sempre como não recebido.
- Cartão sem datas cadastradas: Confirmar avisa e não salva. O rascunho continua, e basta tocar de novo depois de cadastrar.

## Definido na escrita, a conferir

- Pagamento "Outro" entra como pendente, por não se saber se já foi pago.
- Compra parcelada fora do cartão: a primeira parcela é na data da compra. A regra de pago vale só para ela.
- Sem descrição, o lançamento usa o nome da categoria.
- Rascunhos sem resposta são apagados depois de 30 dias.
- O arquivo JSON de exportação segue o formato do Samyllab e não leva as datas dos cartões. Importar um arquivo não as altera.

## Não entra

- Editar valor, data ou descrição pelo bot
- Calcular a fatura no formulário do site, que continua pedindo a data de vencimento
- Fixos, receitas e aportes pelo bot

## Abordagens consideradas

- **Rascunho no banco (escolhida):** sobrevive a reinícios e permite confirmar em uma só transação. Acrescenta uma tabela.
- **Rascunho na memória do bot:** mais simples, mas uma atualização do contêiner perderia os gastos à espera de confirmação.
