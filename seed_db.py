from __future__ import annotations
import sys
from pathlib import Path
from datetime import date, datetime, timezone
from decimal import Decimal

# Ensure my-finance is on sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from werkzeug.security import generate_password_hash
from app import create_app
from app.models import (
    db, User, Categoria, Movimentacao, ContaPagar,
    CartaoCredito, DespesaCartao, Investimento, MetaPatrimonial, Divida,
    ContaBancaria, TransferenciaInterna
)

def run_seed():
    app = create_app()
    with app.app_context():
        # Clean recreate tables
        db.drop_all()
        db.create_all()

        print("[1/5] Inserindo categorias padrao...")
        categorias_data = [
            ("Moradia", "despesa_essencial"),
            ("Alimentação", "despesa_essencial"),
            ("Transporte", "despesa_essencial"),
            ("Saúde", "despesa_essencial"),
            ("Lazer", "despesa_lazer"),
            ("Educação", "despesa_essencial"),
            ("Salário", "receita"),
            ("Investimentos", "receita"),
            ("Outros", "despesa_essencial"),
        ]
        for nome, tipo in categorias_data:
            db.session.add(Categoria(nome=nome, tipo=tipo))
        db.session.commit()

        print("[2/5] Criando usuarios...")
        admin = User(
            username="admin",
            password_hash=generate_password_hash("senha_segura_123"),
            is_admin=True,
            created_at=datetime.now(timezone.utc)
        )
        felipe = User(
            username="felipe",
            password_hash=generate_password_hash("senha_segura_123"),
            is_admin=False,
            created_at=datetime.now(timezone.utc)
        )
        db.session.add_all([admin, felipe])
        db.session.commit()

        print("[3/6] Criando contas bancarias para 'felipe'...")
        conta_nu = ContaBancaria(
            user_id=felipe.id,
            nome="Nubank Principal",
            tipo="corrente",
            instituicao="Nubank",
            saldo_inicial=Decimal("3500.00"),
            cor="#820ad1"
        )
        conta_inter = ContaBancaria(
            user_id=felipe.id,
            nome="Inter Reserva",
            tipo="poupanca",
            instituicao="Banco Inter",
            saldo_inicial=Decimal("5000.00"),
            cor="#ff7a00"
        )
        conta_carteira = ContaBancaria(
            user_id=felipe.id,
            nome="Carteira Física",
            tipo="carteira",
            instituicao="Dinheiro em Espécie",
            saldo_inicial=Decimal("450.00"),
            cor="#10b981"
        )
        db.session.add_all([conta_nu, conta_inter, conta_carteira])
        db.session.commit()

        # Transferencia interna de Nubank para Inter
        transf1 = TransferenciaInterna(
            user_id=felipe.id,
            conta_origem_id=conta_nu.id,
            conta_destino_id=conta_inter.id,
            valor=Decimal("800.00"),
            data_transferencia=date(2026, 11, 5),
            descricao="Aporte Mensal na Reserva"
        )
        db.session.add(transf1)
        db.session.commit()

        print("[4/6] Criando receitas e contas para 'felipe'...")
        # 2 receitas
        rec1 = Movimentacao(
            user_id=felipe.id,
            conta_bancaria_id=conta_nu.id,
            descricao="Salário Mensal",
            categoria="Salário",
            valor=Decimal("8500.00"),
            data_registro=date(2026, 11, 5)
        )
        rec2 = Movimentacao(
            user_id=felipe.id,
            conta_bancaria_id=conta_inter.id,
            descricao="Freelance",
            categoria="Outros",
            valor=Decimal("1800.00"),
            data_registro=date(2026, 11, 10)
        )
        db.session.add_all([rec1, rec2])

        # 4 contas a pagar
        conta1 = ContaPagar(
            user_id=felipe.id,
            conta_bancaria_id=conta_nu.id,
            descricao="Aluguel",
            categoria="Moradia",
            valor=Decimal("2400.00"),
            data_vencimento=date(2026, 11, 5),
            pago=True
        )
        conta2 = ContaPagar(
            user_id=felipe.id,
            conta_bancaria_id=conta_nu.id,
            descricao="Luz",
            categoria="Moradia",
            valor=Decimal("220.00"),
            data_vencimento=date(2026, 11, 15),
            pago=False
        )
        conta3 = ContaPagar(
            user_id=felipe.id,
            conta_bancaria_id=conta_nu.id,
            descricao="Internet",
            categoria="Moradia",
            valor=Decimal("130.00"),
            data_vencimento=date(2026, 11, 20),
            pago=False
        )
        conta4 = ContaPagar(
            user_id=felipe.id,
            conta_bancaria_id=conta_inter.id,
            descricao="Seguro",
            categoria="Saúde",
            valor=Decimal("350.00"),
            data_vencimento=date(2026, 11, 8),
            pago=True
        )
        db.session.add_all([conta1, conta2, conta3, conta4])
        db.session.commit()

        print("[5/6] Criando cartoes e despesas para 'felipe'...")
        cartao_nu = CartaoCredito(
            user_id=felipe.id,
            nome="Nubank Ultravioleta",
            limite=Decimal("15000.00"),
            dia_fechamento=5,
            dia_vencimento=12
        )
        cartao_itau = CartaoCredito(
            user_id=felipe.id,
            nome="Itaú Personnalité",
            limite=Decimal("10000.00"),
            dia_fechamento=20,
            dia_vencimento=28
        )
        db.session.add_all([cartao_nu, cartao_itau])
        db.session.commit()

        # 3 despesas de cartao
        desp1 = DespesaCartao(
            user_id=felipe.id,
            cartao_id=cartao_nu.id,
            descricao="Supermercado",
            valor=Decimal("850.00"),
            data_compra=date(2026, 11, 2),
            mes_fatura=11,
            ano_fatura=2026,
            parcela_atual=1,
            total_parcelas=1,
            categoria="Alimentação",
            pago=False
        )
        # Manutencao Carro parcelada 1/3 (total 3 parcelas de R$ 400.00)
        desp2_1 = DespesaCartao(
            user_id=felipe.id,
            cartao_id=cartao_nu.id,
            descricao="Manutenção Carro (1/3)",
            valor=Decimal("400.00"),
            data_compra=date(2026, 11, 1),
            mes_fatura=11,
            ano_fatura=2026,
            parcela_atual=1,
            total_parcelas=3,
            categoria="Transporte",
            pago=False,
            grupo_id="manut_carro_grp"
        )
        desp2_2 = DespesaCartao(
            user_id=felipe.id,
            cartao_id=cartao_nu.id,
            descricao="Manutenção Carro (2/3)",
            valor=Decimal("400.00"),
            data_compra=date(2026, 11, 1),
            mes_fatura=12,
            ano_fatura=2026,
            parcela_atual=2,
            total_parcelas=3,
            categoria="Transporte",
            pago=False,
            grupo_id="manut_carro_grp"
        )
        desp2_3 = DespesaCartao(
            user_id=felipe.id,
            cartao_id=cartao_nu.id,
            descricao="Manutenção Carro (3/3)",
            valor=Decimal("400.00"),
            data_compra=date(2026, 11, 1),
            mes_fatura=1,
            ano_fatura=2027,
            parcela_atual=3,
            total_parcelas=3,
            categoria="Transporte",
            pago=False,
            grupo_id="manut_carro_grp"
        )
        desp3 = DespesaCartao(
            user_id=felipe.id,
            cartao_id=cartao_itau.id,
            descricao="Restaurante",
            valor=Decimal("180.00"),
            data_compra=date(2026, 11, 3),
            mes_fatura=11,
            ano_fatura=2026,
            parcela_atual=1,
            total_parcelas=1,
            categoria="Lazer",
            pago=False
        )
        db.session.add_all([desp1, desp2_1, desp2_2, desp2_3, desp3])

        print("[6/6] Criando metas, investimentos e divida com acordo...")
        meta = MetaPatrimonial(
            user_id=felipe.id,
            objetivo="Reserva de Emergência",
            valor_alvo=Decimal("30000.00"),
            prazo_meses=12
        )
        db.session.add(meta)
        db.session.commit()

        inv1 = Investimento(
            user_id=felipe.id,
            ativo="Tesouro IPCA+ 2035",
            tipo="Renda Fixa",
            taxa_rendimento="IPCA + 6,2% a.a.",
            valor_aporte=Decimal("15000.00"),
            valor_atual=Decimal("15850.00"),
            data_aporte=date(2026, 10, 15),
            meta_id=meta.id
        )
        inv2 = Investimento(
            user_id=felipe.id,
            ativo="FIIs HGLG11",
            tipo="Fundos Imobiliários",
            taxa_rendimento="DY 8,5% a.a.",
            valor_aporte=Decimal("8500.00"),
            valor_atual=Decimal("8920.00"),
            data_aporte=date(2026, 11, 4),
            meta_id=meta.id
        )
        divida = Divida(
            user_id=felipe.id,
            tipo="eu_devo",
            descricao="Empréstimo Bancário",
            credor="Banco Santander",
            valor_total=Decimal("8000.00"),
            valor_pago=Decimal("0.00"),
            total_parcelas=12,
            parcelas_pagas=0,
            valor_parcela=Decimal("666.67"),
            data_vencimento=date(2026, 11, 25),
            quitada=False,
            valor_acordo=Decimal("2400.00"),
            condicoes_acordo="À vista via PIX com 70% de desconto",
            validade_acordo=date(2026, 11, 30),
            link_acordo="https://acordo.santander.com.br",
            economia_gerada=Decimal("0.00")
        )
        db.session.add_all([inv1, inv2, divida])
        db.session.commit()

        print("=== Banco de dados populado com sucesso em financeiro.db! ===")

if __name__ == "__main__":
    run_seed()
