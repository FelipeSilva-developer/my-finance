from __future__ import annotations
from datetime import date
from flask import Blueprint, request, render_template, session, redirect, url_for
from app.models import to_decimal, ZERO, get_today_br
from app.services.financial_service import calc_projecao_fluxo_caixa, simular_despesa_fluxo
from app.blueprints.auth import normal_user_required

projection_bp = Blueprint("projection", __name__)

@projection_bp.route("/projecao", methods=["GET", "POST"])
@normal_user_required
def view_projecao():
    user_id = session["user_id"]
    hoje = get_today_br()
    
    # Projeção base
    projecao_base = calc_projecao_fluxo_caixa(user_id=user_id, start_date=hoje, meses=3)
    
    simulacao = None
    sim_valor = ZERO
    sim_parcelas = 1
    sim_mes_inicio = hoje.month
    sim_ano_inicio = hoje.year

    if request.method == "POST":
        sim_valor = to_decimal(request.form.get("sim_valor"))
        try:
            sim_parcelas = max(1, min(12, int(request.form.get("sim_parcelas", 1))))
            sim_mes_inicio = int(request.form.get("sim_mes_inicio", hoje.month))
            sim_ano_inicio = int(request.form.get("sim_ano_inicio", hoje.year))
        except (ValueError, TypeError):
            sim_parcelas = 1

        if sim_valor > ZERO:
            simulacao = simular_despesa_fluxo(
                projecao_base=projecao_base,
                valor_total=sim_valor,
                parcelas=sim_parcelas,
                mes_inicio=sim_mes_inicio,
                ano_inicio=sim_ano_inicio
            )

    return render_template(
        "tabs/projection.html",
        projecao=simulacao if simulacao else projecao_base,
        projecao_base=projecao_base,
        is_simulacao=(simulacao is not None),
        sim_valor=sim_valor,
        sim_parcelas=sim_parcelas,
        sim_mes_inicio=sim_mes_inicio,
        sim_ano_inicio=sim_ano_inicio,
        hoje=hoje
    )

