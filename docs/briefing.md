# Briefing

O Pig Bot (nome provisório) registra gastos a partir de mensagens em linguagem natural no Telegram e mostra em um site o dinheiro que sobra no mês.

## Usuários

Duas pessoas em uma conta compartilhada. Cada uma é identificada pelo id do Telegram, conferido em uma allowlist.

## Site

Site e backend que substituem a planilha. O desenho do backend está em [superpowers/specs](superpowers/specs/2026-12-30-site-e-backend-design.md). O visual e as regras de dinheiro atuais estão na [0008](decisions/0008-redesign-e-regras-de-dinheiro.md).

## Registro pelo Telegram

1. O usuário envia uma mensagem de texto, uma mensagem de voz ou a foto de um comprovante de Pix. A voz e a foto são lidas no servidor.
2. O LLM extrai os dados do gasto.
3. A aplicação valida o resultado.
4. O bot pede confirmação por botões: Confirmar, Editar ou Cancelar.
5. O gasto confirmado é salvo de forma idempotente, usando o `update_id` do Telegram.
6. O site mostra os gastos em uma tela mensal.

## Fora de escopo agora

- Foto de nota e de outros comprovantes que não sejam de Pix
- Integração bancária
- Multimoeda
- Investimentos

## Regras

- Valores monetários em decimal.
- O LLM não escreve no banco.
- Confirmação do usuário é obrigatória.
- O bot só atende quem está na allowlist.
- Categorias vêm de uma lista fechada, definida na [0008](decisions/0008-redesign-e-regras-de-dinheiro.md).
- Compra no cartão conta no mês em que foi feita, segundo a [0008](decisions/0008-redesign-e-regras-de-dinheiro.md).
- Cada gasto é da família ou de um terceiro, como na planilha.
