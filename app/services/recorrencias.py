from __future__ import annotations
import re
from datetime import date
from decimal import Decimal

_SUFIXO_PARCELA = re.compile(r"\s*\(\d+\s*/\s*\d+\)\s*$")


def _normalizar(descricao: str) -> str:
    return _SUFIXO_PARCELA.sub("", descricao or "").strip().lower()


def detectar_recorrencias(
    contas: list[tuple[str, Decimal, date]], minimo_meses: int = 3, ate: date | None = None
) -> list[dict]:
    """Identifica cobranças repetidas em meses distintos (assinaturas, contas fixas).

    Parcelas de uma mesma compra ("Notebook (1/3)") contam como uma só descrição.
    Com `ate`, só contam lançamentos até essa data: parcelas futuras ainda não aconteceram.
    """
    grupos: dict[str, dict] = {}
    for descricao, valor, venc in contas:
        chave = _normalizar(descricao)
        if not chave or (ate is not None and venc > ate):
            continue
        g = grupos.setdefault(chave, {"meses": set(), "valor": valor, "ultimo": venc})
        g["meses"].add((venc.year, venc.month))
        if venc >= g["ultimo"]:
            g["ultimo"], g["valor"] = venc, valor

    achados = [
        {"descricao": chave, "valor": g["valor"], "meses": len(g["meses"]), "ultimo": g["ultimo"]}
        for chave, g in grupos.items() if len(g["meses"]) >= minimo_meses
    ]
    return sorted(achados, key=lambda a: a["valor"], reverse=True)
