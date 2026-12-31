from decimal import Decimal

from app.bot.drafts import Preview
from app.parsing.interpreter import MAX_TEXT_LENGTH
from app.parsing.schema import Reason

EXAMPLE = '"mercado 50 no pix" ou "tênis 300 em 3x no nubank"'

START_REPLY = (
    "Oi! Eu sou o Pig Bot. O registro de gastos por aqui ainda não está disponível. "
    "Por enquanto, use o site."
)
HELP_REPLY = (
    f"Oi! Eu sou o Pig Bot. Me conte um gasto, como {EXAMPLE}, confira o que entendi "
    "e toque em Confirmar. Ele aparece no site."
)
TEXT_REPLY = "Recebi sua mensagem. Ainda não sei registrar gastos, então nada foi salvo."
UNSUPPORTED_REPLY = "Por enquanto, só entendo mensagens de texto."
UNSUPPORTED_WITH_VOICE_REPLY = "Por enquanto, só entendo texto e mensagens de voz."
MAX_VOICE_SECONDS = 60
VOICE_OFF_REPLY = "Ainda não entendo áudio. Escreva o gasto, por favor."
VOICE_TOO_LONG_REPLY = f"O áudio é longo demais. Grave até {MAX_VOICE_SECONDS} segundos."
VOICE_SILENT_REPLY = "Não ouvi nada. Grave de novo ou escreva."
VOICE_FAILED_REPLY = "Não consegui transcrever o áudio. Escreva o gasto, por favor."
UNAVAILABLE_REPLY = (
    "Não consegui interpretar agora, porque o modelo não respondeu. Tente de novo daqui a pouco."
)
DATABASE_REPLY = (
    "Entendi o gasto, mas não consegui guardar, porque o banco não respondeu. "
    "Envie de novo daqui a pouco."
)
CANCELLED_REPLY = "Cancelado. Nada foi salvo."
SAVED_PREFIX = "✅ Salvo\n"

# Notices shown when a button cannot do its job.
GONE_NOTICE = "Este gasto já foi respondido ou expirou."
INCOMPLETE_NOTICE = "Falta a categoria ou a forma de pagamento."
CARD_NOTICE = "Cadastre o fechamento e o vencimento do cartão no site e toque de novo."
DATABASE_NOTICE = "O banco não respondeu. Tente de novo daqui a pouco."

ASK_CATEGORY = "Qual é a categoria?"
ASK_PAYMENT = "Como foi pago?"

ERROR_REPLIES = {
    Reason.NOT_EXPENSE: (
        f"Só entendo gastos únicos e parcelados, como {EXAMPLE}. Para o resto, use o site."
    ),
    Reason.MULTIPLE: "Parece que há mais de um gasto aí. Mande um por mensagem.",
    Reason.AMOUNT: 'Não achei o valor. Escreva em números, como "mercado 50" ou "mercado 12,90".',
    Reason.INSTALLMENTS: 'Não entendi as parcelas. Escreva como "300 em 3x" ou "3x de 100".',
    Reason.DATE: 'Não entendi a data. Use "ontem", "dia 5" ou "05/12".',
    Reason.TOO_LONG: f"A mensagem é longa demais. Use até {MAX_TEXT_LENGTH} caracteres.",
    Reason.INVALID: "Não consegui entender. Tente escrever de outro jeito.",
}


def money(value: Decimal) -> str:
    return "R$ " + f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


_HEARD_PREFIX = "🎤 Ouvi: "


def heard(transcript: str) -> str:
    """The first lines of the answer to a voice message."""
    if len(transcript) > MAX_TEXT_LENGTH:
        transcript = transcript[:MAX_TEXT_LENGTH] + "…"
    return f'{_HEARD_PREFIX}"{transcript}"\n\n'


def heard_in(message_text: str | None) -> str:
    """Finds those lines in a message, to keep them when its buttons change it."""
    if not message_text or not message_text.startswith(_HEARD_PREFIX):
        return ""
    return message_text.partition("\n\n")[0] + "\n\n"


def summary(preview: Preview) -> str:
    expense, counts_on = preview.expense, preview.counts_on
    amount = money(expense.amount)
    if expense.total_months is not None:
        amount = f"{expense.total_months}x de {amount} (total {money(expense.total)})"
    lines = [expense.description] if expense.description else []
    lines.append(amount)
    if expense.category:
        lines.append(f"Categoria: {expense.category}")
    if expense.payment_method:
        lines.append(f"Pagamento: {expense.payment_method}")
    if counts_on == expense.purchase_date:
        lines.append(f"Data: {expense.purchase_date:%d/%m/%Y}")
    else:
        lines.append(f"Compra: {expense.purchase_date:%d/%m/%Y}")
        if counts_on is not None:
            label = "Vencimento" if expense.total_months is None else "1ª parcela"
            lines.append(f"{label}: {counts_on:%d/%m/%Y}")
    if expense.person:
        lines.append(f"De quem é: {expense.person}")
    if counts_on is None:
        lines += [
            "",
            f"⚠️ Cadastre o fechamento e o vencimento do {expense.payment_method} no site, "
            "em Cartões, antes de confirmar.",
        ]
    return "\n".join(lines)
