from __future__ import annotations
from decimal import Decimal

import pytest
from werkzeug.exceptions import HTTPException

from app.services.input_parsing import parse_decimal_br


def test_valor_vazio_com_minimo_positivo_e_recusado_em_vez_de_virar_zero():
    with pytest.raises(HTTPException) as erro:
        parse_decimal_br("", minimum=Decimal("0.01"))
    assert erro.value.code == 400


def test_valor_none_com_minimo_positivo_e_recusado():
    with pytest.raises(HTTPException) as erro:
        parse_decimal_br(None, minimum=Decimal("0.01"))
    assert erro.value.code == 400


def test_valor_vazio_sem_minimo_continua_sendo_zero():
    assert parse_decimal_br("") == Decimal("0.00")
    assert parse_decimal_br(None) == Decimal("0.00")


def test_valor_vazio_sem_limite_inferior_continua_sendo_zero():
    assert parse_decimal_br("", minimum=None) == Decimal("0.00")


def test_negativo_aceito_quando_nao_ha_minimo():
    assert parse_decimal_br("-150,5", minimum=None) == Decimal("-150.50")
