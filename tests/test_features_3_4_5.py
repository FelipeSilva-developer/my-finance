from __future__ import annotations
import io
import sqlite3
from datetime import date
from decimal import Decimal
from app.models import db, User, ContaBancaria, TransferenciaInterna, Movimentacao, ContaPagar, CartaoCredito, DespesaCartao
from app.services.financial_service import calc_projecao_fluxo_caixa, simular_despesa_fluxo

def test_contas_bancarias_and_transfers(app, client):
    with app.app_context():
        user = User.query.filter_by(username="felipe").first()
        assert user is not None
        
        # Cria duas contas
        conta_a = ContaBancaria(
            user_id=user.id,
            nome="Nubank Principal",
            tipo="corrente",
            instituicao="Nubank",
            saldo_inicial=Decimal("1000.00"),
            cor="#820ad1"
        )
        conta_b = ContaBancaria(
            user_id=user.id,
            nome="Inter Reserva",
            tipo="poupanca",
            instituicao="Banco Inter",
            saldo_inicial=Decimal("500.00"),
            cor="#ff7a00"
        )
        db.session.add_all([conta_a, conta_b])
        db.session.commit()

        # Saldo inicial
        assert conta_a.saldo_atual == Decimal("1000.00")
        assert conta_b.saldo_atual == Decimal("500.00")

        # Receita vinculada à conta A
        rec = Movimentacao(
            user_id=user.id,
            conta_bancaria_id=conta_a.id,
            descricao="Freelance",
            categoria="Salário/Renda",
            valor=Decimal("300.00"),
            data_registro=date(2026, 11, 5)
        )
        # Despesa paga vinculada à conta A
        desp = ContaPagar(
            user_id=user.id,
            conta_bancaria_id=conta_a.id,
            descricao="Mercado",
            categoria="Alimentação",
            valor=Decimal("150.00"),
            data_vencimento=date(2026, 11, 10),
            pago=True
        )
        db.session.add_all([rec, desp])
        db.session.commit()

        # Conta A: 1000 + 300 - 150 = 1150
        assert conta_a.saldo_atual == Decimal("1150.00")

        # Transferência interna de Conta A para Conta B (R$ 200,00)
        transf = TransferenciaInterna(
            user_id=user.id,
            conta_origem_id=conta_a.id,
            conta_destino_id=conta_b.id,
            valor=Decimal("200.00"),
            data_transferencia=date(2026, 11, 5),
            descricao="Aporte para reserva"
        )
        db.session.add(transf)
        db.session.commit()

        # Conta A: 1150 - 200 = 950
        # Conta B: 500 + 200 = 700
        # Total consolidado: 950 + 700 = 1650 (conservação de valor)
        assert conta_a.saldo_atual == Decimal("950.00")
        assert conta_b.saldo_atual == Decimal("700.00")
        assert (conta_a.saldo_atual + conta_b.saldo_atual) == Decimal("1650.00")


def test_projecao_fluxo_caixa_and_simulator(app):
    with app.app_context():
        user = User.query.filter_by(username="felipe").first()
        
        # Cria conta com saldo
        conta = ContaBancaria(
            user_id=user.id,
            nome="Conta Teste",
            tipo="corrente",
            saldo_inicial=Decimal("2000.00")
        )
        # Adiciona receita regular
        rec = Movimentacao(
            user_id=user.id,
            conta_bancaria_id=None,
            descricao="Salario Mensal",
            categoria="Salário/Renda",
            valor=Decimal("4000.00"),
            data_registro=date(2026, 11, 1)
        )
        # Adiciona conta parcelada nos próximos meses
        conta_futura1 = ContaPagar(
            user_id=user.id,
            descricao="Curso Online 1/3",
            categoria="Educação",
            valor=Decimal("300.00"),
            data_vencimento=date(2026, 12, 10),
            pago=False
        )
        conta_futura2 = ContaPagar(
            user_id=user.id,
            descricao="Curso Online 2/3",
            categoria="Educação",
            valor=Decimal("300.00"),
            data_vencimento=date(2027, 1, 10),
            pago=False
        )
        db.session.add_all([conta, rec, conta_futura1, conta_futura2])
        db.session.commit()

        # Calcula projeção para 3 meses
        projecao = calc_projecao_fluxo_caixa(user_id=user.id, start_date=date(2026, 11, 1), meses=3)
        assert len(projecao["meses"]) == 3
        
        # Mês 1 (11/2026)
        m1 = projecao["meses"][0]
        assert m1["mes"] == 11
        assert m1["ano"] == 2026
        assert m1["saldo_inicial"] >= Decimal("0.00")

        # Teste do simulador What-If (compra de R$ 600 em 3 parcelas de R$ 200 a partir de dezembro)
        simulacao = simular_despesa_fluxo(
            projecao_base=projecao,
            valor_total=Decimal("600.00"),
            parcelas=3,
            mes_inicio=12,
            ano_inicio=2026
        )
        assert len(simulacao["meses"]) == 3
        # O saldo final dos meses impactados deve diminuir em R$ 200 cumulativamente
        diff_dez = projecao["meses"][1]["saldo_final"] - simulacao["meses"][1]["saldo_final"]
        assert diff_dez == Decimal("200.00")


def test_backup_download_and_restore(client, app):
    # Backup é restrito a administradores (usuário comum recebe redirect; ver test_security_hardening)
    client.post("/login", data={"username": "admin", "senha": "admin123"}, follow_redirects=True)

    # 1. Teste de download de backup
    resp_download = client.get("/backup/download")
    assert resp_download.status_code == 200
    assert "attachment" in resp_download.headers.get("Content-Disposition", "")
    assert resp_download.data.startswith(b"SQLite format 3\x00")

    # 2. Teste de restore com arquivo inválido (não sqlite)
    fake_file = (io.BytesIO(b"conteudo fake de texto"), "invalido.txt")
    resp_bad = client.post("/backup/restore", data={"backup_file": fake_file}, content_type="multipart/form-data", follow_redirects=True)
    assert resp_bad.status_code == 200
    assert b"Arquivo inv" in resp_bad.data or b"inv\xc3\xa1lido" in resp_bad.data or b"SQLite" in resp_bad.data

    # 3. Teste de restore com banco sqlite válido
    valid_db_bytes = resp_download.data
    valid_file = (io.BytesIO(valid_db_bytes), "financeiro_restore.db")
    resp_restore = client.post("/backup/restore", data={"backup_file": valid_file}, content_type="multipart/form-data", follow_redirects=True)
    assert resp_restore.status_code == 200
    assert b"sucesso" in resp_restore.data or b"restaurado" in resp_restore.data
