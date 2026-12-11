from __future__ import annotations
from datetime import date
from decimal import Decimal
from app.models import db, PatrimonioSnapshot, ZERO, to_decimal


def calc_patrimonio(
    saldos_contas: list[Decimal],
    investimentos: Decimal,
    a_receber: Decimal,
    dividas_a_pagar: Decimal,
    faturas_pendentes: Decimal,
) -> dict:
    """Patrimônio líquido = tudo que possuo/recebo − tudo que devo.

    Conta no negativo (cheque especial) é dívida com o banco: entra nos passivos.
    """
    saldos = [to_decimal(s) for s in saldos_contas]
    saldo_contas = sum((s for s in saldos if s > ZERO), ZERO)
    contas_negativas = -sum((s for s in saldos if s < ZERO), ZERO)
    ativos = saldo_contas + to_decimal(investimentos) + to_decimal(a_receber)
    passivos = contas_negativas + to_decimal(dividas_a_pagar) + to_decimal(faturas_pendentes)
    return {
        "saldo_contas": saldo_contas,
        "contas_negativas": contas_negativas,
        "investimentos": to_decimal(investimentos),
        "a_receber": to_decimal(a_receber),
        "dividas_a_pagar": to_decimal(dividas_a_pagar),
        "faturas_pendentes": to_decimal(faturas_pendentes),
        "ativos": ativos,
        "passivos": passivos,
        "liquido": ativos - passivos,
    }


def registrar_snapshot(user_id: int, hoje: date, valor: Decimal) -> None:
    """Guarda (ou atualiza) o patrimônio do dia, no máximo um registro por dia."""
    snap = PatrimonioSnapshot.query.filter_by(user_id=user_id, data=hoje).first()
    if snap is None:
        db.session.add(PatrimonioSnapshot(user_id=user_id, data=hoje, valor=valor))
    else:
        snap.valor = valor
    db.session.commit()


def historico(user_id: int, limite: int = 365) -> list[dict]:
    snaps = (PatrimonioSnapshot.query.filter_by(user_id=user_id)
             .order_by(PatrimonioSnapshot.data.desc()).limit(limite).all())
    return [{"data": s.data.isoformat(), "valor": float(to_decimal(s.valor))} for s in reversed(snaps)]
