"""Regressões encontradas na auditoria aba por aba (dez/2026)."""
from datetime import date
from decimal import Decimal

from app.services.patrimonio import calc_patrimonio
from app.services.recorrencias import detectar_recorrencias


def test_overdrawn_account_counts_as_liability_not_as_negative_asset():
    p = calc_patrimonio(
        saldos_contas=[Decimal("7.88"), Decimal("-837.82")],
        investimentos=Decimal("838.14"),
        a_receber=Decimal("0"),
        dividas_a_pagar=Decimal("1713.94"),
        faturas_pendentes=Decimal("122.97"),
    )
    assert p["saldo_contas"] == Decimal("7.88")
    assert p["contas_negativas"] == Decimal("837.82")
    assert p["ativos"] == Decimal("846.02")
    assert p["passivos"] == Decimal("2674.73")
    assert p["liquido"] == Decimal("-1828.71")


def test_future_installments_do_not_count_as_detected_recurrence():
    contas = [
        ("Móveis (1/12)", Decimal("100"), date(2026, 10, 7)),
        ("Móveis (2/12)", Decimal("100"), date(2026, 11, 7)),
        ("Móveis (3/12)", Decimal("100"), date(2026, 12, 7)),
        ("Móveis (4/12)", Decimal("100"), date(2027, 1, 7)),
        ("Móveis (5/12)", Decimal("100"), date(2027, 2, 7)),
    ]
    achados = detectar_recorrencias(contas, ate=date(2026, 12, 11))
    assert achados[0]["meses"] == 3
    assert achados[0]["ultimo"] == date(2026, 12, 7)


def test_debt_progress_reads_as_paid_not_used(app, auth_client):
    from app.models import db, Divida
    with app.app_context():
        db.session.add(Divida(
            user_id=2, tipo="eu_devo", descricao="Acordo X", credor="Banco",
            valor_total=Decimal("1000.00"), valor_pago=Decimal("500.00"),
            total_parcelas=10, parcelas_pagas=5, valor_parcela=Decimal("100.00"),
            data_vencimento=date(2027, 1, 10),
        ))
        db.session.commit()
    html = auth_client.get("/?tab=tab-dividas").get_data(as_text=True)
    assert "Acordo X" in html
    assert "50% pago" in html
    assert "50% utilizado" not in html
