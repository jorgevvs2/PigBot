# 0008: Redesign do site e regras de dinheiro

- Status: aceita
- Data: 2027-01-01
- Substitui em parte a [0002](0002-llm-hospedagem-dominio-e-site.md): a lista de categorias, o mês em que a compra no cartão conta e o saldo de cada mês.

## Contexto

O site vai ganhar um visual novo, desenhado no Figma, nas telas 01 a 43. O pacote de design também muda o que o site calcula, não só a aparência. O passo a passo está no [plano](../superpowers/plans/2027-01-01-redesign-do-site.md).

## Decisão

1. **Histórico:** recalcular tudo. Uma regra só para todos os meses, mesmo que os já fechados mudem.
2. **Categorias:** reduzir para as do design, convertendo os lançamentos existentes.
3. **Telas 19 a 43:** aprovadas. Valem como finais, apesar de o pacote ainda dizer "proposta".

### Pontos que o design não resolve

| Ponto | Adotado |
|---|---|
| Destino das categorias atuais | Tabela de categorias abaixo. Além das 6, ficam **Educação** (está na tela 16) e **Outras** (o Figma tem a cor "Categoria/Outras") |
| Ícones de Educação e Outras | Não estão em `assets/icones/`. Educação: exportar do Figma (tela 16, `65:6881`). Outras: `pontos.svg` até a Sâmylla indicar outro |
| "Novo lançamento" não tem data, número de parcelas nem dia do fixo | Acrescentar "Quando foi?" e, conforme o tipo, "Em quantas vezes?" e "Quantas já foram pagas?", no estilo dos outros campos. Em parcelado, o valor é o de cada parcela, como hoje |
| Não há tela para cadastrar salário | Mesmo painel, com título "Adicionar salário" e os campos valor, nome e dia. Abre pelo Início vazio e pela aba Receitas |
| Formas de pagamento fora das 6 das telas | Dinheiro, Boleto e Transferência também aparecem como fichas. "Outro" só ao editar um lançamento que já o usa |
| "Editar vale" não tem tela | Painel com os campos do `VoucherDialog` atual |
| Importar e Exportar | Continuam só em JSON, como manda `2-regras.md`. Período, conteúdo e formato da tela 40 não aparecem |
| Investimentos | Os registros ficam como estão no banco; o saldo investido é somado em "Sem meta" |
| Alelo fora de Mercado ou sem saldo | O formulário do site recusa com o texto do protótipo. O bot e a API não bloqueiam |
| Cartões criados no site | O bot continua reconhecendo só Itaú, Mercado Pago e Nubank. Fica como pendência em [todos.md](../todos.md) |
| Sobra anterior ao primeiro lançamento | Começa em zero. Para informar outra, lance "Dinheiro extra" no primeiro mês |

### Categorias

| Antes | Depois |
|---|---|
| Moradia, Energia e água, Internet e telefone, Casa e decoração, Investimento para Casa | Casa |
| Mercado | Mercado |
| Alimentação, Delivery, Lazer, Jogos, Assinaturas, Viagem | Lazer |
| Transporte | Transporte |
| Gatas | Pets |
| Saúde | Saúde |
| Educação | Educação |
| Compras pessoais, Presentes, Reserva de emergência, Outros | Outras |

Qualquer uma delas paga com **Alelo** vira Mercado: no design, o vale só serve para alimentação. Receitas usam Salário e Outras. Metas, "Guardado sem meta" e "Investimentos" não mudam.

### Dinheiro que temos

É o número principal do site e substitui o "saldo previsto".

`sobra do mês anterior + salário que já caiu + dinheiro extra − guardado em metas − gastos do mês`

- A sobra passa para o mês seguinte. A linha do tempo começa no primeiro mês com algo que conta, com sobra zero.
- Receita conta quando a data dela chega, sem confirmação. Antes disso, o salário aparece como "a cair". Em mês futuro conta tudo, como previsão. Cada mês futuro começa com o saldo previsto do mês anterior; o primeiro deles recebe a sobra do mês atual com o que falta cair.
- Compra no cartão conta no mês da compra, não no vencimento da fatura. No parcelado, cada parcela conta uma vez, mantendo a mesma distância entre a compra e a primeira fatura. Sem a data da compra, vale o mês da fatura.
- Essa distância, em meses, vale para todo gasto no cartão, inclusive o fixo, e nunca é negativa: uma compra não conta depois da fatura dela.
- Confirmações e reembolsos continuam gravados pelo mês da fatura, não pelo mês em que a compra conta.
- Todo gasto do mês desconta desde o dia 1, pago ou não.
- O guardado é aporte mais aplicação, menos resgate, só os confirmados. Saldo inicial e rendimento não mexem no dinheiro do mês. Guardar com origem "Dinheiro acumulado" não diminui o valor.
- Compra para outra pessoa não sai do dinheiro que temos. Ela entra em "Para receber".
- O Alelo fica fora desta conta. O crédito entra sozinho no dia dele, e o valor ajustado para um mês continua valendo. A sobra passa para o mês seguinte e toda compra desconta na hora.

## Consequências

- Os totais de meses já fechados podem mudar.
- Os cálculos do mês deixam de seguir a planilha e passam a seguir esta decisão. Eles continuam em `app/domain/`.
- Da 0002 deixam de valer a regra "Compra no cartão entra no mês de vencimento da fatura" e a lista de categorias. O saldo também passa de um mês para o outro, o que o cálculo herdado da planilha não fazia.
- A conferência dos totais na importação da planilha continua com as regras antigas.
- A redução de categorias não tem volta pelo Alembic. Antes de aplicar as migrações no banco de uso, é preciso exportar o JSON pelo site e rodar `pg_dump`.
