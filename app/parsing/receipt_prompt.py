"""The two questions about the image of a Pix receipt, and the form of the second answer."""

from typing import Literal

from pydantic import BaseModel

from app.domain.enums import EXPENSE_CATEGORIES

TRANSCRIBE = (
    "Transcreva todo o texto visível nesta imagem, linha por linha, sem comentar. "
    "Se não houver texto, responda VAZIO."
)
EXTRACT = """\
Leia este comprovante de Pix. Responda só com o JSON. O que não estiver legível é null.
amount: valor transferido, copiado como aparece. Nunca o saldo nem a tarifa.
date: data do pagamento, no formato AAAA-MM-DD.
recipient: nome de quem recebeu, não de quem pagou.
category: a categoria do gasto segundo a legenda. null se não houver legenda ou se ela não \
indicar."""


class RawReceipt(BaseModel):
    """What the LLM answers. No defaults, so that the JSON Schema requires every field."""

    amount: str | None
    # YYYY-MM-DD. A string, because what cannot be read is refused by us, not retried.
    date: str | None
    recipient: str | None
    category: Literal[tuple(c.value for c in EXPENSE_CATEGORIES)] | None  # type: ignore[valid-type]


def extract_question(caption: str | None) -> str:
    caption = (caption or "").strip()
    return f"{EXTRACT}\nLegenda escrita pela pessoa: {caption}" if caption else EXTRACT
