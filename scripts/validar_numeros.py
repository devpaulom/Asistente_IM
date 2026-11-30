"""Valida os números devolvidos pelo chat contra a fonte de dados.

Roda o motor local (modo teste) com perguntas reais e confere, de forma
independente, totais, médias, agrupamentos, filtros, dashboards e insights.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.analyst import analisar
from src.data_sources import demo_dataframe
from src.modelo import unir_tabelas

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:  # pragma: no cover
    pass

FALHAS: list[str] = []
TOL = 0.02


def checar(condicao: bool, mensagem: str) -> None:
    if condicao:
        print(f"  [ok] {mensagem}")
    else:
        FALHAS.append(mensagem)
        print(f"  [FALHA] {mensagem}")


def br_num(valor: str) -> float:
    """Converte '12.711,15' para 12711.15."""
    return float(str(valor).replace(".", "").replace(",", "."))


def negritos_numericos(texto: str) -> list[float]:
    """Extrai números com duas casas que aparecem entre ** ** na resposta."""
    return [br_num(v) for v in re.findall(r"\*\*([+-]?[\d.]+,\d{2})\*\*", texto)]


def perto(a: float, b: float, tolerancia: float = TOL) -> bool:
    return abs(float(a) - float(b)) <= tolerancia


def blocos(resposta: dict, tipo: str) -> list[dict]:
    return [bloco for bloco in resposta.get("blocks", []) if bloco.get("type") == tipo]


def conferir_grupos(
    linhas: list[dict], chave: str, valor: str, esperado: dict, nome: str
) -> None:
    checar(
        len(linhas) == len(esperado),
        f"{nome}: {len(linhas)} grupo(s) no chat, {len(esperado)} na fonte",
    )
    for item in linhas:
        rotulo = str(item[chave])
        obtido = float(item[valor])
        referencia = esperado.get(rotulo)
        checar(
            referencia is not None and perto(obtido, referencia),
            f"{nome}: {rotulo} = {obtido:.2f} (fonte: {referencia:.2f})"
            if referencia is not None
            else f"{nome}: grupo inesperado {rotulo!r}",
        )


def conferir_linhas_tabela(tabela: dict, chave: str, esperado: dict, nome: str) -> None:
    colunas = tabela["columns"]
    indice_chave = colunas.index(chave)
    indice_valor = next(i for i, c in enumerate(colunas) if c != chave)
    checar(
        len(tabela["rows"]) == len(esperado),
        f"{nome}: {len(tabela['rows'])} linha(s) no chat, {len(esperado)} na fonte",
    )
    for linha in tabela["rows"]:
        rotulo = str(linha[indice_chave])
        obtido = float(linha[indice_valor])
        referencia = esperado.get(rotulo)
        checar(
            referencia is not None and perto(obtido, referencia),
            f"{nome}: {rotulo} = {obtido:.2f} (fonte: {referencia:.2f})"
            if referencia is not None
            else f"{nome}: grupo inesperado {rotulo!r}",
        )


def esperado_por_coluna(
    vendas: pd.DataFrame,
    dimensoes: dict[str, pd.DataFrame],
    chaves: dict[str, str],
    coluna: str,
    metrica: str = "receita",
    agregacao: str = "sum",
) -> dict:
    """Recalcula a medida direto dos CSVs, sem passar pelo analisador."""
    base = vendas
    if coluna not in vendas.columns:
        for nome, tabela in dimensoes.items():
            if coluna in tabela.columns:
                chave = chaves[nome]
                base = vendas.merge(
                    tabela[[chave, coluna]].drop_duplicates(), on=chave, how="left"
                )
                break
    agrupado = base.groupby(coluna)[metrica].agg(agregacao).round(2)
    # Rótulos do chat são serializados como texto; normaliza as chaves da fonte.
    return {str(chave): float(valor) for chave, valor in agrupado.items()}


def validar_bases_teste() -> None:
    """Repete a validação numérica usando as bases de `data/tabelas_teste/`."""
    pasta = Path(__file__).resolve().parents[1] / "data" / "tabelas_teste"
    if not (pasta / "vendas.csv").exists():
        print("\n  [aviso] data/tabelas_teste ausente; rode scripts/gerar_tabelas_teste.py")
        return

    chaves = {
        "calendario": "data",
        "produtos": "produto_id",
        "clientes": "cliente_id",
        "vendedores": "vendedor_id",
        "lojas": "loja_id",
        "regioes": "regiao_id",
    }
    vendas = pd.read_csv(pasta / "vendas.csv")
    dimensoes = {nome: pd.read_csv(pasta / f"{nome}.csv") for nome in chaves}
    especificacoes = [
        {
            "nome": nome,
            "tabela": dimensoes[nome],
            "chave_fato": chave,
            "chave_dim": chave,
            "tipo": "left",
        }
        for nome, chave in chaves.items()
    ]
    unificado, avisos = unir_tabelas(vendas, especificacoes)
    checar(
        len(unificado) == len(vendas),
        f"bases teste: modelo unificado mantém {len(vendas):,} itens da fato",
    )
    checar(not avisos, "bases teste: junções não geram avisos")

    total = float(vendas["receita"].sum())
    media = float(vendas["receita"].mean())
    print(
        f"\nBASE TESTE: {len(vendas):,} itens | "
        f"receita total {total:,.2f} | média {media:,.2f}"
    )

    print("\n--- Bases teste: total e média gerais ---")
    r = analisar("Compare a receita por ano", unificado)
    nums = negritos_numericos(r["answer"])
    checar(any(perto(n, total) for n in nums), f"total {total:.2f} na resposta")
    checar(any(perto(n, media) for n in nums), f"média {media:.2f} na resposta")
    grafico = blocos(r, "chart")[0]
    esperado = esperado_por_coluna(vendas, dimensoes, chaves, "ano")
    conferir_grupos(grafico["data"], "ano", grafico["y"], esperado, "bases teste: por ano")

    print("\n--- Bases teste: categoria, região, canal e equipe ---")
    for pergunta, coluna, nome in (
        ("receita por categoria", "categoria", "por categoria"),
        ("participação de cada região", "regiao", "por região"),
        ("lucro por canal", "canal", "lucro por canal"),
        ("receita por equipe", "equipe", "por equipe"),
    ):
        r = analisar(pergunta, unificado)
        grafico = blocos(r, "chart")[0]
        metrica = "lucro" if "lucro" in pergunta else "receita"
        esperado = esperado_por_coluna(
            vendas, dimensoes, chaves, coluna, metrica=metrica
        )
        conferir_grupos(grafico["data"], coluna, grafico["y"], esperado, f"bases teste: {nome}")
        if coluna == "regiao":
            soma = sum(float(item[grafico["y"]]) for item in grafico["data"])
            checar(perto(soma, total, 0.50), f"partes somam {soma:.2f} (total {total:.2f})")

    print("\n--- Bases teste: evolução mensal ---")
    r = analisar("evolução da receita por mês", unificado)
    grafico = blocos(r, "chart")[0]
    esperado = esperado_por_coluna(vendas, dimensoes, chaves, "mes")
    conferir_grupos(grafico["data"], "mes", grafico["y"], esperado, "bases teste: por mês")
    checar(len(grafico["data"]) == 60, "bases teste: 60 meses na evolução")

    print("\n--- Bases teste: filtro por ano ---")
    r = analisar("receita em 2025", unificado)
    vendas_2025 = vendas.merge(
        dimensoes["calendario"][["data", "ano"]], on="data", how="left"
    )
    vendas_2025 = vendas_2025[vendas_2025["ano"] == 2025]
    esperado_2025 = float(vendas_2025["receita"].sum())
    checar(
        any(perto(n, esperado_2025) for n in negritos_numericos(r["answer"])),
        f"receita de 2025 = {esperado_2025:.2f} na resposta",
    )
    checar(
        f"**{len(vendas_2025):,} registros**" in r["answer"],
        f"{len(vendas_2025):,} itens de 2025 informados",
    )

    print("\n--- Bases teste: dashboard ---")
    r = analisar("Crie um dashboard de receita por região e canal", unificado)
    painel = blocos(r, "dashboard")[0]
    checar(perto(br_num(painel["kpis"][0]["value"]), total), "bases teste: KPI total")
    checar(
        f"**{len(vendas):,} registros**" in r["answer"],
        f"{len(vendas):,} registros informados no dashboard",
    )
    serie = next(b for b in painel["blocks"] if b.get("chart_type") == "line")
    chave_tempo = serie["x"]
    esperado_serie = esperado_por_coluna(vendas, dimensoes, chaves, chave_tempo)
    esperado_serie = dict(list(esperado_serie.items())[:36])
    conferir_grupos(
        serie["data"], chave_tempo, serie["y"], esperado_serie, "bases teste: série do dashboard"
    )


def main() -> int:
    df = demo_dataframe()
    total = float(df["receita_milhoes"].sum())
    media = float(df["receita_milhoes"].mean())

    print(f"BASE: {len(df)} linhas | receita total {total:.2f} | média {media:.2f}")

    print("\n=== 1. Total e média gerais ===")
    r = analisar("Compare a receita por ano", df)
    nums = negritos_numericos(r["answer"])
    checar(any(perto(n, total) for n in nums), f"total geral {total:.2f} na resposta")
    checar(any(perto(n, media) for n in nums), f"média geral {media:.2f} na resposta")

    grafico = blocos(r, "chart")[0]
    esperado_ano = df.groupby("ano")["receita_milhoes"].sum().round(2).to_dict()
    conferir_grupos(grafico["data"], "ano", grafico["y"], esperado_ano, "receita por ano")

    print("\n=== 2. Tabela por canal ===")
    r = analisar("Mostre uma tabela com a receita por canal", df)
    tabela = blocos(r, "table")[0]
    esperado_canal = df.groupby("canal")["receita_milhoes"].sum().round(2).to_dict()
    conferir_linhas_tabela(tabela, "canal", esperado_canal, "tabela por canal")

    print("\n=== 3. Participação por região ===")
    r = analisar("Qual a participação de cada região?", df)
    grafico = blocos(r, "chart")[0]
    esperado_regiao = (
        df.dropna(subset=["regiao"])
        .groupby("regiao")["receita_milhoes"]
        .sum()
        .round(2)
        .to_dict()
    )
    conferir_grupos(grafico["data"], "regiao", grafico["y"], esperado_regiao, "participação")
    soma_partes = sum(float(item[grafico["y"]]) for item in grafico["data"])
    checar(perto(soma_partes, total, 0.10), f"partes somam {soma_partes:.2f} (total {total:.2f})")

    print("\n=== 4. Média de ticket médio ===")
    r = analisar("Qual a média de ticket medio por canal?", df)
    media_ticket = float(df["ticket_medio"].mean())
    checar(
        any(perto(n, media_ticket) for n in negritos_numericos(r["answer"])),
        f"média geral de ticket {media_ticket:.2f} na resposta",
    )
    grafico = blocos(r, "chart")[0]
    esperado_ticket = df.groupby("canal")["ticket_medio"].mean().round(2).to_dict()
    conferir_grupos(grafico["data"], "canal", grafico["y"], esperado_ticket, "ticket por canal")

    print("\n=== 5. Filtro por ano ===")
    r = analisar("receita em 2025", df)
    filtrado = df[df["ano"].astype(str) == "2025"]
    esperado_2025 = float(filtrado["receita_milhoes"].sum())
    checar(
        any(perto(n, esperado_2025) for n in negritos_numericos(r["answer"])),
        f"receita de 2025 = {esperado_2025:.2f} na resposta",
    )
    checar(
        f"**{len(filtrado):,} registros**" in r["answer"],
        f"{len(filtrado)} registros de 2025 informados",
    )

    print("\n=== 6. Últimos 12 meses ===")
    r = analisar("receita nos últimos 12 meses", df)
    meses = sorted(df["mes"].unique())[-12:]
    filtrado = df[df["mes"].isin(meses)]
    esperado_12 = float(filtrado["receita_milhoes"].sum())
    checar(
        any(perto(n, esperado_12) for n in negritos_numericos(r["answer"])),
        f"receita dos últimos 12 meses = {esperado_12:.2f} na resposta",
    )
    checar(
        f"**{len(filtrado):,} registros**" in r["answer"],
        f"{len(filtrado)} registros no período informados",
    )

    print("\n=== 7. Máximo e mínimo ===")
    r = analisar("Qual foi o máximo de receita por região?", df)
    grafico = blocos(r, "chart")[0]
    esperado_max = df.groupby("regiao")["receita_milhoes"].max().round(2).to_dict()
    conferir_grupos(grafico["data"], "regiao", grafico["y"], esperado_max, "máximo por região")

    r = analisar("Qual o menor valor de receita por canal?", df)
    grafico = blocos(r, "chart")[0]
    esperado_min = df.groupby("canal")["receita_milhoes"].min().round(2).to_dict()
    conferir_grupos(grafico["data"], "canal", grafico["y"], esperado_min, "mínimo por canal")

    print("\n=== 8. Dashboard ===")
    r = analisar("Crie um dashboard de receita por região e canal", df)
    painel = blocos(r, "dashboard")[0]
    checar(perto(br_num(painel["kpis"][0]["value"]), total), "KPI total do dashboard")
    checar(perto(br_num(painel["kpis"][1]["value"]), media), "KPI média do dashboard")
    serie = next(b for b in painel["blocks"] if b.get("chart_type") == "line")
    chave_tempo = serie["x"]
    esperado_serie = df.groupby(chave_tempo)["receita_milhoes"].sum().round(2).to_dict()
    conferir_grupos(serie["data"], chave_tempo, serie["y"], esperado_serie, "série do dashboard")

    print("\n=== 9. Percentuais dos insights ===")
    r = analisar("Quais regiões tiveram a maior receita?", df)
    texto = blocos(r, "insight")[0]["text"]
    ordenado = df.groupby("regiao")["receita_milhoes"].sum().sort_values(ascending=False)
    pct_lider = (float(ordenado.iloc[0]) / float(ordenado.iloc[1]) - 1) * 100
    pct_concentracao = float(ordenado.iloc[0]) / float(ordenado.sum()) * 100
    percentuais = [float(v.replace(",", ".")) for v in re.findall(r"(\d+,\d)%", texto)]
    checar(
        any(perto(p, pct_lider, 0.2) for p in percentuais),
        f"diferença líder vs 2º ({pct_lider:.1f}%) no insight",
    )
    checar(
        any(perto(p, pct_concentracao, 0.2) for p in percentuais),
        f"concentração do líder ({pct_concentracao:.1f}%) no insight",
    )

    validar_bases_teste()

    print("\n" + "=" * 60)
    if FALHAS:
        print(f"RESULTADO: {len(FALHAS)} falha(s) encontrada(s).")
        for falha in FALHAS:
            print(f" - {falha}")
        return 1
    print("RESULTADO: todos os números conferem com a fonte de dados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
