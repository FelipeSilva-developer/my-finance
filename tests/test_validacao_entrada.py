from __future__ import annotations
from datetime import date
from decimal import Decimal

from werkzeug.security import generate_password_hash

from app.models import (
    db, User, Divida, ContaBancaria, TransferenciaInterna, ContaPagar, Investimento,
    MetaPatrimonial, CartaoCredito, DespesaCartao, OrcamentoMensal
)


def _outro_usuario(app) -> int:
    with app.app_context():
        outro = User(username="outro", password_hash=generate_password_hash("outro123"), is_admin=False)
        db.session.add(outro)
        db.session.commit()
        return outro.id


def _divida(app, user_id: int = 2, **campos) -> int:
    base = dict(user_id=user_id, tipo="eu_devo", descricao="Emprestimo", credor="Banco",
                valor_total=Decimal("1000.00"), valor_pago=Decimal("0.00"), total_parcelas=10,
                parcelas_pagas=0, valor_parcela=Decimal("100.00"), quitada=False)
    base.update(campos)
    with app.app_context():
        d = Divida(**base)
        db.session.add(d)
        db.session.commit()
        return d.id


def _conta(app, user_id: int = 2, nome: str = "Corrente") -> int:
    with app.app_context():
        c = ContaBancaria(user_id=user_id, nome=nome, saldo_inicial=Decimal("500.00"))
        db.session.add(c)
        db.session.commit()
        return c.id


# --- Dívidas ----------------------------------------------------------------

def test_add_divida_recusa_valor_total_invalido(auth_client, app):
    res = auth_client.post("/divida/add", data={"descricao": "X", "valor_total": "abc"})
    assert res.status_code == 400
    with app.app_context():
        assert Divida.query.count() == 0


def test_add_divida_recusa_valor_total_zero(auth_client, app):
    res = auth_client.post("/divida/add", data={"descricao": "X", "valor_total": "0"})
    assert res.status_code == 400
    with app.app_context():
        assert Divida.query.count() == 0


def test_add_divida_recusa_numero_de_parcelas_invalido(auth_client, app):
    res = auth_client.post("/divida/add", data={"descricao": "X", "valor_total": "100", "total_parcelas": "dez"})
    assert res.status_code == 400


def test_add_divida_recusa_data_invalida(auth_client, app):
    res = auth_client.post("/divida/add", data={
        "descricao": "X", "valor_total": "100", "data_vencimento": "2026-13-45"
    })
    assert res.status_code == 400


def test_add_divida_recusa_link_de_acordo_com_esquema_perigoso(auth_client, app):
    res = auth_client.post("/divida/add", data={
        "descricao": "X", "valor_total": "100", "link_acordo": "javascript:alert(1)"
    })
    assert res.status_code == 400
    with app.app_context():
        assert Divida.query.count() == 0


def test_add_divida_aceita_link_https(auth_client, app):
    res = auth_client.post("/divida/add", data={
        "descricao": "X", "valor_total": "100", "link_acordo": "https://exemplo.com/acordo"
    })
    assert res.status_code == 302
    with app.app_context():
        assert Divida.query.first().link_acordo == "https://exemplo.com/acordo"


def test_add_divida_valor_parcela_nao_perde_centavos_e_fica_na_primeira_parcela(auth_client, app):
    auth_client.post("/divida/add", data={"descricao": "X", "valor_total": "2,00", "total_parcelas": "3"})
    with app.app_context():
        assert Divida.query.first().valor_parcela == Decimal("0.66")


def test_pagar_recusa_abatimento_zero_ou_negativo(auth_client, app):
    div_id = _divida(app)
    for valor in ["0", "-50", "abc", ""]:
        res = auth_client.post(f"/divida/{div_id}/pagar", data={"valor_abater": valor})
        assert res.status_code == 400
    with app.app_context():
        d = db.session.get(Divida, div_id)
        assert d.valor_pago == Decimal("0.00")
        assert d.parcelas_pagas == 0


def test_pagar_recusa_pagamento_em_divida_ja_quitada(auth_client, app):
    div_id = _divida(app, quitada=True, valor_pago=Decimal("1000.00"))
    res = auth_client.post(f"/divida/{div_id}/pagar", data={"valor_abater": "100.00"})
    assert res.status_code == 400
    with app.app_context():
        d = db.session.get(Divida, div_id)
        assert d.valor_pago == Decimal("1000.00")


def test_edit_divida_recusa_valor_invalido_sem_alterar_registro(auth_client, app):
    div_id = _divida(app)
    res = auth_client.post(f"/divida/{div_id}/edit", data={"descricao": "Trocada", "valor_total": "xyz"})
    assert res.status_code == 400
    with app.app_context():
        assert db.session.get(Divida, div_id).descricao == "Emprestimo"


def test_edit_divida_recusa_link_perigoso(auth_client, app):
    div_id = _divida(app)
    res = auth_client.post(f"/divida/{div_id}/edit", data={
        "descricao": "Emprestimo", "valor_total": "1000", "valor_acordo": "500",
        "link_acordo": "javascript:alert(1)",
    })
    assert res.status_code == 400
    with app.app_context():
        assert db.session.get(Divida, div_id).link_acordo is None


def test_divida_de_outro_usuario_responde_404(auth_client, app):
    outro_id = _outro_usuario(app)
    div_id = _divida(app, user_id=outro_id)
    assert auth_client.post(f"/divida/{div_id}/pagar", data={"valor_abater": "10"}).status_code == 404
    assert auth_client.post(f"/divida/{div_id}/edit", data={"valor_total": "10"}).status_code == 404


# --- Contas e transferências ------------------------------------------------

def test_add_conta_aceita_saldo_inicial_negativo_e_recusa_lixo(auth_client, app):
    assert auth_client.post("/contas/add", data={"nome": "Cheque", "saldo_inicial": "abc"}).status_code == 400
    res = auth_client.post("/contas/add", data={"nome": "Cheque", "saldo_inicial": "-150,00"})
    assert res.status_code == 302
    with app.app_context():
        assert ContaBancaria.query.filter_by(nome="Cheque").first().saldo_inicial == Decimal("-150.00")


def test_transferencia_para_conta_de_outro_usuario_responde_404(auth_client, app):
    outro_id = _outro_usuario(app)
    origem = _conta(app)
    destino = _conta(app, user_id=outro_id, nome="Alheia")
    res = auth_client.post("/transferencia/add", data={
        "conta_origem_id": str(origem), "conta_destino_id": str(destino), "valor": "10"
    })
    assert res.status_code == 404
    with app.app_context():
        assert TransferenciaInterna.query.count() == 0


def test_transferencia_entre_contas_iguais_responde_400(auth_client, app):
    conta = _conta(app)
    res = auth_client.post("/transferencia/add", data={
        "conta_origem_id": str(conta), "conta_destino_id": str(conta), "valor": "10"
    })
    assert res.status_code == 400


def test_transferencia_com_valor_ou_conta_invalidos_responde_400(auth_client, app):
    origem = _conta(app)
    destino = _conta(app, nome="Poupanca")
    base = {"conta_origem_id": str(origem), "conta_destino_id": str(destino)}
    assert auth_client.post("/transferencia/add", data={**base, "valor": "abc"}).status_code == 400
    assert auth_client.post("/transferencia/add", data={**base, "valor": "0"}).status_code == 400
    assert auth_client.post("/transferencia/add", data={**base, "conta_origem_id": "x1"}).status_code == 400


def test_transferencia_valida_cria_registro(auth_client, app):
    origem = _conta(app)
    destino = _conta(app, nome="Poupanca")
    res = auth_client.post("/transferencia/add", data={
        "conta_origem_id": str(origem), "conta_destino_id": str(destino), "valor": "25,50",
        "data": "2026-04-01",
    })
    assert res.status_code == 302
    with app.app_context():
        t = TransferenciaInterna.query.one()
        assert t.valor == Decimal("25.50")
        assert t.data_transferencia == date(2026, 4, 1)


# --- Projeção -----------------------------------------------------------------

def test_simulacao_recusa_valor_zero_ou_invalido(auth_client, app):
    for valor in ["0", "abc"]:
        res = auth_client.post("/projecao", data={"sim_valor": valor, "sim_parcelas": "3"})
        assert res.status_code == 400


def test_simulacao_recusa_mes_e_parcela_invalidos_e_aceita_clamp_de_parcelas(auth_client, app):
    base = {"sim_valor": "300,00"}
    assert auth_client.post("/projecao", data={**base, "sim_parcelas": "x"}).status_code == 400
    assert auth_client.post("/projecao", data={**base, "sim_parcelas": "3", "sim_mes_inicio": "13"}).status_code == 400
    assert auth_client.post("/projecao", data={**base, "sim_parcelas": "99"}).status_code == 200


# --- Investimentos e metas ----------------------------------------------------

def _investimento(app, user_id: int = 2) -> int:
    with app.app_context():
        inv = Investimento(user_id=user_id, ativo="CDB", tipo="Renda Fixa", valor_aporte=Decimal("100.00"),
                           valor_atual=Decimal("100.00"), data_aporte=date(2026, 1, 1))
        db.session.add(inv)
        db.session.commit()
        return inv.id


def test_atualizar_investimento_recusa_valor_negativo_sem_alterar(auth_client, app):
    inv_id = _investimento(app)
    assert auth_client.post(f"/investimento/{inv_id}/update", data={"valor_atual": "-1"}).status_code == 400
    with app.app_context():
        assert db.session.get(Investimento, inv_id).valor_atual == Decimal("100.00")


def test_editar_investimento_recusa_data_invalida(auth_client, app):
    inv_id = _investimento(app)
    res = auth_client.post(f"/investimento/{inv_id}/edit", data={
        "ativo": "CDB", "valor_aporte": "100", "valor_atual": "120", "data_aporte": "2026-02-30"
    })
    assert res.status_code == 400
    with app.app_context():
        assert db.session.get(Investimento, inv_id).valor_atual == Decimal("100.00")


def test_meta_recusa_prazo_fora_da_faixa(auth_client, app):
    base = {"objetivo": "Casa", "valor_alvo": "50000"}
    for prazo in ["0", "601", "abc"]:
        assert auth_client.post("/meta/add", data={**base, "prazo_meses": prazo}).status_code == 400
    with app.app_context():
        assert MetaPatrimonial.query.count() == 0


def test_meta_aceita_prazo_nos_limites(auth_client, app):
    assert auth_client.post("/meta/add", data={"objetivo": "A", "valor_alvo": "1", "prazo_meses": "1"}).status_code == 302
    assert auth_client.post("/meta/add", data={"objetivo": "B", "valor_alvo": "1", "prazo_meses": "600"}).status_code == 302


def test_editar_meta_recusa_prazo_invalido(auth_client, app):
    auth_client.post("/meta/add", data={"objetivo": "A", "valor_alvo": "1", "prazo_meses": "12"})
    with app.app_context():
        meta_id = MetaPatrimonial.query.one().id
    res = auth_client.post(f"/meta/{meta_id}/edit", data={"objetivo": "A", "valor_alvo": "1", "prazo_meses": "-3"})
    assert res.status_code == 400


# --- Contas a pagar ---------------------------------------------------------

def _conta_pagar(app, user_id: int = 2, valor: str = "80.00") -> int:
    with app.app_context():
        c = ContaPagar(user_id=user_id, descricao="Luz", categoria="Moradia", valor=Decimal(valor),
                       data_vencimento=date(2026, 5, 10), pago=False)
        db.session.add(c)
        db.session.commit()
        return c.id


def test_editar_conta_recusa_valor_zero_ou_lixo(auth_client, app):
    conta_id = _conta_pagar(app)
    for valor in ["0", "abc"]:
        res = auth_client.post(f"/conta/{conta_id}/edit", data={"descricao": "Luz", "valor": valor})
        assert res.status_code == 400
    with app.app_context():
        assert db.session.get(ContaPagar, conta_id).valor == Decimal("80.00")


def test_editar_conta_sem_valor_mantem_o_valor_atual(auth_client, app):
    conta_id = _conta_pagar(app)
    auth_client.post(f"/conta/{conta_id}/edit", data={"descricao": "Luz nova", "valor": ""})
    with app.app_context():
        c = db.session.get(ContaPagar, conta_id)
        assert c.descricao == "Luz nova"
        assert c.valor == Decimal("80.00")


def test_editar_conta_recusa_descricao_vazia(auth_client, app):
    conta_id = _conta_pagar(app)
    res = auth_client.post(f"/conta/{conta_id}/edit", data={"descricao": "   ", "valor": "10"})
    assert res.status_code == 400


def test_editar_conta_de_outro_usuario_responde_404(auth_client, app):
    outro_id = _outro_usuario(app)
    conta_id = _conta_pagar(app, user_id=outro_id)
    res = auth_client.post(f"/conta/{conta_id}/edit", data={"descricao": "X", "valor": "10"})
    assert res.status_code == 404


def test_adicionar_conta_recusa_data_invalida(auth_client, app):
    res = auth_client.post("/conta/add", data={"descricao": "Luz", "valor": "10", "data_vencimento": "ontem"})
    assert res.status_code == 400


# --- Cartão: edição de despesa ----------------------------------------------

def _despesa_cartao(app) -> int:
    with app.app_context():
        cartao = CartaoCredito(user_id=2, nome="Visa", limite=Decimal("1000.00"))
        db.session.add(cartao)
        db.session.flush()
        d = DespesaCartao(user_id=2, descricao="Livro", valor=Decimal("40.00"), data_compra=date(2026, 3, 1),
                          mes_fatura=4, ano_fatura=2026, cartao_id=cartao.id)
        db.session.add(d)
        db.session.commit()
        return d.id


def test_editar_despesa_cartao_recusa_valor_zero_ou_descricao_vazia(auth_client, app):
    d_id = _despesa_cartao(app)
    assert auth_client.post(f"/cartao/despesa/{d_id}/edit",
                            data={"descricao": "Livro", "valor": "0"}).status_code == 400
    assert auth_client.post(f"/cartao/despesa/{d_id}/edit",
                            data={"descricao": "  ", "valor": "10"}).status_code == 400
    with app.app_context():
        d = db.session.get(DespesaCartao, d_id)
        assert d.valor == Decimal("40.00")
        assert d.descricao == "Livro"


def test_editar_despesa_cartao_valida_atualiza(auth_client, app):
    d_id = _despesa_cartao(app)
    res = auth_client.post(f"/cartao/despesa/{d_id}/edit", data={"descricao": "Livro novo", "valor": "45,90"})
    assert res.status_code == 302
    with app.app_context():
        d = db.session.get(DespesaCartao, d_id)
        assert d.valor == Decimal("45.90")
        assert d.descricao == "Livro novo"


# --- Orçamento automático ----------------------------------------------------

def test_orcamento_automatico_recusa_renda_invalida(auth_client, app):
    res = auth_client.post("/orcamento/auto", data={"renda_base_hidden": "muito", "perfil_orcamento_hidden": "padrao"})
    assert res.status_code == 400


def test_orcamento_automatico_nunca_cria_limite_zero(auth_client, app):
    res = auth_client.post("/orcamento/auto", data={"renda_base_hidden": "0.01", "perfil_orcamento_hidden": "padrao"})
    assert res.status_code == 302
    with app.app_context():
        assert OrcamentoMensal.query.filter_by(user_id=2).filter(OrcamentoMensal.limite <= 0).count() == 0
        assert OrcamentoMensal.query.filter_by(user_id=2).count() == 0


def test_orcamento_automatico_cria_apenas_limites_positivos(auth_client, app):
    auth_client.post("/orcamento/auto", data={"renda_base_hidden": "1000", "perfil_orcamento_hidden": "padrao"})
    with app.app_context():
        orcs = OrcamentoMensal.query.filter_by(user_id=2).all()
        assert orcs
        assert all(o.limite > 0 for o in orcs)
