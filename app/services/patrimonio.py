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
    bens: Decimal = ZERO,
) -> dict:
    """Patrimônio líquido = tudo que possuo/recebo − tudo que devo.

    Conta no negativo (cheque especial) é dívida com o banco: entra nos passivos.
    Bens (imóvel, veículo) entram nos ativos pelo valor de mercado.
    """
    saldos = [to_decimal(s) for s in saldos_contas]
    saldo_contas = sum((s for s in saldos if s > ZERO), ZERO)
    contas_negativas = -sum((s for s in saldos if s < ZERO), ZERO)
    ativos = saldo_contas + to_decimal(investimentos) + to_decimal(a_receber) + to_decimal(bens)
    passivos = contas_negativas + to_decimal(dividas_a_pagar) + to_decimal(faturas_pendentes)
    return {
        "saldo_contas": saldo_contas,
        "contas_negativas": contas_negativas,
        "investimentos": to_decimal(investimentos),
        "bens": to_decimal(bens),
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


def _fluxos_por_dia(user_id: int, desde: date, ate: date) -> dict[date, Decimal]:
    """Quanto cada dia mudou o patrimônio: receitas menos despesas e compras no cartão.

    Transferências, aportes, pagamento de fatura e parcela de dívida cadastrada só trocam
    dinheiro de lugar (o caixa cai e o passivo cai junto), por isso não entram.
    """
    from app.models import Movimentacao, ContaPagar, DespesaCartao, Divida
    from app.services.recorrencias import _normalizar

    dividas = {_normalizar(d.descricao) for d in Divida.query.filter_by(user_id=user_id, tipo="eu_devo").all()}
    fluxos: dict[date, Decimal] = {}

    def somar(dia: date, valor) -> None:
        if desde <= dia <= ate:
            fluxos[dia] = fluxos.get(dia, ZERO) + to_decimal(valor)

    for m in Movimentacao.query.filter_by(user_id=user_id).all():
        somar(m.data_registro, m.valor)
    for c in ContaPagar.query.filter_by(user_id=user_id, pago=True).all():
        if _normalizar(c.descricao) not in dividas:
            somar(c.data_vencimento, -to_decimal(c.valor))
    for dc in DespesaCartao.query.filter_by(user_id=user_id).all():
        somar(dc.data_compra, -to_decimal(dc.valor))
    return fluxos


def reconstruir_historico(user_id: int, hoje: date, liquido_hoje: Decimal, dias: int = 31) -> None:
    """Preenche os dias passados que não têm foto, desfazendo os lançamentos posteriores.

    Patrimônio no fim do dia D = patrimônio de hoje − tudo que entrou/saiu depois de D.
    Só dias com lançamento viram ponto, e fotos já gravadas nunca são trocadas.
    Rendimento de investimentos não é desfeito (não há registro diário dele).
    """
    from datetime import timedelta

    inicio = hoje - timedelta(days=dias)
    fluxos = _fluxos_por_dia(user_id, inicio, hoje)
    existentes = {s.data for s in PatrimonioSnapshot.query.filter_by(user_id=user_id)
                  .filter(PatrimonioSnapshot.data >= inicio).all()}

    valor = to_decimal(liquido_hoje)
    if hoje not in existentes:
        db.session.add(PatrimonioSnapshot(user_id=user_id, data=hoje, valor=valor))
    valor -= fluxos.get(hoje, ZERO)
    for dia in sorted((d for d in fluxos if d < hoje), reverse=True):
        if dia not in existentes:
            db.session.add(PatrimonioSnapshot(user_id=user_id, data=dia, valor=valor))
        valor -= fluxos[dia]
    db.session.commit()
