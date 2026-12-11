from __future__ import annotations
import json
import os
import re
import uuid
from datetime import date
from decimal import Decimal
from flask import (
    Blueprint, render_template, request, redirect, url_for, session, flash, abort,
    Response, current_app, send_from_directory
)
from werkzeug.utils import secure_filename
from app.models import (
    db, get_today_br, Movimentacao, ContaPagar, OrcamentoMensal, RegraCategoria, Categoria
)
from app.blueprints.auth import normal_user_required, login_required
from app.releases import RELEASES
from app.version import APP_VERSION
from app.services.input_parsing import parse_conta_bancaria_id, parse_decimal_br, parse_int
from app.services.regras import aplicar_regra, regras_do_usuario
from app.services.importacao import parse_extrato_csv
from app.services.exportacao import exportar_dados_usuario, movimentos_do_mes_csv
from app.services.calculadoras import juros_compostos, decimo_terceiro, parcela_price
from app.services.email_report import enviar_email_relatorio, smtp_configurado

features_bp = Blueprint("features", __name__)

EXTENSOES_ANEXO = {"pdf", "png", "jpg", "jpeg"}
LIMITE_ANEXO_BYTES = 5 * 1024 * 1024
EXTENSOES_EXTRATO = {"csv", "txt"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DASHBOARD_TAB_RECEITAS = dict(tab="tab-receitas")


def _anexos_dir() -> str:
    path = os.path.join(current_app.instance_path, "anexos")
    os.makedirs(path, exist_ok=True)
    return path


# --- Releases -------------------------------------------------------------

@features_bp.route("/releases", methods=["GET"])
@login_required
def releases():
    return render_template("releases.html", releases=RELEASES, app_version=APP_VERSION)


# --- Orçamento por categoria ---------------------------------------------

@features_bp.route("/orcamento/add", methods=["POST"])
@normal_user_required
def add_orcamento():
    uid = session["user_id"]
    categoria = (request.form.get("categoria") or "").strip()
    if not categoria:
        abort(400)
    limite = parse_decimal_br(request.form.get("limite"), minimum=Decimal("0.01"))
    existente = OrcamentoMensal.query.filter_by(user_id=uid, categoria=categoria).first()
    if existente:
        existente.limite = limite
    else:
        db.session.add(OrcamentoMensal(user_id=uid, categoria=categoria, limite=limite))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-orcamentos"))


@features_bp.route("/orcamento/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_orcamento(id: int):
    orc = OrcamentoMensal.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(orc)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-orcamentos"))


# --- Regras de categoria automática --------------------------------------

@features_bp.route("/regra/add", methods=["POST"])
@normal_user_required
def add_regra():
    uid = session["user_id"]
    palavra = (request.form.get("palavra_chave") or "").strip().lower()
    categoria = (request.form.get("categoria") or "").strip()
    if not palavra or len(palavra) > 60 or not categoria:
        abort(400)
    db.session.add(RegraCategoria(user_id=uid, palavra_chave=palavra, categoria=categoria))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-config"))


@features_bp.route("/regra/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_regra(id: int):
    r = RegraCategoria.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()
    db.session.delete(r)
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-config"))


# --- Importação de extrato CSV -------------------------------------------

@features_bp.route("/importar/extrato", methods=["POST"])
@normal_user_required
def importar_extrato():
    uid = session["user_id"]
    arquivo = request.files.get("arquivo")
    if not arquivo or not arquivo.filename:
        flash("Selecione um arquivo CSV de extrato.", "warning")
        return redirect(url_for("dashboard.dashboard", tab="tab-config"))
    ext = os.path.splitext(arquivo.filename)[1].lower().lstrip(".")
    if ext not in EXTENSOES_EXTRATO:
        abort(400)
    bruto = arquivo.read(LIMITE_ANEXO_BYTES + 1)
    if len(bruto) > LIMITE_ANEXO_BYTES:
        abort(400)
    try:
        texto = bruto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = bruto.decode("latin-1")

    conta_id = parse_conta_bancaria_id(request.form.get("conta_bancaria_id"), uid)
    regras = regras_do_usuario(uid)
    linhas, erros = parse_extrato_csv(texto)

    importados = ja_existiam = 0
    for linha in linhas:
        valor = linha["valor"]
        if valor == 0:
            continue
        if valor > 0:
            existe = Movimentacao.query.filter_by(
                user_id=uid, data_registro=linha["data"], descricao=linha["descricao"], valor=valor
            ).first()
            if existe:
                ja_existiam += 1
                continue
            db.session.add(Movimentacao(
                user_id=uid, conta_bancaria_id=conta_id, descricao=linha["descricao"],
                categoria=aplicar_regra(linha["descricao"], None, regras),
                valor=valor, data_registro=linha["data"],
            ))
        else:
            existe = ContaPagar.query.filter_by(
                user_id=uid, data_vencimento=linha["data"], descricao=linha["descricao"], valor=-valor
            ).first()
            if existe:
                ja_existiam += 1
                continue
            db.session.add(ContaPagar(
                user_id=uid, conta_bancaria_id=conta_id, descricao=linha["descricao"],
                categoria=aplicar_regra(linha["descricao"], None, regras),
                valor=-valor, data_vencimento=linha["data"], pago=True,
            ))
        importados += 1
    db.session.commit()

    msg = f"Importação concluída: {importados} lançamento(s) criado(s), {ja_existiam} já existiam"
    msg += f", {len(erros)} linha(s) com erro." if erros else "."
    if erros:
        msg += " Erros: " + " | ".join(erros[:5]) + ("…" if len(erros) > 5 else "")
    flash(msg, "success" if not erros else "warning")
    return redirect(url_for("dashboard.dashboard", tab="tab-config"))


# --- Exportação -----------------------------------------------------------

@features_bp.route("/exportar/meus-dados.json", methods=["GET"])
@normal_user_required
def exportar_json():
    dados = exportar_dados_usuario(session["user_id"])
    nome = f"contas-em-dia-dados-{get_today_br().isoformat()}.json"
    return Response(
        json.dumps(dados, ensure_ascii=False, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


@features_bp.route("/exportar/mes.csv", methods=["GET"])
@normal_user_required
def exportar_mes_csv():
    mes = parse_int(request.args.get("month"), default=get_today_br().month, minimum=1, maximum=12)
    ano = parse_int(request.args.get("year"), default=get_today_br().year, minimum=2000, maximum=2100)
    conteudo = movimentos_do_mes_csv(session["user_id"], mes, ano)
    nome = f"contas-em-dia-{ano}-{mes:02d}.csv"
    return Response(
        conteudo.encode("utf-8-sig"),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


# --- Anexo de comprovante em receitas ------------------------------------

@features_bp.route("/receita/<int:id>/anexo", methods=["GET", "POST"])
@normal_user_required
def anexo_receita(id: int):
    uid = session["user_id"]
    m = Movimentacao.query.filter_by(id=id, user_id=uid).first_or_404()

    if request.method == "GET":
        if not m.anexo_arquivo:
            abort(404)
        return send_from_directory(
            _anexos_dir(), m.anexo_arquivo, as_attachment=True, download_name=m.anexo_nome or "comprovante"
        )

    arquivo = request.files.get("arquivo")
    if not arquivo or not arquivo.filename:
        abort(400)
    ext = os.path.splitext(arquivo.filename)[1].lower().lstrip(".")
    if ext not in EXTENSOES_ANEXO:
        abort(400)
    dados = arquivo.read(LIMITE_ANEXO_BYTES + 1)
    if not dados or len(dados) > LIMITE_ANEXO_BYTES:
        abort(400)

    nome_disco = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(_anexos_dir(), nome_disco), "wb") as f:
        f.write(dados)
    if m.anexo_arquivo:
        antigo = os.path.join(_anexos_dir(), m.anexo_arquivo)
        if os.path.exists(antigo):
            os.remove(antigo)
    m.anexo_arquivo = nome_disco
    m.anexo_nome = secure_filename(arquivo.filename) or f"comprovante.{ext}"
    db.session.commit()
    flash("Comprovante anexado.", "success")
    return redirect(url_for("dashboard.dashboard", month=m.data_registro.month, year=m.data_registro.year, **DASHBOARD_TAB_RECEITAS))


# --- Relatório por e-mail -------------------------------------------------

@features_bp.route("/relatorio/enviar-email", methods=["POST"])
@normal_user_required
def enviar_relatorio_email():
    uid = session["user_id"]
    mes = parse_int(request.form.get("month"), minimum=1, maximum=12)
    ano = parse_int(request.form.get("year"), minimum=2000, maximum=2100)
    destino = (request.form.get("destino") or "").strip()
    if not EMAIL_RE.match(destino):
        flash("Informe um e-mail de destino válido.", "danger")
        return redirect(url_for("dashboard.relatorio_pdf", mes=mes, ano=ano))
    if not smtp_configurado():
        flash("Envio de e-mail não configurado no servidor (variáveis SMTP_HOST e SMTP_FROM).", "warning")
        return redirect(url_for("dashboard.relatorio_pdf", mes=mes, ano=ano))

    csv_bytes = movimentos_do_mes_csv(uid, mes, ano).encode("utf-8-sig")
    corpo = f"<p>Relatório de {mes:02d}/{ano} do Contas em Dia em anexo (CSV).</p>"
    ok = enviar_email_relatorio(destino, f"Contas em Dia - relatório {mes:02d}/{ano}", corpo, csv_bytes,
                                f"contas-em-dia-{ano}-{mes:02d}.csv")
    flash("Relatório enviado por e-mail." if ok else "Não foi possível enviar o e-mail. Tente novamente.",
          "success" if ok else "danger")
    return redirect(url_for("dashboard.relatorio_pdf", mes=mes, ano=ano))


# --- Calculadoras ---------------------------------------------------------

@features_bp.route("/ferramentas", methods=["GET"])
@normal_user_required
def ferramentas():
    calc = request.args.get("calc", "")
    resultado = None
    erro = None
    try:
        if calc == "juros":
            resultado = juros_compostos(
                parse_decimal_br(request.args.get("principal"), minimum=Decimal("0.01")),
                parse_decimal_br(request.args.get("taxa")),
                parse_int(request.args.get("meses"), minimum=1, maximum=600),
            )
        elif calc == "13":
            resultado = {"valor": decimo_terceiro(
                parse_decimal_br(request.args.get("salario"), minimum=Decimal("0.01")),
                parse_int(request.args.get("meses"), default=12, minimum=1, maximum=12),
            )}
        elif calc == "price":
            resultado = parcela_price(
                parse_decimal_br(request.args.get("valor"), minimum=Decimal("0.01")),
                parse_decimal_br(request.args.get("taxa")),
                parse_int(request.args.get("parcelas"), minimum=1, maximum=600),
            )
    except ValueError as e:
        erro = str(e)
    return render_template("ferramentas.html", calc=calc, resultado=resultado, erro=erro,
                           args=request.args)
