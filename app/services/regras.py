from __future__ import annotations
from app.models import RegraCategoria

CATEGORIA_PADRAO = "Outros"


def regras_do_usuario(user_id: int) -> list[tuple[str, str]]:
    return [(r.palavra_chave, r.categoria)
            for r in RegraCategoria.query.filter_by(user_id=user_id).all()]


def aplicar_regra(descricao: str, categoria: str | None, regras: list[tuple[str, str]]) -> str:
    """Define a categoria pela primeira regra cuja palavra-chave aparece na descrição.

    Só age quando a categoria é a padrão (vazia ou 'Outros'): uma categoria escolhida
    explicitamente pelo usuário nunca é trocada.
    """
    atual = (categoria or "").strip() or CATEGORIA_PADRAO
    if atual != CATEGORIA_PADRAO:
        return atual
    texto = (descricao or "").lower()
    # Palavras mais longas primeiro, para que "uber eats" vença "uber".
    for palavra, cat in sorted(regras, key=lambda r: len(r[0]), reverse=True):
        if palavra and palavra.lower() in texto:
            return cat
    return atual
