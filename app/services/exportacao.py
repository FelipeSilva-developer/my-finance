from __future__ import annotations
import csv
import io
from datetime import date, datetime
from decimal import Decimal
from app.models import (
    User, ContaBancaria, Movimentacao, ContaPagar, CartaoCredito, DespesaCartao,
    Investimento, MetaPatrimonial, Divida, OrcamentoMensal, RegraCategoria, TransferenciaInterna,
    db
)


def _json_val(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def _linhas(objetos, campos: list[str]) -> list[dict]:
    return [{c: _json_val(getattr(o, c)) for c in campos} for o in objetos]


def exportar_dados_usuario(user_id: int) -> dict:
    """Todos os dados de um usuário em formato aberto (JSON). Nunca inclui o hash da senha."""
    user = db.session.get(User, user_id)
    cartoes = CartaoCredito.query.filter_by(user_id=user_id).all()
    return {
        "versao_formato": 1,
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "usuario": {"username": user.username, "criado_em": _json_val(user.created_at)},
        "contas_bancarias": _linhas(ContaBancaria.query.filter_by(user_id=user_id).all(),
                                    ["id", "nome", "tipo", "instituicao", "saldo_inicial", "ativo"]),
        "movimentacoes": _linhas(Movimentacao.query.filter_by(user_id=user_id).all(),
                                 ["id", "descricao", "categoria", "valor", "data_registro", "conta_bancaria_id"]),
        "contas_a_pagar": _linhas(ContaPagar.query.filter_by(user_id=user_id).all(),
                                  ["id", "descricao", "categoria", "valor", "data_vencimento", "pago",
                                   "parcela_atual", "total_parcelas", "conta_bancaria_id"]),
        "cartoes": _linhas(cartoes, ["id", "nome", "limite", "dia_fechamento", "dia_vencimento", "conta_pagamento_id"]),
        "despesas_cartao": _linhas(DespesaCartao.query.filter_by(user_id=user_id).all(),
                                   ["id", "descricao", "valor", "data_compra", "mes_fatura", "ano_fatura",
                                    "parcela_atual", "total_parcelas", "categoria", "pago", "cartao_id"]),
        "investimentos": _linhas(Investimento.query.filter_by(user_id=user_id).all(),
                                 ["id", "ativo", "tipo", "taxa_rendimento", "valor_aporte", "valor_atual",
                                  "data_aporte", "resgatado", "meta_id", "conta_bancaria_id"]),
        "metas_patrimoniais": _linhas(MetaPatrimonial.query.filter_by(user_id=user_id).all(),
                                      ["id", "objetivo", "valor_alvo", "prazo_meses"]),
        "dividas": _linhas(Divida.query.filter_by(user_id=user_id).all(),
                           ["id", "tipo", "descricao", "credor", "valor_total", "valor_pago", "total_parcelas",
                            "parcelas_pagas", "valor_parcela", "data_vencimento", "quitada", "valor_acordo",
                            "condicoes_acordo", "validade_acordo", "link_acordo"]),
        "orcamentos": _linhas(OrcamentoMensal.query.filter_by(user_id=user_id).all(), ["id", "categoria", "limite"]),
        "regras_categoria": _linhas(RegraCategoria.query.filter_by(user_id=user_id).all(),
                                    ["id", "palavra_chave", "categoria"]),
        "transferencias": _linhas(TransferenciaInterna.query.filter_by(user_id=user_id).all(),
                                  ["id", "conta_origem_id", "conta_destino_id", "valor", "data_transferencia", "descricao"]),
    }


def movimentos_do_mes_csv(user_id: int, mes: int, ano: int) -> str:
    """CSV com receitas e despesas do mês (despesas de cartão incluídas pela fatura)."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["data", "tipo", "descricao", "categoria", "valor", "situacao"])
    inicio = date(ano, mes, 1)
    fim = date(ano + (mes // 12), (mes % 12) + 1, 1)
    for m in Movimentacao.query.filter(Movimentacao.user_id == user_id,
                                       Movimentacao.data_registro >= inicio,
                                       Movimentacao.data_registro < fim).order_by(Movimentacao.data_registro):
        w.writerow([m.data_registro.isoformat(), "receita", m.descricao, m.categoria, str(m.valor), "recebido"])
    for c in ContaPagar.query.filter(ContaPagar.user_id == user_id,
                                     ContaPagar.data_vencimento >= inicio,
                                     ContaPagar.data_vencimento < fim).order_by(ContaPagar.data_vencimento):
        w.writerow([c.data_vencimento.isoformat(), "despesa", c.descricao, c.categoria, str(c.valor),
                    "pago" if c.pago else "pendente"])
    for dc in DespesaCartao.query.filter_by(user_id=user_id, mes_fatura=mes, ano_fatura=ano).all():
        w.writerow([dc.data_compra.isoformat(), "cartão", dc.descricao, dc.categoria, str(dc.valor),
                    "pago" if dc.pago else "pendente"])
    return buf.getvalue()
