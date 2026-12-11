from __future__ import annotations
import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from flask import Blueprint, render_template, request, session, abort
from app.models import (
    ZERO, to_decimal, get_today_br, Categoria, CartaoCredito, Movimentacao,
    ContaPagar, Investimento, Bem, DespesaCartao, MetaPatrimonial, Divida, OrcamentoMensal,
    ContaBancaria, TransferenciaInterna, RegraCategoria
)
from app.services.financial_service import (
    calc_resumo_financeiro, build_faturas_virtuais, calc_cartoes_info,
    calc_metas_progresso, calc_alertas, calc_projecao_fluxo_caixa
)
from app.services.alertas import alertas_vencimento_proximo, alertas_orcamento, alertas_saldo_negativo
from app.services.patrimonio import calc_patrimonio, registrar_snapshot, reconstruir_historico, historico as historico_patrimonio_usuario
from app.services.recorrencias import detectar_recorrencias
from app.services.input_parsing import parse_int
from app.blueprints.auth import normal_user_required

dashboard_bp = Blueprint("dashboard", __name__)

@dashboard_bp.route("/", methods=["GET"])
@normal_user_required
def dashboard():
    hoje = get_today_br()
    uid = session["user_id"]
    view_mode = "anual" if request.args.get("view") == "anual" else "mensal"
    selected_month = parse_int(request.args.get("month"), default=hoje.month, minimum=1, maximum=12)
    selected_year = parse_int(request.args.get("year"), default=hoje.year, minimum=2000, maximum=2100)
    current_tab = request.args.get("tab", "tab-visao")

    categorias_despesa = Categoria.query.filter(Categoria.tipo.like('despesa%')).order_by(Categoria.nome.asc()).all()
    categorias_receita = Categoria.query.filter_by(tipo='receita').order_by(Categoria.nome.asc()).all()
    cartoes = CartaoCredito.query.filter_by(user_id=uid).all()

    if view_mode == "mensal":
        first_day = date(selected_year, selected_month, 1)
        _, last_d = calendar.monthrange(selected_year, selected_month)
        last_day = date(selected_year, selected_month, last_d)
    else:
        first_day = date(selected_year, 1, 1)
        last_day = date(selected_year, 12, 31)

    mov_query = Movimentacao.query.filter(
        Movimentacao.user_id == uid,
        Movimentacao.data_registro >= first_day,
        Movimentacao.data_registro <= last_day
    )
    contas_query = ContaPagar.query.filter(
        ContaPagar.user_id == uid,
        ContaPagar.data_vencimento >= first_day,
        ContaPagar.data_vencimento <= last_day
    )
    inv_query = Investimento.query.filter(
        Investimento.user_id == uid,
        Investimento.data_aporte >= first_day,
        Investimento.data_aporte <= last_day
    )

    if view_mode == "mensal":
        despesas_cartao = DespesaCartao.query.filter_by(
            user_id=uid, mes_fatura=selected_month, ano_fatura=selected_year
        ).all()
    else:
        despesas_cartao = DespesaCartao.query.filter_by(
            user_id=uid, ano_fatura=selected_year
        ).all()

    movimentacoes = mov_query.order_by(Movimentacao.data_registro.desc()).all()
    contas = contas_query.order_by(ContaPagar.data_vencimento.asc()).all()
    investimentos_mes = inv_query.order_by(Investimento.data_aporte.desc()).all()
    carteira_ativa = Investimento.query.filter_by(user_id=uid, resgatado=False).order_by(Investimento.data_aporte.desc()).all()
    metas_db = MetaPatrimonial.query.filter_by(user_id=uid).all()

    faturas_virtuais = build_faturas_virtuais(cartoes, despesas_cartao, view_mode, selected_month, selected_year)

    itens_cronograma = list(contas) + faturas_virtuais
    itens_cronograma.sort(key=lambda x: x.data_vencimento)

    alertas = calc_alertas(itens_cronograma, hoje)

    todas_despesas_pendentes = DespesaCartao.query.filter_by(user_id=uid, pago=False).all()
    todas_contas = ContaPagar.query.filter_by(user_id=uid).all()
    alertas += alertas_vencimento_proximo(todas_contas, hoje)
    cartoes_info = calc_cartoes_info(cartoes, todas_despesas_pendentes)
    metas_progresso = calc_metas_progresso(metas_db, carteira_ativa)

    resumo = calc_resumo_financeiro(movimentacoes, contas, despesas_cartao, investimentos_mes, carteira_ativa)
    total_receitas = resumo["total_receitas"]
    total_investido_mes = resumo["total_investido_mes"]
    total_contas_pendentes = resumo["total_contas_pendentes"]
    total_contas_pagas = resumo["total_contas_pagas"]
    saldo_consolidado = resumo["saldo_consolidado"]
    patrimonio_total_acumulado = resumo["patrimonio_total"]

    gastos_por_categoria: dict[str, Decimal] = {}
    for c in contas:
        gastos_por_categoria[c.categoria] = gastos_por_categoria.get(c.categoria, ZERO) + to_decimal(c.valor)
    for dc in despesas_cartao:
        gastos_por_categoria[dc.categoria] = gastos_por_categoria.get(dc.categoria, ZERO) + to_decimal(dc.valor)
    chart_labels = list(gastos_por_categoria.keys())
    chart_data = [float(val) for val in gastos_por_categoria.values()]

    receitas_por_categoria: dict[str, Decimal] = {}
    for m in movimentacoes:
        receitas_por_categoria[m.categoria] = receitas_por_categoria.get(m.categoria, ZERO) + to_decimal(m.valor)
    chart_labels_receitas = list(receitas_por_categoria.keys())
    chart_data_receitas = [float(val) for val in receitas_por_categoria.values()]

    orcamentos_db = OrcamentoMensal.query.filter_by(user_id=uid).order_by(OrcamentoMensal.categoria).all()
    orcamentos_progresso = []
    for orc in orcamentos_db:
        gasto_cat = gastos_por_categoria.get(orc.categoria, ZERO)
        pct = (gasto_cat / orc.limite * 100) if orc.limite > 0 else Decimal("0")
        orcamentos_progresso.append({
            'id': orc.id,
            'categoria': orc.categoria,
            'limite': orc.limite,
            'gasto': gasto_cat,
            'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        })
    alertas += alertas_orcamento(orcamentos_progresso)

    anual_receitas = [0.0] * 12
    anual_despesas = [0.0] * 12
    if view_mode == "anual":
        for m_item in movimentacoes:
            if m_item.data_registro:
                anual_receitas[m_item.data_registro.month - 1] += float(to_decimal(m_item.valor))
        for c_item in contas:
            if c_item.data_vencimento:
                anual_despesas[c_item.data_vencimento.month - 1] += float(to_decimal(c_item.valor))
        for dc_item in despesas_cartao:
            if dc_item.mes_fatura:
                anual_despesas[dc_item.mes_fatura - 1] += float(to_decimal(dc_item.valor))

    dividas_db = Divida.query.filter_by(user_id=uid).order_by(Divida.quitada.asc(), Divida.id.desc()).all()
    minhas_dividas = [d for d in dividas_db if d.tipo == 'eu_devo']
    total_devo_original = sum([to_decimal(d.valor_total) for d in minhas_dividas])
    total_devo_pago = sum([to_decimal(d.valor_pago) for d in minhas_dividas])
    total_devo_saldo = sum([d.saldo_devedor for d in minhas_dividas if not d.quitada])
    pct_devo_pago = int((total_devo_pago / total_devo_original * 100)) if total_devo_original > ZERO else 0

    me_devem_dividas = [d for d in dividas_db if d.tipo == 'me_devem']
    total_receber_original = sum([to_decimal(d.valor_total) for d in me_devem_dividas])
    total_receber_pago = sum([to_decimal(d.valor_pago) for d in me_devem_dividas])
    total_receber_saldo = sum([d.saldo_devedor for d in me_devem_dividas if not d.quitada])
    pct_receber_pago = int((total_receber_pago / total_receber_original * 100)) if total_receber_original > ZERO else 0

    total_ofertas_acordo = sum([1 for d in minhas_dividas if d.tem_acordo])
    total_economia_potencial = sum([d.economia_acordo for d in minhas_dividas if d.tem_acordo])
    total_economia_alcancada = sum([to_decimal(d.economia_gerada) for d in dividas_db if d.quitada and to_decimal(d.economia_gerada) > ZERO])

    meses_nomes = {
        1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
        5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
        9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
    }

    contas_bancarias = ContaBancaria.query.filter_by(user_id=uid, ativo=True).all()
    transferencias = TransferenciaInterna.query.filter_by(user_id=uid).order_by(
        TransferenciaInterna.data_transferencia.desc(),
        TransferenciaInterna.id.desc()
    ).all()
    saldo_total_contas = sum([c.saldo_atual for c in contas_bancarias]) if contas_bancarias else saldo_consolidado
    alertas += alertas_saldo_negativo(contas_bancarias)
    projecao_90d = calc_projecao_fluxo_caixa(user_id=uid, start_date=hoje, meses=3)

    # Patrimônio líquido: contas + investimentos + a receber − dívidas − faturas pendentes.
    a_receber = sum([d.saldo_devedor for d in me_devem_dividas if not d.quitada], ZERO)
    faturas_pendentes = sum([to_decimal(d.valor) for d in todas_despesas_pendentes], ZERO)
    bens = Bem.query.filter_by(user_id=uid).order_by(Bem.valor_atual.desc()).all()
    patrimonio = calc_patrimonio(
        saldos_contas=[c.saldo_atual for c in contas_bancarias] or [saldo_consolidado],
        investimentos=sum([to_decimal(i.valor_atual) for i in carteira_ativa], ZERO),
        a_receber=a_receber,
        dividas_a_pagar=total_devo_saldo,
        faturas_pendentes=faturas_pendentes,
        bens=sum([to_decimal(b.valor_atual) for b in bens], ZERO),
    )
    registrar_snapshot(uid, hoje, patrimonio["liquido"])
    reconstruir_historico(uid, hoje, patrimonio["liquido"])
    historico_patrimonio = historico_patrimonio_usuario(uid)

    recorrencias = detectar_recorrencias([(c.descricao, c.valor, c.data_vencimento) for c in todas_contas], ate=hoje)
    regras_categoria = RegraCategoria.query.filter_by(user_id=uid).order_by(RegraCategoria.palavra_chave).all()
    orcamento_categorias = [c.nome for c in categorias_despesa]

    return render_template(
        "dashboard.html",
        movimentacoes=movimentacoes,
        itens_cronograma=itens_cronograma,
        carteira_ativa=carteira_ativa,
        bens=bens,
        metas_progresso=metas_progresso,
        orcamentos_progresso=orcamentos_progresso,
        total_receitas=total_receitas,
        total_investido=total_investido_mes,
        total_contas_pendentes=total_contas_pendentes,
        total_contas_pagas=total_contas_pagas,
        alertas=alertas,
        cartoes_info=cartoes_info,
        saldo_consolidado=saldo_consolidado,
        saldo_total_contas=saldo_total_contas,
        contas_bancarias=contas_bancarias,
        transferencias=transferencias,
        projecao_90d=projecao_90d,
        patrimonio_total_acumulado=patrimonio_total_acumulado,
        chart_labels=chart_labels,
        chart_data=chart_data,
        chart_labels_receitas=chart_labels_receitas,
        chart_data_receitas=chart_data_receitas,
        view_mode=view_mode,
        selected_month=selected_month,
        selected_year=selected_year,
        meses_nomes=meses_nomes,
        hoje=hoje,
        categorias_despesa=categorias_despesa,
        categorias_receita=categorias_receita,
        cartoes=cartoes,
        despesas_cartao=despesas_cartao,
        current_tab=current_tab,
        anual_receitas=anual_receitas,
        anual_despesas=anual_despesas,
        metas=metas_db,
        dividas=dividas_db,
        minhas_dividas=minhas_dividas,
        me_devem_dividas=me_devem_dividas,
        total_devo_original=total_devo_original,
        total_devo_pago=total_devo_pago,
        total_devo_saldo=total_devo_saldo,
        pct_devo_pago=pct_devo_pago,
        total_receber_original=total_receber_original,
        total_receber_pago=total_receber_pago,
        total_receber_saldo=total_receber_saldo,
        pct_receber_pago=pct_receber_pago,
        total_ofertas_acordo=total_ofertas_acordo,
        total_economia_potencial=total_economia_potencial,
        total_economia_alcancada=total_economia_alcancada,
        patrimonio=patrimonio,
        historico_patrimonio=historico_patrimonio,
        recorrencias=recorrencias,
        regras_categoria=regras_categoria,
        orcamento_categorias=orcamento_categorias,
    )

@dashboard_bp.route("/ajuda", methods=["GET"])
@normal_user_required
def ajuda():
    return render_template("ajuda.html")

@dashboard_bp.route("/relatorio_pdf/<int:mes>/<int:ano>")
@normal_user_required
def relatorio_pdf(mes: int, ano: int):
    uid = session["user_id"]
    if not (0 <= mes <= 12) or not (2000 <= ano <= 2100):
        abort(404)
    if mes == 0:
        fd, ld, mes_texto = date(ano, 1, 1), date(ano, 12, 31), f"Ano Completo ({ano})"
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, ano_fatura=ano).all()
    else:
        fd = date(ano, mes, 1)
        _, last_d = calendar.monthrange(ano, mes)
        ld, mes_texto = date(ano, mes, last_d), f"{mes:02d}/{ano}"
        despesas_cartao = DespesaCartao.query.filter_by(user_id=uid, mes_fatura=mes, ano_fatura=ano).all()

    mov_query = Movimentacao.query.filter(
        Movimentacao.user_id == uid,
        Movimentacao.data_registro >= fd,
        Movimentacao.data_registro <= ld
    ).order_by(Movimentacao.data_registro.desc()).all()

    contas_query = ContaPagar.query.filter(
        ContaPagar.user_id == uid,
        ContaPagar.data_vencimento >= fd,
        ContaPagar.data_vencimento <= ld
    ).order_by(ContaPagar.data_vencimento.asc()).all()

    inv_query = Investimento.query.filter(
        Investimento.user_id == uid,
        Investimento.data_aporte >= fd,
        Investimento.data_aporte <= ld
    ).order_by(Investimento.data_aporte.desc()).all()

    class RelatorioItem:
        def __init__(self, data: date, desc: str, status: bool, valor: Decimal, categoria: str):
            self.data_vencimento = data
            self.descricao = desc
            self.pago = status
            self.valor = valor
            self.categoria = categoria

    despesas_completas = []
    for c in contas_query:
        despesas_completas.append(RelatorioItem(c.data_vencimento, c.descricao, c.pago, c.valor, c.categoria))

    for dc in despesas_cartao:
        cartao_nome = dc.cartao.nome if dc.cartao else "Cartão"
        despesas_completas.append(RelatorioItem(dc.data_compra, f"{dc.descricao} (Cartão {cartao_nome})", dc.pago, dc.valor, dc.categoria))

    despesas_completas.sort(key=lambda x: x.data_vencimento)

    total_receitas = sum([to_decimal(m.valor) for m in mov_query])
    total_despesas_pagas = sum([to_decimal(d.valor) for d in despesas_completas if d.pago])
    total_despesas_pendentes = sum([to_decimal(d.valor) for d in despesas_completas if not d.pago])
    total_investido = sum([to_decimal(i.valor_aporte) for i in inv_query])

    saldo_consolidado = total_receitas - total_despesas_pagas - total_investido

    return render_template(
        "relatorio.html",
        receitas=mov_query,
        despesas=despesas_completas,
        investimentos=inv_query,
        mes_texto=mes_texto,
        ano=ano,
        total_receitas=total_receitas,
        total_despesas_pagas=total_despesas_pagas,
        total_despesas_pendentes=total_despesas_pendentes,
        total_investido=total_investido,
        saldo=saldo_consolidado
    )

