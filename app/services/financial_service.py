from __future__ import annotations
import calendar
import copy
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import extract
from app.services.parcelas import dividir_em_parcelas
from app.models import (
    db, ZERO, to_decimal, Movimentacao, ContaPagar, Investimento,
    CartaoCredito, DespesaCartao, MetaPatrimonial, Divida, FaturaVirtual,
    ContaBancaria, TransferenciaInterna, get_today_br
)

def adicionar_meses(orig_date: date, months: int) -> date:
    target_month = orig_date.month + months
    target_year = orig_date.year + (target_month - 1) // 12
    target_month = (target_month - 1) % 12 + 1
    _, max_day = calendar.monthrange(target_year, target_month)
    target_day = min(orig_date.day, max_day)
    return date(target_year, target_month, target_day)

def calcular_fatura(data_compra: date, dia_fechamento: int, parcela_n: int) -> tuple[int, int]:
    dt = adicionar_meses(data_compra, parcela_n)
    if data_compra.day >= dia_fechamento:
        dt = adicionar_meses(dt, 1)
    return dt.month, dt.year


def calc_resumo_financeiro(
    movimentacoes: list[Movimentacao],
    contas: list[ContaPagar],
    despesas_cartao: list[DespesaCartao],
    investimentos_mes: list[Investimento],
    carteira_ativa: list[Investimento]
) -> dict:
    total_receitas = sum([to_decimal(m.valor) for m in movimentacoes])
    total_investido_mes = sum([to_decimal(i.valor_aporte) for i in investimentos_mes])
    
    total_contas_pagas = (
        sum([to_decimal(c.valor) for c in contas if c.pago]) +
        sum([to_decimal(dc.valor) for dc in despesas_cartao if dc.pago])
    )
    total_contas_pendentes = (
        sum([to_decimal(c.valor) for c in contas if not c.pago]) +
        sum([to_decimal(dc.valor) for dc in despesas_cartao if not dc.pago])
    )
    
    saldo_consolidado = total_receitas - total_contas_pagas - total_investido_mes
    patrimonio_total = sum([to_decimal(i.valor_atual) for i in carteira_ativa])
    
    return {
        "total_receitas": total_receitas,
        "total_contas_pagas": total_contas_pagas,
        "total_contas_pendentes": total_contas_pendentes,
        "total_investido_mes": total_investido_mes,
        "saldo_consolidado": saldo_consolidado,
        "patrimonio_total": patrimonio_total,
    }

def calc_resumo_mensal(
    movimentacoes: list[Movimentacao],
    contas: list[ContaPagar],
    despesas_cartao: list[DespesaCartao],
    investimentos: list[Investimento],
) -> list[dict]:
    """Os 12 meses do ano com a mesma fórmula do resumo do período: a soma dos saldos é o saldo do ano."""
    meses = []
    for mes in range(1, 13):
        r = calc_resumo_financeiro(
            [m for m in movimentacoes if m.data_registro.month == mes],
            [c for c in contas if c.data_vencimento.month == mes],
            [dc for dc in despesas_cartao if dc.mes_fatura == mes],
            [i for i in investimentos if i.data_aporte.month == mes],
            [],
        )
        meses.append({
            "mes": mes,
            "receitas": r["total_receitas"],
            "contas_pagas": r["total_contas_pagas"],
            "aportes": r["total_investido_mes"],
            "saldo": r["saldo_consolidado"],
        })
    return meses


def build_faturas_virtuais(
    cartoes: list[CartaoCredito],
    despesas_cartao: list[DespesaCartao],
    view_mode: str,
    selected_month: int,
    selected_year: int
) -> list[FaturaVirtual]:
    faturas: list[FaturaVirtual] = []
    for cartao in cartoes:
        if view_mode == "mensal":
            desp_cartao = [dc for dc in despesas_cartao if dc.cartao_id == cartao.id]
            if desp_cartao:
                faturas.append(FaturaVirtual(
                    cartao.id, cartao.nome, selected_month, selected_year, cartao.dia_vencimento, desp_cartao
                ))
        else:
            desp_by_mes: dict[int, list[DespesaCartao]] = {}
            for dc in despesas_cartao:
                if dc.cartao_id == cartao.id:
                    desp_by_mes.setdefault(dc.mes_fatura, []).append(dc)
            for mes, desps in desp_by_mes.items():
                faturas.append(FaturaVirtual(
                    cartao.id, cartao.nome, mes, selected_year, cartao.dia_vencimento, desps
                ))
    return faturas

def calc_cartoes_info(cartoes: list[CartaoCredito], despesas_pendentes: list[DespesaCartao]) -> list[dict]:
    cartoes_info = []
    for c in cartoes:
        uso = sum([to_decimal(d.valor) for d in despesas_pendentes if d.cartao_id == c.id])
        limite = to_decimal(c.limite)
        pct = (uso / limite * 100) if limite > ZERO else ZERO
        cartoes_info.append({
            'id': c.id,
            'nome': c.nome,
            'limite': limite,
            'uso': uso,
            'disponivel': max(ZERO, limite - uso),
            'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        })
    return cartoes_info

def calc_metas_progresso(metas: list[MetaPatrimonial], carteira_ativa: list[Investimento]) -> list[dict]:
    progresso = []
    for meta in metas:
        aportes_meta = [i for i in carteira_ativa if i.meta_id == meta.id]
        total_acumulado = sum([to_decimal(i.valor_atual) for i in aportes_meta])
        alvo = to_decimal(meta.valor_alvo)
        pct = (total_acumulado / alvo * Decimal("100")) if alvo > ZERO else ZERO
        restante = max(ZERO, alvo - total_acumulado)
        sugestao = (restante / Decimal(meta.prazo_meses)) if (restante > ZERO and meta.prazo_meses > 0) else ZERO
        progresso.append({
            'id': meta.id,
            'objetivo': meta.objetivo,
            'valor_alvo': alvo,
            'total_acumulado': total_acumulado,
            'restante': restante,
            'pct': float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
            'prazo_meses': meta.prazo_meses,
            'sugestao_mensal': sugestao
        })
    return progresso

def calc_alertas(itens_cronograma: list, hoje: date) -> list[str]:
    alertas = []
    vencidas = sum(1 for c in itens_cronograma if not c.pago and c.data_vencimento < hoje)
    vencendo_hoje = sum(1 for c in itens_cronograma if not c.pago and c.data_vencimento == hoje)
    if vencidas > 0:
        alertas.append(f"Atenção: Você tem {vencidas} conta(s) em atraso.")
    if vencendo_hoje > 0:
        alertas.append(f"Lembrete: Você tem {vencendo_hoje} conta(s) com vencimento hoje.")
    return alertas


MESES_PT_BR = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]

def calc_projecao_fluxo_caixa(user_id: int, start_date: date | None = None, meses: int = 3) -> dict:
    if start_date is None:
        start_date = get_today_br()
    
    # 1. Saldo inicial: tudo que já está registrado. Contas bancárias já refletem
    # seus lançamentos; lançamentos/contas sem conta entram aqui à parte.
    contas_bancarias = ContaBancaria.query.filter_by(user_id=user_id, ativo=True).all()
    saldo_contas = sum([c.saldo_atual for c in contas_bancarias], ZERO)
    rec_sem_conta = sum([to_decimal(m.valor) for m in Movimentacao.query.filter_by(user_id=user_id, conta_bancaria_id=None).all()], ZERO)
    pag_sem_conta = sum([to_decimal(c.valor) for c in ContaPagar.query.filter_by(user_id=user_id, pago=True, conta_bancaria_id=None).all()], ZERO)
    saldo_inicial_total = saldo_contas + rec_sem_conta - pag_sem_conta

    # 2. Média histórica de receitas mensais
    todas_rec = Movimentacao.query.filter_by(user_id=user_id).all()
    rec_by_month: dict[tuple[int, int], Decimal] = {}
    for r in todas_rec:
        key = (r.data_registro.year, r.data_registro.month)
        rec_by_month[key] = rec_by_month.get(key, ZERO) + to_decimal(r.valor)

    if rec_by_month:
        media_receita = sum(rec_by_month.values()) / Decimal(len(rec_by_month))
        media_receita = media_receita.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        media_receita = ZERO

    # 3. Projeção mês a mês
    resultado_meses = []
    saldo_corrente = saldo_inicial_total

    for i in range(meses):
        dt_alvo = adicionar_meses(start_date.replace(day=1), i)
        m = dt_alvo.month
        y = dt_alvo.year

        # Receita: no mês corrente ela já está no saldo inicial (não somar de novo).
        # Meses futuros usam a receita real registrada ou a média histórica.
        if i == 0:
            rec_real_ou_prevista = ZERO
        else:
            rec_real_ou_prevista = rec_by_month.get((y, m), media_receita)
            if rec_real_ou_prevista <= ZERO:
                rec_real_ou_prevista = media_receita

        # Contas a pagar agendadas para este mês
        contas_mes = ContaPagar.query.filter(
            ContaPagar.user_id == user_id,
            extract('month', ContaPagar.data_vencimento) == m,
            extract('year', ContaPagar.data_vencimento) == y
        ).all()
        # Se for o mês corrente (i == 0), considera despesas pendentes; meses futuros considera todas as agendadas
        if i == 0:
            total_contas = sum([to_decimal(c.valor) for c in contas_mes if not c.pago])
        else:
            total_contas = sum([to_decimal(c.valor) for c in contas_mes])

        # Faturas previstas de cartão para este mês
        desp_cartao_mes = DespesaCartao.query.filter_by(
            user_id=user_id,
            mes_fatura=m,
            ano_fatura=y
        ).all()
        if i == 0:
            total_cartao = sum([to_decimal(dc.valor) for dc in desp_cartao_mes if not dc.pago])
        else:
            total_cartao = sum([to_decimal(dc.valor) for dc in desp_cartao_mes])

        total_saidas = total_contas + total_cartao
        saldo_inicial_mes = saldo_corrente
        resultado_liquido = rec_real_ou_prevista - total_saidas
        saldo_final_mes = saldo_inicial_mes + resultado_liquido
        saldo_corrente = saldo_final_mes

        # Classificação de saúde financeira
        if saldo_final_mes < ZERO:
            status = "critico"
            status_label = "Crítico"
            status_desc = "Saldo negativo previsto. Recomenda-se cortar despesas imediatamente."
        elif saldo_final_mes < (total_saidas * Decimal("0.3")):
            status = "alerta"
            status_label = "Atenção"
            status_desc = "Margem de segurança apertada. Evite novos parcelamentos."
        else:
            status = "saudavel"
            status_label = "Saudável"
            status_desc = "Superávit projetado com boa folga de caixa."

        resultado_meses.append({
            "mes": m,
            "ano": y,
            "nome_mes": f"{MESES_PT_BR[m]} {y}",
            "saldo_inicial": saldo_inicial_mes,
            "receita_projetada": rec_real_ou_prevista,
            "contas_agendadas": total_contas,
            "fatura_cartao": total_cartao,
            "total_saidas": total_saidas,
            "resultado_liquido": resultado_liquido,
            "saldo_final": saldo_final_mes,
            "status": status,
            "status_label": status_label,
            "status_desc": status_desc
        })

    # Resumo geral dos 90 dias
    saldo_minimo = min([item["saldo_final"] for item in resultado_meses]) if resultado_meses else ZERO
    total_receitas_90d = sum([item["receita_projetada"] for item in resultado_meses])
    total_saidas_90d = sum([item["total_saidas"] for item in resultado_meses])

    return {
        "saldo_inicial_total": saldo_inicial_total,
        "media_receita_mensal": media_receita,
        "saldo_minimo_90d": saldo_minimo,
        "total_receitas_90d": total_receitas_90d,
        "total_saidas_90d": total_saidas_90d,
        "saldo_final_90d": resultado_meses[-1]["saldo_final"] if resultado_meses else ZERO,
        "status_geral": "critico" if saldo_minimo < ZERO else ("alerta" if saldo_minimo < (total_saidas_90d / Decimal(3) * Decimal("0.3")) else "saudavel"),
        "meses": resultado_meses
    }


def simular_despesa_fluxo(
    projecao_base: dict,
    valor_total: Decimal,
    parcelas: int,
    mes_inicio: int,
    ano_inicio: int
) -> dict:
    simulacao = copy.deepcopy(projecao_base)
    if parcelas <= 0:
        parcelas = 1
    
    valores_parcela = dividir_em_parcelas(valor_total, parcelas)
    valor_parcela = valores_parcela[0]

    saldo_anterior = simulacao["saldo_inicial_total"]
    parcelas_aplicadas = 0

    for item in simulacao["meses"]:
        m = item["mes"]
        y = item["ano"]

        # Verifica se este mês é >= ao mês de início
        mes_index = (y - ano_inicio) * 12 + (m - mes_inicio)

        item["saldo_inicial"] = saldo_anterior
        adicional_parcela = ZERO

        if 0 <= mes_index < parcelas:
            adicional_parcela = valores_parcela[mes_index]
            parcelas_aplicadas += 1
            
        item["despesa_simulada"] = adicional_parcela
        item["total_saidas"] = item["total_saidas"] + adicional_parcela
        item["resultado_liquido"] = item["receita_projetada"] - item["total_saidas"]
        item["saldo_final"] = item["saldo_inicial"] + item["resultado_liquido"]
        saldo_anterior = item["saldo_final"]

        # Recalcula status de saúde
        if item["saldo_final"] < ZERO:
            item["status"] = "critico"
            item["status_label"] = "Crítico"
            item["status_desc"] = "A simulação resultou em déficit de caixa neste mês."
        elif item["saldo_final"] < (item["total_saidas"] * Decimal("0.3")):
            item["status"] = "alerta"
            item["status_label"] = "Atenção"
            item["status_desc"] = "A simulação reduziu a margem de segurança do caixa."
        else:
            item["status"] = "saudavel"
            item["status_label"] = "Saudável"
            item["status_desc"] = "O fluxo de caixa comporta este investimento planejado."

    saldo_minimo = min([item["saldo_final"] for item in simulacao["meses"]])
    simulacao["saldo_minimo_90d"] = saldo_minimo
    simulacao["saldo_final_90d"] = simulacao["meses"][-1]["saldo_final"]
    simulacao["status_geral"] = "critico" if saldo_minimo < ZERO else ("alerta" if saldo_minimo < Decimal("1000.00") else "saudavel")
    simulacao["valor_simulado"] = valor_total
    simulacao["parcelas_simuladas"] = parcelas
    simulacao["valor_parcela"] = valor_parcela

    return simulacao

