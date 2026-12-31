import pytest

from app.parsing.numbers import normalize_numbers


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("cinquenta reais", "50 reais"),
        ("Cinquenta reais.", "50 reais."),
        ("cento e vinte e três", "123"),
        ("cem reais", "100 reais"),
        ("mil reais", "1000 reais"),
        ("mil e duzentos", "1200"),
        ("mil e cinquenta", "1050"),
        ("dois mil e quinhentos", "2500"),
        ("dois mil trezentos e vinte", "2320"),
        ("duzentas e uma", "201"),
        # Cents, when the words cannot be a single number.
        ("doze e noventa", "12,90"),
        ("três e cinquenta", "3,50"),
        ("trinta e dois e cinquenta", "32,50"),
        ("cem e vinte", "100,20"),
        ("cinquenta reais e trinta centavos", "50,30 reais"),
        ("cinquenta reais e trinta no pix", "50,30 reais no pix"),
        ("12 reais e 90 centavos", "12,90 reais"),
        ("12 reais e 5 centavos", "12,05 reais"),
        ("um real e vinte", "1,20 real"),
        ("oitenta centavos", "0,80"),
        # Installments and dates.
        ("trezentos em três vezes", "300 em 3 vezes"),
        ("três parcelas de cem", "3 parcelas de 100"),
        ("cem reais e três vezes", "100 reais e 3 vezes"),
        ("dia cinco", "dia 5"),
        ("dia vinte e um de março", "dia 21 de março"),
        ("em uma vez", "em 1 vez"),
        # Digits mixed with words.
        ("2 mil", "2 mil"),
        ("2 mil e quinhentos", "2500"),
        ("2 mil em 10 vezes", "2 mil em 10 vezes"),
        ("2 mil e 10 vezes", "2 mil e 10 vezes"),
        # Cents that the transcription writes as two numbers.
        ("ração 189 e 90 no pix", "ração 189,90 no pix"),
        ("ração 189 e 90 reais", "ração 189,90 reais"),
        ("1.189 e 90", "1.189,90"),
        ("189 e noventa", "189,90"),
        ("3x de 189 e 90", "3x de 189,90"),
        ("189 e 90 em 3 vezes", "189,90 em 3 vezes"),
        ("300 e 10 vezes", "300 e 10 vezes"),
        ("189 e 5", "189 e 5"),
        ("2000 e 50", "2000 e 50"),
        ("2.000 e 50", "2.000 e 50"),
        ("10 e 20 e 30", "10 e 20 e 30"),
        ("dia 5 e 30 reais", "dia 5 e 30 reais"),
        ("dias 10 e 15", "dias 10 e 15"),
        ("10 e 15 de março", "10 e 15 de março"),
        ("10/03 e 15/03", "10/03 e 15/03"),
        ("12,50 e 30", "12,50 e 30"),
        # Not numbers, or not clear enough.
        ("uma pizza de quarenta", "uma pizza de 40"),
        ("um tênis", "um tênis"),
        ("na segunda", "na segunda"),
        ("dois cinquenta", "dois cinquenta"),
        ("vinte cinco reais", "vinte cinco reais"),
        ("quarentena", "quarentena"),
        ("mercado 50 no pix", "mercado 50 no pix"),
        ("sofá 1.234,56 em 3x", "sofá 1.234,56 em 3x"),
        ("cinquenta no mercado e trinta na farmácia", "50 no mercado e 30 na farmácia"),
        ("", ""),
    ],
)
def test_normalize_numbers(text: str, expected: str) -> None:
    assert normalize_numbers(text) == expected
