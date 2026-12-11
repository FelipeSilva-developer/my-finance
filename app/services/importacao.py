from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re


def _parse_data(texto: str) -> date:
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    raise ValueError(f"data inválida: {texto!r}")


def _parse_valor(texto: str) -> Decimal:
    t = texto.replace("R$", "").replace(" ", "").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"[-+]?\d+(\.\d+)?", t):
        raise ValueError(f"valor inválido: {texto!r}")
    try:
        return Decimal(t).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as e:
        raise ValueError(f"valor inválido: {texto!r}") from e


def _eh_extrato_banco(texto: str) -> bool:
    """Extrato de banco: cabeçalho com colunas Data;Histórico;Docto.;Crédito;Débito;Saldo."""
    for bruta in texto.splitlines():
        partes = [p.strip().lower() for p in bruta.split(";")]
        if partes and partes[0] == "data" and any(p.startswith("crédito") for p in partes):
            return True
    return False


def _parse_extrato_banco(texto: str) -> tuple[list[dict], list[str]]:
    """Lê o extrato de banco: valor = crédito - débito; o saldo e os textos de cabeçalho são ignorados.

    Linhas que não começam com data (metadados, totais, avisos) são puladas sem erro.
    """
    linhas: list[dict] = []
    erros: list[str] = []
    for numero, bruta in enumerate(texto.splitlines(), start=1):
        partes = [p.strip() for p in bruta.split(";")]
        if len(partes) < 5:
            continue
        try:
            data = _parse_data(partes[0])
        except ValueError:
            continue
        descricao = partes[1]
        try:
            credito = _parse_valor(partes[3]) if partes[3] else Decimal("0")
            debito = _parse_valor(partes[4]) if partes[4] else Decimal("0")
        except ValueError:
            erros.append(f"linha {numero}: valor inválido")
            continue
        if not descricao:
            erros.append(f"linha {numero}: descrição vazia")
            continue
        valor = (credito - debito).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        linhas.append({"data": data, "descricao": descricao, "valor": valor})
    return linhas, erros


def parse_extrato_csv(texto: str) -> tuple[list[dict], list[str]]:
    """Lê um extrato CSV com colunas data;descricao;valor (separador ; ou ,).

    Também aceita o extrato de banco (Data;Histórico;Docto.;Crédito;Débito;Saldo).
    Valores positivos são entradas e negativos são saídas. Linhas inválidas são
    reportadas em `erros` sem interromper a leitura das demais. Um cabeçalho
    (primeira linha com texto não-data na coluna de data) é ignorado.
    """
    if _eh_extrato_banco(texto):
        return _parse_extrato_banco(texto)
    linhas: list[dict] = []
    erros: list[str] = []
    for numero, bruta in enumerate(texto.splitlines(), start=1):
        if not bruta.strip():
            continue
        sep = ";" if ";" in bruta else ","
        partes = [p.strip() for p in bruta.split(sep)]
        if len(partes) < 3:
            erros.append(f"linha {numero}: esperado data, descrição e valor")
            continue
        try:
            data = _parse_data(partes[0])
        except ValueError:
            if numero == 1 and partes[0].lower() in ("data", "date"):
                continue
            erros.append(f"linha {numero}: data inválida")
            continue
        try:
            valor = _parse_valor(partes[-1])
        except ValueError:
            erros.append(f"linha {numero}: valor inválido")
            continue
        descricao = sep.join(partes[1:-1]).strip()
        if not descricao:
            erros.append(f"linha {numero}: descrição vazia")
            continue
        linhas.append({"data": data, "descricao": descricao, "valor": valor})
    return linhas, erros
