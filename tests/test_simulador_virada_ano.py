"""Simulador de compra: o mês de início escolhido vale mesmo quando cai no ano seguinte."""
from datetime import date

import pytest

import app.blueprints.projection as projection

LINHA_SIMULADA = "Simulação de compra"


@pytest.fixture
def hoje_dezembro(monkeypatch):
    monkeypatch.setattr(projection, "get_today_br", lambda: date(2026, 12, 11))


def _simular(auth_client, mes_inicio: str, **extra) -> str:
    data = {"sim_valor": "1200,00", "sim_parcelas": "3", "sim_mes_inicio": mes_inicio, **extra}
    res = auth_client.post("/projecao", data=data)
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_compra_iniciando_em_janeiro_entra_em_janeiro_e_fevereiro(auth_client, hoje_dezembro):
    # A projeção vai de dezembro/2026 a fevereiro/2027: 3x a partir de janeiro cabem 2 parcelas.
    html = _simular(auth_client, "1", sim_ano_inicio="2026")
    assert html.count(LINHA_SIMULADA) == 2


def test_compra_iniciando_em_dezembro_ocupa_os_tres_meses(auth_client, hoje_dezembro):
    html = _simular(auth_client, "12")
    assert html.count(LINHA_SIMULADA) == 3


def test_mes_fora_da_projecao_e_recusado(auth_client, hoje_dezembro):
    res = auth_client.post("/projecao", data={"sim_valor": "1200,00", "sim_parcelas": "3", "sim_mes_inicio": "6"})
    assert res.status_code == 400
