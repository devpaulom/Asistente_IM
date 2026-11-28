"""Montagem de um modelo estrela a partir de vários DataFrames.

A ideia é receber uma tabela fato (vendas, por exemplo) e ligar nela tabelas
de dimensão (produto, vendedor, loja, região...) por chaves escolhidas na
interface. O resultado é uma tabela plana, pronta para o motor de análise.
"""

from __future__ import annotations

import unicodedata

import pandas as pd


def normalizar(texto: object) -> str:
    """Remove acentos e caixa para comparar nomes de colunas."""
    sem_acento = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).casefold()


def sugerir_chave(colunas_fato: list[str], colunas_dim: list[str]) -> tuple[str | None, str | None]:
    """Sugere um par de colunas para ligar fato e dimensão.

    Prioriza nome idêntico; depois, nomes que diferem apenas do sufixo ``_id``.
    """
    for coluna in colunas_fato:
        if coluna in colunas_dim:
            return coluna, coluna

    por_norm: dict[str, str] = {}
    for coluna in colunas_dim:
        por_norm.setdefault(normalizar(coluna), coluna)
    for coluna in colunas_fato:
        nome = normalizar(coluna)
        if nome.endswith("_id") and nome[:-3] in por_norm:
            return coluna, por_norm[nome[:-3]]
        if nome.startswith("id_") and nome[3:] in por_norm:
            return coluna, por_norm[nome[3:]]
        if nome in por_norm:
            return coluna, por_norm[nome]

    return (colunas_fato[0] if colunas_fato else None,
            colunas_dim[0] if colunas_dim else None)


def unir_tabelas(
    fato: pd.DataFrame,
    especificacoes: list[dict],
) -> tuple[pd.DataFrame, list[str]]:
    """Liga dimensões à fato e devolve (tabela achatada, avisos).

    Cada especificação tem:
    - ``nome``: rótulo da dimensão (usado nas mensagens de erro);
    - ``tabela``: DataFrame da dimensão;
    - ``chave_fato``: coluna na fato;
    - ``chave_dim``: coluna na dimensão;
    - ``tipo``: ``left`` (padrão) ou ``inner``.
    """
    if fato is None or fato.empty:
        raise ValueError("A tabela fato está vazia.")

    resultado = fato.copy()
    avisos: list[str] = []

    for especificacao in especificacoes:
        nome = str(especificacao.get("nome") or "dimensão")
        tabela = especificacao.get("tabela")
        chave_fato = especificacao.get("chave_fato")
        chave_dim = especificacao.get("chave_dim")
        tipo = str(especificacao.get("tipo") or "left").lower()

        if not isinstance(tabela, pd.DataFrame) or tabela.empty:
            raise ValueError(f"A dimensão {nome!r} está vazia.")
        if chave_fato not in resultado.columns:
            raise ValueError(f"A coluna {chave_fato!r} não existe na tabela fato.")
        if chave_dim not in tabela.columns:
            raise ValueError(f"A coluna {chave_dim!r} não existe na dimensão {nome!r}.")
        if tipo not in {"left", "inner"}:
            raise ValueError(f"Tipo de junção {tipo!r} não é suportado em {nome!r}.")

        duplicadas = tabela[
            tabela[chave_dim].notna() & tabela[chave_dim].duplicated(keep=False)
        ]
        if not duplicadas.empty:
            valores = ", ".join(str(v) for v in duplicadas[chave_dim].head(3).unique())
            raise ValueError(
                f"A dimensão {nome!r} tem chave duplicada ({valores}). "
                "Cada valor de chave deve aparecer uma única vez para não inflar a fato."
            )

        conflitos = [
            coluna for coluna in tabela.columns
            if coluna in resultado.columns and coluna not in {chave_fato, chave_dim}
        ]
        antes = len(resultado)
        resultado = resultado.merge(
            tabela,
            left_on=chave_fato,
            right_on=chave_dim,
            how=tipo,
            validate="many_to_one",
        )
        depois = len(resultado)

        if chave_dim != chave_fato and chave_dim in resultado.columns:
            resultado = resultado.drop(columns=[chave_dim])

        if depois > antes:
            avisos.append(
                f"{nome}: a junção aumentou as linhas de {antes} para {depois}; "
                "confira a chave escolhida."
            )
        elif depois < antes:
            avisos.append(
                f"{nome}: {antes - depois} linha(s) da fato não encontraram correspondência "
                f"e foram removidas (junção {tipo})."
            )
        if conflitos:
            avisos.append(
                f"{nome}: colunas repetidas foram renomeadas com _x/_y: "
                + ", ".join(conflitos)
            )

    return resultado, avisos
