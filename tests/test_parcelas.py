from __future__ import annotations
from decimal import Decimal

import pytest

from app.services.parcelas import dividir_em_parcelas


def test_divisao_que_nao_fecha_em_centavos_soma_exatamente_o_total():
    partes = dividir_em_parcelas(Decimal("100.00"), 3)
    assert partes == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
    assert sum(partes) == Decimal("100.00")


def test_divisao_exata_gera_parcelas_iguais():
    assert dividir_em_parcelas(Decimal("90.00"), 3) == [Decimal("30.00")] * 3


def test_parcela_unica_recebe_o_total_inteiro():
    assert dividir_em_parcelas(Decimal("49.90"), 1) == [Decimal("49.90")]


@pytest.mark.parametrize("total, n", [
    ("0.01", 12), ("999.99", 7), ("1234.56", 60), ("10.00", 6), ("0.05", 2),
])
def test_soma_sempre_igual_ao_total(total, n):
    total = Decimal(total)
    partes = dividir_em_parcelas(total, n)
    assert len(partes) == n
    assert sum(partes) == total
    assert all(p >= 0 for p in partes)


def test_total_com_mais_de_duas_casas_e_arredondado_antes_de_dividir():
    partes = dividir_em_parcelas(Decimal("10.005"), 2)
    assert sum(partes) == Decimal("10.01")


def test_numero_de_parcelas_invalido_e_recusado():
    with pytest.raises(ValueError):
        dividir_em_parcelas(Decimal("10.00"), 0)
