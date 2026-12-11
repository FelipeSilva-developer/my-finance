from __future__ import annotations
from decimal import Decimal
from flask import Blueprint, abort, request, render_template, session
from app.models import ZERO, get_today_br
from app.services.financial_service import calc_projecao_fluxo_caixa, simular_despesa_fluxo
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import parse_decimal_br, parse_int

projection_bp = Blueprint("projection", __name__)

MAX_PARCELAS_SIMULADAS = 12


def _parametros_simulacao(hoje, projecao_base: dict) -> dict:
    """Parâmetros da simulação vindos do formulário. Entrada inválida = 400; parcelas são limitadas a 1..12.

    O ano do mês de início sai da própria projeção: na virada do ano, "janeiro" é o do ano seguinte.
    Um mês que não está na projeção é recusado.
    """
    form = request.form
    mes_inicio = parse_int(form.get("sim_mes_inicio"), default=hoje.month, minimum=1, maximum=12)
    anos = {m["mes"]: m["ano"] for m in projecao_base["meses"]}
    if mes_inicio not in anos:
        abort(400)
    return dict(
        sim_valor=parse_decimal_br(form.get("sim_valor"), minimum=Decimal("0.01")),
        sim_parcelas=max(1, min(MAX_PARCELAS_SIMULADAS, parse_int(form.get("sim_parcelas"), default=1))),
        sim_mes_inicio=mes_inicio,
        sim_ano_inicio=anos[mes_inicio],
    )


@projection_bp.route("/projecao", methods=["GET", "POST"])
@normal_user_required
def view_projecao():
    user_id = session["user_id"]
    hoje = get_today_br()

    # Projeção base
    projecao_base = calc_projecao_fluxo_caixa(user_id=user_id, start_date=hoje, meses=3)

    params = {
        "sim_valor": ZERO,
        "sim_parcelas": 1,
        "sim_mes_inicio": hoje.month,
        "sim_ano_inicio": hoje.year,
    }
    simulacao = None
    if request.method == "POST":
        params = _parametros_simulacao(hoje, projecao_base)
        simulacao = simular_despesa_fluxo(
            projecao_base=projecao_base,
            valor_total=params["sim_valor"],
            parcelas=params["sim_parcelas"],
            mes_inicio=params["sim_mes_inicio"],
            ano_inicio=params["sim_ano_inicio"]
        )

    return render_template(
        "tabs/projection.html",
        projecao=simulacao if simulacao else projecao_base,
        projecao_base=projecao_base,
        is_simulacao=(simulacao is not None),
        hoje=hoje,
        **params
    )
