# 0002: LLM local, hospedagem, domínio e site

- Status: aceita, com as categorias, o mês da compra no cartão e o saldo do mês substituídos pela [0008](0008-redesign-e-regras-de-dinheiro.md)
- Data: 2026-12-30
- Substitui em parte a [0001](0001-stack-inicial.md): o site passa de Jinja2 e HTMX para uma SPA.

## Contexto

A 0001 deixou cinco decisões em aberto. O casal já controla as finanças em uma planilha, o Planner Financeiro 2027, que serve de referência para o domínio. O arquivo contém dados reais e não entra no repositório.

## Decisão

1. **LLM:** modelo local com Ollama, escolhido por desempenho e usado apenas para compreender as mensagens.
2. **Hospedagem:** servidor próprio com Alpine Linux, em Docker.
3. **Domínio:** a planilha é o guia para categorias, tipos de lançamento, formas de pagamento e cálculos.
4. **Parcelamento:** uma compra parcelada é um lançamento com valor unitário, total de parcelas e parcelas pagas antes do início. Cada parcela conta no mês em que vence.
5. **Site:** SPA.

### Listas da planilha

- **Tipos:** Gasto único, Parcelado, Fixo, Receita, Receita fixa, Aporte, Saldo inicial.
- **Categorias de gasto:** Moradia, Energia e água, Internet e telefone, Mercado, Gatas, Delivery, Transporte, Saúde, Lazer, Jogos, Educação, Assinaturas, Compras pessoais, Casa e decoração, Presentes, Outros, Investimento para Casa, Reserva de emergência, Viagem.
- **Categoria de receita:** Salário.
- **Destinos de aporte e saldo inicial:** Meta: Casa, Meta: Reserva, Meta: Viagem, Guardado sem meta.
- **Pagamento:** Pix, Débito, Dinheiro, Boleto, Itaú, Mercado Pago, Nubank, Alelo, Transferência, Outro.
- **Status:** Confirmado, Pendente.

### Regras da planilha

- Parcelas restantes = total de parcelas menos as pagas antes. A primeira restante vence no mês inicial do lançamento.
- Se o dia não existe no mês, vale o último dia do mês.
- Compra no cartão entra no mês de vencimento da fatura. O pagamento da fatura não é lançado de novo.
- "De quem é?" vazio significa família. Compras de terceiros ficam fora das despesas da família e são acompanhadas como reembolso, que não é receita.
- O crédito do Alelo não é receita, e o saldo que sobra passa para o mês seguinte.

## Consequências

- As mensagens não saem do servidor para serem interpretadas, e não há custo por uso.
- O modelo depende do hardware do servidor, ainda não informado. A escolha precisa de um teste com mensagens reais em português.
- O LLM só extrai campos. Datas de vencimento, parcelas e totais são calculados pela aplicação.
- A SPA exige build de frontend e uma API com autenticação.
- A planilha usa "Investimento para Casa" na Central e "Renovação da casa" em Programados e Extras. A lista acima segue a Central.
