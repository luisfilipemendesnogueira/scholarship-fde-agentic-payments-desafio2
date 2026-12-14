import base64

import pytest

from buyer.pagamentos.carteira import endereco_da_chave_publica


@pytest.mark.parametrize(
    ("chave_base64", "endereco_esperado"),
    [
        (
            "MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAEEc8FeNT4yESytGSkDLcjwVVPiOEl"
            "RUOhMPRw5Co9eHXca6Qni4xDlIsRC+kG442ajuwYTbV6dX9I3ZOfr0VglA==",
            "0x56f068ba9Fed604E60d9fE50fa73B83F5dA7aB9f",
        ),
        (
            "MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAEEa+pLKjLOetCDrPYRfNjUpbadaV0"
            "qMZLerlG4podlfe5dChCH0u/3BNjCNW+EzsumwIN1CN4otKDnv/BuzHSaA==",
            "0x26509a79B8470B05848DaAf506f695b04F39B0dd",
        ),
    ],
)
def test_chave_publica_produz_endereco_esperado(
    chave_base64: str,
    endereco_esperado: str,
) -> None:
    chave_der = base64.b64decode(chave_base64)

    assert endereco_da_chave_publica(chave_der) == endereco_esperado


def test_rejeita_dados_que_nao_representam_uma_chave() -> None:
    with pytest.raises(ValueError):
        endereco_da_chave_publica(b"isto nao e uma chave publica")
