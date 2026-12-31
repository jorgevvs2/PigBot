"""Instructions and examples sent to the LLM before the user's message."""

import json
from typing import Any

INSTRUCTIONS = """\
Você extrai os dados de um gasto de uma mensagem em português do Brasil. Responda só com o JSON.
Copie o que está na mensagem. Não faça contas e não invente. O que não estiver escrito é null.

intent: "expense" para uma compra ou pagamento que a pessoa fez, com um só valor. "multiple" se a \
mensagem traz dois ou mais gastos. "other" para o resto: conversa, pergunta, dinheiro recebido, \
investimento, dinheiro guardado ou conta que se repete todo mês.
description: o que foi comprado, em poucas palavras, sem valor, data nem forma de pagamento.
category: a categoria mais próxima do que foi comprado, não de como foi pago. "Outros" se nenhuma \
servir.
- Moradia: aluguel, condomínio, IPTU. Energia e água: conta de luz, de água ou de gás.
- Internet e telefone: internet, celular, recarga. Mercado: supermercado, feira, açougue.
- Alimentação: restaurante, lanche, padaria, café. Delivery: comida entregue em casa, iFood.
- Gatas: ração, areia, veterinário. Transporte: Uber, táxi, ônibus, gasolina, estacionamento.
- Saúde: farmácia, remédio, médico, dentista. Lazer: cinema, show, bar, passeio.
- Jogos: videogame e jogos digitais. Educação: escola, curso, livro.
- Assinaturas: streaming e aplicativos. Compras pessoais: roupa, calçado, cosmético, eletrônico.
- Casa e decoração: móvel, eletrodoméstico, utensílio. Presentes: algo comprado para dar a alguém.
- Viagem: passagem, hotel, hospedagem.
payment_method: só se a mensagem disser como foi pago. "cartão" sem o nome do banco é null.
amount: o valor em dinheiro, como foi escrito. Nunca é o número de parcelas nem o dia.
person: nome ou parentesco de outra pessoa, só se o gasto for dela e ela for devolver o dinheiro. \
Quem ganha um presente não conta."""


def _answer(**fields: Any) -> dict[str, Any]:
    return {
        "intent": "expense",
        "description": None,
        "category": None,
        "payment_method": None,
        "amount": None,
        "person": None,
        **fields,
    }


EXAMPLES: tuple[tuple[str, dict[str, Any]], ...] = (
    (
        "açougue 82,40 no débito",
        _answer(description="Açougue", category="Mercado", payment_method="Débito", amount="82,40"),
    ),
    (
        "comprei um fone de 240 em 4x no itaú ontem",
        _answer(
            description="Fone",
            category="Compras pessoais",
            payment_method="Itaú",
            amount="240",
        ),
    ),
    (
        "colchão 10x de 189,90 dia 8/3",
        _answer(
            description="Colchão",
            category="Casa e decoração",
            amount="189,90",
        ),
    ),
    (
        "paguei 35 de táxi pro meu tio, ele vai me devolver",
        _answer(description="Táxi", category="Transporte", amount="35", person="tio"),
    ),
    ("táxi 20 e pastel 15", _answer(intent="multiple")),
    ("caiu meu salário, 3000", _answer(intent="other")),
)

MESSAGES: list[dict[str, str]] = [{"role": "system", "content": INSTRUCTIONS}]
for _text, _expected in EXAMPLES:
    MESSAGES += [
        {"role": "user", "content": _text},
        {"role": "assistant", "content": json.dumps(_expected, ensure_ascii=False)},
    ]

# Second question, only for messages with several expenses. It continues the same conversation, so
# that the first question stays as it was measured.
SPLIT_INSTRUCTIONS = """\
Separe os itens de uma mensagem, na ordem, um para cada valor. Não pule, não junte e não some. Em \
"text", copie só o pedaço da mensagem que fala do item, letra por letra, com as parcelas, a data, \
a forma de pagamento e a pessoa que estiverem junto dele. Os outros campos seguem as regras de \
antes. Mensagem: """

SPLIT_EXAMPLE = "fone 240 em 4x no itaú, caiu 90 do freela, açougue 82,40 e táxi 35 pro meu tio"
SPLIT_ANSWER = {
    "expenses": [
        {
            "text": "fone 240 em 4x no itaú",
            **_answer(
                description="Fone",
                category="Compras pessoais",
                payment_method="Itaú",
                amount="240",
            ),
        },
        {"text": "caiu 90 do freela", **_answer(intent="other", amount="90")},
        {
            "text": "açougue 82,40",
            **_answer(description="Açougue", category="Mercado", amount="82,40"),
        },
        {
            "text": "táxi 35 pro meu tio",
            **_answer(description="Táxi", category="Transporte", amount="35", person="tio"),
        },
    ]
}


def split_messages(text: str) -> list[dict[str, str]]:
    """A solved example comes first: small models copy a description of the fields."""
    multiple = json.dumps(_answer(intent="multiple"), ensure_ascii=False)
    return [
        *MESSAGES,
        {"role": "user", "content": text},
        {"role": "assistant", "content": multiple},
        {"role": "user", "content": SPLIT_INSTRUCTIONS + SPLIT_EXAMPLE},
        {"role": "assistant", "content": json.dumps(SPLIT_ANSWER, ensure_ascii=False)},
        {"role": "user", "content": SPLIT_INSTRUCTIONS + text},
    ]
