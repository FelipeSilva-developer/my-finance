from __future__ import annotations
import io
import json
from datetime import date
from decimal import Decimal
from app.models import db, Movimentacao, ContaPagar, OrcamentoMensal, RegraCategoria, PatrimonioSnapshot, ContaBancaria
from app.services.regras import aplicar_regra
from app.services.importacao import parse_extrato_csv
from app.services.recorrencias import detectar_recorrencias
from app.services.calculadoras import juros_compostos, decimo_terceiro, parcela_price
from app.services.patrimonio import calc_patrimonio
from app.services.alertas import alertas_vencimento_proximo, alertas_orcamento, alertas_saldo_negativo
from app.services.exportacao import exportar_dados_usuario
from app.services.email_report import enviar_email_relatorio
from app.version import APP_VERSION
from app.releases import RELEASES


# --- Regras de categoria --------------------------------------------------

def test_rule_sets_category_only_when_default(  ):
    regras = [("ifood", "Alimentação"), ("uber", "Transporte")]
    assert aplicar_regra("iFood Pedido 123", "Outros", regras) == "Alimentação"
    assert aplicar_regra("Uber *trip", "", regras) == "Transporte"


def test_rule_never_overrides_an_explicit_category():
    regras = [("ifood", "Alimentação")]
    assert aplicar_regra("iFood", "Lazer", regras) == "Lazer"


def test_rule_without_match_keeps_default():
    assert aplicar_regra("Padaria", "Outros", [("ifood", "Alimentação")]) == "Outros"


# --- Importação de extrato CSV --------------------------------------------

def test_csv_parses_brazilian_and_iso_dates_and_signed_values():
    texto = "data;descricao;valor\n05/05/2026;Salário;3.000,00\n2026-05-06;Mercado;-150,40\n"
    linhas, erros = parse_extrato_csv(texto)
    assert erros == []
    assert linhas[0] == {"data": date(2026, 5, 5), "descricao": "Salário", "valor": Decimal("3000.00")}
    assert linhas[1] == {"data": date(2026, 5, 6), "descricao": "Mercado", "valor": Decimal("-150.40")}


def test_csv_reports_invalid_lines_without_dropping_valid_ones():
    texto = "05/05/2026;Ok;10,00\n32/13/2026;Data ruim;5,00\n06/05/2026;Valor ruim;abc\n"
    linhas, erros = parse_extrato_csv(texto)
    assert len(linhas) == 1
    assert len(erros) == 2
    assert "linha 2" in erros[0] and "linha 3" in erros[1]


# --- Recorrências / assinaturas -------------------------------------------

def test_detects_subscription_repeated_in_three_months():
    contas = [
        ("Netflix", Decimal("55.90"), date(2026, 1, 10)),
        ("Netflix", Decimal("55.90"), date(2026, 2, 10)),
        ("Netflix", Decimal("55.90"), date(2026, 3, 10)),
        ("Luz", Decimal("220.00"), date(2026, 3, 15)),
    ]
    achados = detectar_recorrencias(contas)
    assert [a["descricao"] for a in achados] == ["netflix"]
    assert achados[0]["meses"] == 3


def test_installment_suffix_is_ignored_when_grouping():
    contas = [
        ("Notebook (1/3)", Decimal("300"), date(2026, 1, 5)),
        ("Notebook (2/3)", Decimal("300"), date(2026, 2, 5)),
        ("Notebook (3/3)", Decimal("300"), date(2026, 3, 5)),
    ]
    assert len(detectar_recorrencias(contas)) == 1


# --- Calculadoras ---------------------------------------------------------

def test_compound_interest():
    r = juros_compostos(Decimal("1000.00"), Decimal("1"), 12)
    assert r["montante"] == Decimal("1126.83")
    assert r["juros"] == Decimal("126.83")


def test_thirteenth_salary_is_proportional_to_months_worked():
    assert decimo_terceiro(Decimal("6000.00"), 6) == Decimal("3000.00")


def test_price_installment_with_zero_interest_is_plain_division():
    r = parcela_price(Decimal("1200.00"), Decimal("0"), 12)
    assert r["parcela"] == Decimal("100.00")
    assert r["juros_total"] == Decimal("0.00")


def test_price_installment_with_interest():
    r = parcela_price(Decimal("1000.00"), Decimal("2"), 10)
    assert r["parcela"] == Decimal("111.33")
    assert r["juros_total"] == Decimal("113.30")


# --- Patrimônio líquido ---------------------------------------------------

def test_net_worth_subtracts_liabilities():
    p = calc_patrimonio(
        saldos_contas=[Decimal("1000.00")],
        investimentos=Decimal("5000.00"),
        a_receber=Decimal("200.00"),
        dividas_a_pagar=Decimal("3000.00"),
        faturas_pendentes=Decimal("500.00"),
    )
    assert p["ativos"] == Decimal("6200.00")
    assert p["passivos"] == Decimal("3500.00")
    assert p["liquido"] == Decimal("2700.00")


# --- Alertas --------------------------------------------------------------

class _Conta:
    def __init__(self, desc, venc, pago=False):
        self.descricao, self.data_vencimento, self.pago = desc, venc, pago


def test_alert_for_bills_due_in_the_next_three_days_only():
    hoje = date(2026, 5, 10)
    contas = [_Conta("Luz", date(2026, 5, 12)), _Conta("Água", date(2026, 5, 20)), _Conta("Net", date(2026, 5, 11), pago=True)]
    alertas = alertas_vencimento_proximo(contas, hoje)
    assert len(alertas) == 1 and "1" in alertas[0]


def test_budget_alerts_at_80_and_100_percent():
    progresso = [
        {"categoria": "Lazer", "pct": 85.0},
        {"categoria": "Transporte", "pct": 120.0},
        {"categoria": "Saúde", "pct": 40.0},
    ]
    textos = alertas_orcamento(progresso)
    assert any("Transporte" in t and "estourado" in t for t in textos)
    assert any("Lazer" in t for t in textos)
    assert not any("Saúde" in t for t in textos)


def test_negative_account_balance_alert():
    class _C:
        def __init__(self, nome, saldo):
            self.nome, self.saldo_atual = nome, saldo
    assert alertas_saldo_negativo([_C("Nubank", Decimal("-20")), _C("Inter", Decimal("5"))])
    assert alertas_saldo_negativo([_C("Inter", Decimal("5"))]) == []


# --- Versão e releases ----------------------------------------------------

def test_release_notes_are_ordered_newest_first_and_match_current_version():
    assert RELEASES[0]["version"] == APP_VERSION
    versoes = [r["version"] for r in RELEASES]
    assert len(set(versoes)) == len(versoes)
    assert all(r["items"] for r in RELEASES)


def test_release_history_starts_at_repository_v1_and_ends_with_current_rewrite():
    versoes = [r["version"] for r in RELEASES]
    assert versoes[:3] == ["12.2", "12.1", "12.0"]
    assert versoes[-1] == "1.0"
    assert "11.2" in versoes
    assert "6.3" in versoes and "6.4" in versoes
    datas = [r["date"] for r in RELEASES]
    assert datas == sorted(datas, reverse=True)


def test_releases_page_requires_login(client):
    res = client.get("/releases")
    assert res.status_code == 302
    assert "login" in res.headers["Location"]


def test_releases_page_shows_history_to_logged_in_user(auth_client):
    res = auth_client.get("/releases")
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert APP_VERSION in body
    assert "Novidades" in body


def test_footer_hides_releases_link_for_anonymous_visitors(client):
    body = client.get("/login").get_data(as_text=True)
    assert "/releases" not in body
    assert f"v{APP_VERSION}" in body


def test_footer_shows_version_on_login_page(client):
    res = client.get("/login")
    assert f"v{APP_VERSION}" in res.get_data(as_text=True)


# --- Exportação individual ------------------------------------------------

def test_user_export_contains_own_data_and_no_password_hash(auth_client, app):
    with app.app_context():
        db.session.add(Movimentacao(user_id=2, descricao="Salário", categoria="Salário",
                                    valor=Decimal("100.00"), data_registro=date(2026, 5, 1)))
        db.session.add(Movimentacao(user_id=1, descricao="Segredo do admin", categoria="Salário",
                                    valor=Decimal("999.00"), data_registro=date(2026, 5, 1)))
        db.session.commit()
        dados = exportar_dados_usuario(2)
    texto = json.dumps(dados, ensure_ascii=False)
    assert "Salário" in texto
    assert "Segredo do admin" not in texto
    assert "password_hash" not in texto
    assert "pbkdf2" not in texto and "scrypt" not in texto


def test_export_endpoint_returns_json_attachment(auth_client):
    res = auth_client.get("/exportar/meus-dados.json")
    assert res.status_code == 200
    assert "attachment" in res.headers["Content-Disposition"]
    assert json.loads(res.data)["usuario"]["username"] == "felipe"


def test_monthly_csv_export(auth_client, app):
    with app.app_context():
        db.session.add(Movimentacao(user_id=2, descricao="Freela", categoria="Outros",
                                    valor=Decimal("1500.00"), data_registro=date(2026, 5, 3)))
        db.session.commit()
    res = auth_client.get("/exportar/mes.csv?month=5&year=2026")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    assert "Freela" in res.get_data(as_text=True)


# --- Regras via rotas -----------------------------------------------------

def test_rule_is_applied_when_adding_a_bill(auth_client, app):
    auth_client.post("/regra/add", data={"palavra_chave": "ifood", "categoria": "Alimentação"})
    auth_client.post("/conta/add", data={
        "descricao": "iFood Pedido", "categoria": "Outros", "valor": "45,00",
        "data_vencimento": "2026-05-10", "tipo_lancamento": "unico",
    })
    with app.app_context():
        conta = ContaPagar.query.filter_by(user_id=2).first()
        assert conta.categoria == "Alimentação"


# --- Orçamento via rota ---------------------------------------------------

def test_budget_create_and_reject_zero_limit(auth_client, app):
    auth_client.post("/orcamento/add", data={"categoria": "Lazer", "limite": "500,00"})
    res = auth_client.post("/orcamento/add", data={"categoria": "Transporte", "limite": "0"})
    assert res.status_code == 400
    with app.app_context():
        orcs = OrcamentoMensal.query.filter_by(user_id=2).all()
        assert [(o.categoria, o.limite) for o in orcs] == [("Lazer", Decimal("500.00"))]


# --- Patrimônio snapshot via dashboard -----------------------------------

def test_dashboard_records_one_snapshot_per_day(auth_client, app):
    auth_client.get("/")
    auth_client.get("/")
    with app.app_context():
        assert PatrimonioSnapshot.query.filter_by(user_id=2).count() == 1


# --- Importação via rota --------------------------------------------------

def test_import_statement_creates_entries_and_skips_duplicates(auth_client, app):
    csv_bytes = b"data;descricao;valor\n05/05/2026;Salario;3000,00\n06/05/2026;Mercado;-150,40\n"
    for _ in range(2):
        auth_client.post("/importar/extrato", data={
            "arquivo": (io.BytesIO(csv_bytes), "extrato.csv"),
        }, content_type="multipart/form-data")
    with app.app_context():
        assert Movimentacao.query.filter_by(user_id=2, descricao="Salario").count() == 1
        assert ContaPagar.query.filter_by(user_id=2, descricao="Mercado").count() == 1


# --- E-mail ---------------------------------------------------------------

def test_email_not_sent_when_smtp_not_configured(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    assert enviar_email_relatorio("alguem@exemplo.com", "Relatório", "<p>oi</p>", b"", "r.pdf") is False


def test_email_sent_when_smtp_configured(monkeypatch):
    enviados = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            enviados.append(("connect", host, port))
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def starttls(self):
            enviados.append(("tls",))
        def login(self, user, pwd):
            enviados.append(("login", user))
        def send_message(self, msg):
            enviados.append(("send", msg["To"]))

    monkeypatch.setenv("SMTP_HOST", "smtp.exemplo.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "bot")
    monkeypatch.setenv("SMTP_PASSWORD", "x")
    monkeypatch.setenv("SMTP_FROM", "bot@exemplo.com")
    monkeypatch.setattr("app.services.email_report.smtplib.SMTP", FakeSMTP)

    assert enviar_email_relatorio("alguem@exemplo.com", "Relatório", "<p>oi</p>", b"%PDF", "r.pdf") is True
    assert ("send", "alguem@exemplo.com") in enviados


# --- Ferramentas ----------------------------------------------------------

def test_tools_page_renders_calculator_results(auth_client):
    res = auth_client.get("/ferramentas?calc=juros&principal=1000&taxa=1&meses=12")
    assert res.status_code == 200
    assert "1.126,83" in res.get_data(as_text=True)


# --- Anexo ----------------------------------------------------------------

def test_attachment_upload_and_owner_only_download(auth_client, app):
    with app.app_context():
        m = Movimentacao(user_id=2, descricao="Reembolso", categoria="Outros",
                         valor=Decimal("80.00"), data_registro=date(2026, 5, 1))
        db.session.add(m)
        db.session.commit()
        mov_id = m.id
    res = auth_client.post(f"/receita/{mov_id}/anexo", data={
        "arquivo": (io.BytesIO(b"%PDF-1.4 comprovante"), "comprovante.pdf"),
    }, content_type="multipart/form-data")
    assert res.status_code == 302
    res = auth_client.get(f"/receita/{mov_id}/anexo")
    assert res.status_code == 200
    assert res.data.startswith(b"%PDF-1.4")


def test_attachment_rejects_disallowed_extension(auth_client, app):
    with app.app_context():
        m = Movimentacao(user_id=2, descricao="x", categoria="Outros", valor=Decimal("1.00"), data_registro=date(2026, 5, 1))
        db.session.add(m)
        db.session.commit()
        mov_id = m.id
    res = auth_client.post(f"/receita/{mov_id}/anexo", data={
        "arquivo": (io.BytesIO(b"MZ"), "virus.exe"),
    }, content_type="multipart/form-data")
    assert res.status_code == 400


def test_attachment_of_another_user_is_not_downloadable(admin_client, app):
    with app.app_context():
        m = Movimentacao(user_id=2, descricao="x", categoria="Outros", valor=Decimal("1.00"),
                         data_registro=date(2026, 5, 1), anexo_arquivo="abc.pdf", anexo_nome="a.pdf")
        db.session.add(m)
        db.session.commit()
        mov_id = m.id
    # Admin é redirecionado pelas rotas de usuário comum; nunca recebe o arquivo.
    assert admin_client.get(f"/receita/{mov_id}/anexo").status_code != 200
