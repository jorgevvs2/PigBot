from collections.abc import Iterable, Sequence
from decimal import Decimal

from app.bot.drafts import AlreadyRegistered, Preview
from app.domain.enums import PaymentMethod
from app.parsing.interpreter import MAX_TEXT_LENGTH
from app.parsing.receipt import MAX_CAPTION_LENGTH, ParsedReceipt, ReceiptReason
from app.parsing.schema import Reason

EXAMPLE = '"mercado 50 no pix" ou "tênis 300 em 3x no nubank"'

START_REPLY = (
    "Oi! Eu sou o Pig Bot. O registro de gastos por aqui ainda não está disponível. "
    "Por enquanto, use o site."
)
HELP_REPLY = (
    f"Oi! Eu sou o Pig Bot. Me conte um gasto, como {EXAMPLE}, confira o que entendi "
    "e toque em Confirmar. Ele aparece no site. Pode mandar vários de uma vez, como "
    '"mercado 50 e farmácia 30 no pix". Também leio a foto de um comprovante de Pix; '
    "escreva na legenda o que foi."
)
TEXT_REPLY = "Recebi sua mensagem. Ainda não sei registrar gastos, então nada foi salvo."
UNSUPPORTED_REPLY = "Por enquanto, só entendo mensagens de texto."
MAX_VOICE_SECONDS = 60
VOICE_OFF_REPLY = "Ainda não entendo áudio. Escreva o gasto, por favor."
VOICE_TOO_LONG_REPLY = f"O áudio é longo demais. Grave até {MAX_VOICE_SECONDS} segundos."
VOICE_SILENT_REPLY = "Não ouvi nada. Grave de novo ou escreva."
VOICE_FAILED_REPLY = "Não consegui transcrever o áudio. Escreva o gasto, por favor."
PDF_REPLY = "Ainda não leio PDF. Envie uma captura de tela do comprovante."
IMAGE_FILE_REPLY = "Envie a imagem como foto, não como arquivo."
PHOTO_FAILED_REPLY = "Não consegui baixar a imagem. Envie de novo daqui a pouco."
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
ASK_ITEM = "Qual deles?"
MAX_LABEL_LENGTH = 40

ERROR_REPLIES = {
    Reason.NOT_EXPENSE: (
        f"Só entendo gastos únicos e parcelados, como {EXAMPLE}. Para o resto, use o site."
    ),
    Reason.MULTIPLE: (
        "Vi mais de um gasto, mas não consegui separar todos com segurança. Mande um por mensagem."
    ),
    Reason.AMOUNT: 'Não achei o valor. Escreva em números, como "mercado 50" ou "mercado 12,90".',
    Reason.INSTALLMENTS: 'Não entendi as parcelas. Escreva como "300 em 3x" ou "3x de 100".',
    Reason.DATE: 'Não entendi a data. Use "ontem", "dia 5" ou "05/12".',
    Reason.TOO_LONG: f"A mensagem é longa demais. Use até {MAX_TEXT_LENGTH} caracteres.",
    Reason.INVALID: "Não consegui entender. Tente escrever de outro jeito.",
}

RECEIPT_REPLIES = {
    ReceiptReason.NOT_PIX: "Não reconheci um comprovante de Pix nesta imagem.",
    ReceiptReason.RECEIVED: "Só registro Pix enviados. Para dinheiro recebido, use o site.",
    ReceiptReason.SCHEDULED: ("Este Pix está agendado. Envie o comprovante depois do pagamento."),
    ReceiptReason.UNREADABLE: (
        'Não li o valor e a data com segurança. Escreva o gasto, como "mercado 50 no pix".'
    ),
    ReceiptReason.CAPTION_TOO_LONG: (
        f"A legenda é longa demais. Use até {MAX_CAPTION_LENGTH} caracteres."
    ),
}


def unsupported(*, voice: bool, receipts: bool) -> str:
    kinds = ["texto"]
    if voice:
        kinds.append("mensagens de voz")
    if receipts:
        kinds.append("fotos de comprovantes de Pix")
    if len(kinds) == 1:
        return UNSUPPORTED_REPLY
    return f"Por enquanto, só entendo {', '.join(kinds[:-1])} e {kinds[-1]}."


def money(value: Decimal) -> str:
    return "R$ " + f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


_HEARD_PREFIX = "🎤 Ouvi: "
_RECEIPT_PREFIX = "🧾 Comprovante"


def heard(transcript: str) -> str:
    """The first lines of the answer to a voice message."""
    if len(transcript) > MAX_TEXT_LENGTH:
        transcript = transcript[:MAX_TEXT_LENGTH] + "…"
    return f'{_HEARD_PREFIX}"{transcript}"\n\n'


def receipt_header(receipt: ParsedReceipt) -> str:
    """The first lines of the answer to a photo. Who received helps to notice a wrong one."""
    name = f": para {receipt.recipient}" if receipt.recipient else " de Pix"
    warning = "\n⚠️ Há mais de um valor na imagem. Confira." if receipt.other_amounts else ""
    return f"{_RECEIPT_PREFIX}{name}{warning}\n\n"


def header_in(message_text: str | None) -> str:
    """Finds those lines in a message, to keep them when its buttons change it."""
    if not message_text or not message_text.startswith((_HEARD_PREFIX, _RECEIPT_PREFIX)):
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
        lines += ["", card_warning(expense.payment_method)]
    return "\n".join(lines)


def card_warning(card: PaymentMethod | None) -> str:
    return (
        f"⚠️ Cadastre o fechamento e o vencimento do {card} no site, em Cartões, antes de confirmar."
    )


def batch_summary(previews: Sequence[Preview]) -> str:
    total = money(sum((preview.expense.total for preview in previews), Decimal(0)))
    count = f"{len(previews)} gastos" if len(previews) > 1 else "1 gasto"
    lines = [f"{count} (total {total})", ""]
    for number, preview in enumerate(previews, 1):
        expense, counts_on = preview.expense, preview.counts_on
        amount = money(expense.amount)
        if expense.total_months is not None:
            amount = f"{expense.total_months}x de {amount}"
        lines.append(f"{number}. {name(preview)} · {amount}")
        details = [expense.category, expense.payment_method, f"{expense.purchase_date:%d/%m/%Y}"]
        if counts_on is not None and counts_on != expense.purchase_date:
            label = "vence" if expense.total_months is None else "1ª parcela"
            details.append(f"{label} {counts_on:%d/%m/%Y}")
        if expense.person:
            details.append(f"de quem é: {expense.person}")
        lines.append("   " + " · ".join(detail for detail in details if detail))
    # In the order they appear, once each.
    for card in dict.fromkeys(p.expense.payment_method for p in previews if p.counts_on is None):
        lines += ["", card_warning(card)]
    return "\n".join(lines)


def name(preview: Preview) -> str:
    return preview.expense.description or preview.expense.category or "Gasto"


def item_label(number: int, preview: Preview) -> str:
    return _shortened(f"{number}. {name(preview)}")


def _shortened(label: str) -> str:
    return label if len(label) <= MAX_LABEL_LENGTH else label[: MAX_LABEL_LENGTH - 1] + "…"


def already_registered(error: AlreadyRegistered) -> str:
    """Also shown as a notice, where Telegram accepts at most 200 characters."""
    return (
        f"Este comprovante já foi registrado: {_shortened(error.description)}, "
        f"{money(error.amount)}, em {error.day:%d/%m/%Y}."
    )


def ask_batch_category(number: int, preview: Preview) -> str:
    return f"Qual é a categoria de {item_label(number, preview)}?"


def ask_batch_payment(numbers: Sequence[int], total: int) -> str:
    if len(numbers) == 1:
        return f"Como foi pago o {numbers[0]}?"
    if len(numbers) == total:
        which = "todos"
    else:
        which = ", ".join(f"o {n}" for n in numbers[:-1]) + f" e o {numbers[-1]}"
    return f"Como foram pagos {which}? Se forem diferentes, corrija depois em Editar."


def left_out(failures: Iterable[tuple[str, Reason]]) -> str:
    """Its own message, so that the buttons of the others do not erase it."""
    parts = [f'"{snippet}"\n{ERROR_REPLIES[reason]}' for snippet, reason in failures]
    return "\n\n".join(["⚠️ Ficou de fora:", *parts])
