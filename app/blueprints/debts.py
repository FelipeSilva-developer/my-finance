from __future__ import annotations
from decimal import Decimal
from urllib.parse import urlparse
from flask import Blueprint, request, redirect, url_for, session, flash, abort
from app.models import db, ZERO, to_decimal, Divida
from app.blueprints.auth import normal_user_required
from app.services.input_parsing import parse_date_br, parse_decimal_br, parse_int
from app.services.parcelas import dividir_em_parcelas

debts_bp = Blueprint("debts", __name__)

CENTAVO_MINIMO = Decimal("0.01")
MAX_PARCELAS = 600


def _format_brl(val: object) -> str:
    dec = to_decimal(val)
    prefix = "- R$ " if dec < 0 else "R$ "
    return prefix + f"{abs(dec):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _divida_do_usuario(id: int) -> Divida:
    return Divida.query.filter_by(id=id, user_id=session["user_id"]).first_or_404()


def _esta_quitada(valor_total: Decimal, valor_pago: Decimal, total_parcelas: int, parcelas_pagas: int) -> bool:
    return (valor_pago >= valor_total and valor_total > ZERO) or (total_parcelas > 0 and parcelas_pagas >= total_parcelas)


def _link_acordo(raw: str | None) -> str | None:
    link = (raw or "").strip()
    if not link:
        return None
    partes = urlparse(link)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        abort(400)
    return link


def _campos_acordo(form) -> dict:
    """Campos de negociação do formulário; todos opcionais."""
    valor_acordo = None
    if (form.get("valor_acordo") or "").strip():
        valor_acordo = parse_decimal_br(form.get("valor_acordo"), minimum=CENTAVO_MINIMO)
    return dict(
        valor_acordo=valor_acordo,
        condicoes_acordo=(form.get("condicoes_acordo") or "").strip() or None,
        validade_acordo=parse_date_br(form.get("validade_acordo")),
        link_acordo=_link_acordo(form.get("link_acordo")),
    )


def _parcelamento(form, total_padrao: int, pagas_padrao: int) -> tuple[int, int]:
    total = parse_int(form.get("total_parcelas"), default=total_padrao, minimum=1, maximum=MAX_PARCELAS)
    pagas = parse_int(form.get("parcelas_pagas"), default=pagas_padrao, minimum=0, maximum=total)
    return total, pagas


def _valor_parcela_inicial(form, valor_total: Decimal, total_parcelas: int) -> Decimal:
    """Valor da parcela informado ou, se vazio, a parcela-base da divisão (a última absorve os centavos)."""
    valor_parc = parse_decimal_br(form.get("valor_parcela"))
    if valor_parc == ZERO:
        valor_parc = dividir_em_parcelas(valor_total, total_parcelas)[0]
    return valor_parc


def _campos_edicao(form, d: Divida) -> dict:
    total, pagas = _parcelamento(form, d.total_parcelas, d.parcelas_pagas)
    campos = dict(
        tipo=form.get("tipo", d.tipo),
        descricao=(form.get("descricao") or "").strip() or d.descricao,
        credor=(form.get("credor") or "").strip(),
        valor_total=parse_decimal_br(form.get("valor_total"), minimum=CENTAVO_MINIMO),
        valor_pago=parse_decimal_br(form.get("valor_pago")),
        total_parcelas=total,
        parcelas_pagas=pagas,
        valor_parcela=parse_decimal_br(form.get("valor_parcela")),
    )
    data_venc = parse_date_br(form.get("data_vencimento"))
    if data_venc is not None:
        campos["data_vencimento"] = data_venc
    # Campos de acordo só são alterados quando o formulário traz a seção de acordo;
    # um formulário de edição sem essa seção não pode apagar a negociação existente.
    if "valor_acordo" in form:
        campos.update(_campos_acordo(form))
    return campos


def _aplicar_abatimento(d: Divida, valor: Decimal) -> None:
    d.valor_pago = to_decimal(d.valor_pago) + valor
    if d.parcelas_pagas < d.total_parcelas:
        d.parcelas_pagas += 1
    if d.valor_pago >= d.valor_total:
        d.quitada = True
        flash(f"Sensacional! '{d.descricao}' foi totalmente liquidada!", "success")
    else:
        flash(f"Abatimento de {_format_brl(valor)} registrado com sucesso!", "success")


@debts_bp.route("/divida/add", methods=["POST"])
@normal_user_required
def add_divida():
    form = request.form
    descricao = (form.get("descricao") or "").strip()
    if not descricao:
        abort(400)
    valor_total = parse_decimal_br(form.get("valor_total"), minimum=CENTAVO_MINIMO)
    valor_pago = parse_decimal_br(form.get("valor_pago"))
    total_parc, parc_pagas = _parcelamento(form, 1, 0)
    d = Divida(
        user_id=session["user_id"],
        tipo=form.get("tipo", "eu_devo"),
        descricao=descricao,
        credor=(form.get("credor") or "").strip(),
        valor_total=valor_total,
        valor_pago=valor_pago,
        total_parcelas=total_parc,
        parcelas_pagas=parc_pagas,
        valor_parcela=_valor_parcela_inicial(form, valor_total, total_parc),
        data_vencimento=parse_date_br(form.get("data_vencimento")),
        quitada=_esta_quitada(valor_total, valor_pago, total_parc, parc_pagas),
        **_campos_acordo(form),
    )
    db.session.add(d)
    db.session.commit()
    flash("Dívida/Empréstimo registrado com sucesso!", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))


@debts_bp.route("/divida/<int:id>/pagar", methods=["POST"])
@normal_user_required
def amortizar_divida(id: int):
    d = _divida_do_usuario(id)
    if d.quitada:
        abort(400)
    if request.form.get("marcar_quitada") == "sim":
        d.valor_pago = d.valor_total
        d.parcelas_pagas = d.total_parcelas
        d.quitada = True
        flash(f"Parabéns! '{d.descricao}' foi marcada como 100% quitada!", "success")
    else:
        _aplicar_abatimento(d, parse_decimal_br(request.form.get("valor_abater"), minimum=CENTAVO_MINIMO))
    db.session.commit()
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))


@debts_bp.route("/divida/<int:id>/liquidar_acordo", methods=["POST"])
@normal_user_required
def liquidar_acordo_divida(id: int):
    d = _divida_do_usuario(id)
    if d.valor_acordo and to_decimal(d.valor_acordo) > ZERO:
        economia = to_decimal(d.valor_total) - to_decimal(d.valor_acordo)
        d.economia_gerada = economia if economia > ZERO else ZERO
        d.valor_pago = d.valor_acordo
        d.parcelas_pagas = d.total_parcelas
        d.quitada = True
        db.session.commit()
        flash(
            f"🎉 Acordo Aceito com Sucesso! Você liquidou a dívida '{d.descricao}' por {_format_brl(d.valor_acordo)} e economizou {_format_brl(d.economia_gerada)}!",
            "success"
        )
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))


@debts_bp.route("/divida/<int:id>/edit", methods=["POST"])
@normal_user_required
def edit_divida(id: int):
    d = _divida_do_usuario(id)
    for campo, valor in _campos_edicao(request.form, d).items():
        setattr(d, campo, valor)
    d.quitada = _esta_quitada(d.valor_total, d.valor_pago, d.total_parcelas, d.parcelas_pagas)
    db.session.commit()
    flash("Dívida atualizada com sucesso!", "success")
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))


@debts_bp.route("/divida/<int:id>/delete", methods=["POST"])
@normal_user_required
def delete_divida(id: int):
    d = _divida_do_usuario(id)
    db.session.delete(d)
    db.session.commit()
    flash("Registro de dívida removido.", "info")
    return redirect(url_for("dashboard.dashboard", tab="tab-dividas"))
