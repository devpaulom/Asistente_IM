"""Motor de análise do modo teste.

Interpreta a pergunta em português, escolhe métrica/dimensão/agregação,
calcula os resultados sobre o DataFrame e devolve o mesmo formato de
resposta usado pelos provedores de IA (texto + blocos visuais).
"""

from __future__ import annotations

import numbers
import re
import unicodedata

import pandas as pd

from .data_sources import demo_dataframe, normalizar

PALAVRAS_EVOLUCAO = (
    "evoluc", "tendenc", "ao longo", "mensal", "historico",
    "serie temporal", "por mes", "crescimento", "ao decorrer",
)
PALAVRAS_PARTICIPACAO = ("participa", "share", "distribui", "percentual", "proporcao", "%")
PALAVRAS_TABELA = ("tabela", "liste", "lista", "detalhe", "registro", "mostre os dados")
PALAVRAS_DASHBOARD = (
    "dashboard", "painel", "quadro", "visao geral", "resumo executivo",
    "relatorio", "indicadores", "kpis", "kpi",
)
PALAVRAS_MEDIA = ("media", "medio", "ticket medio")
PALAVRAS_MAX = ("maximo", "maior valor", "pico")
PALAVRAS_MIN = ("minimo", "menor valor")

MESES_PT = {
    "janeiro": 1, "jan": 1, "fevereiro": 2, "fev": 2, "março": 3, "marco": 3,
    "mar": 3, "abril": 4, "abr": 4, "maio": 5, "mai": 5, "junho": 6, "jun": 6,
    "julho": 7, "jul": 7, "agosto": 8, "ago": 8, "setembro": 9, "set": 9,
    "outubro": 10, "out": 10, "novembro": 11, "nov": 11, "dezembro": 12, "dez": 12,
}
COLUNAS_TEMPORAIS = ("mes", "ano", "data", "periodo", "trimestre", "semana")


def _texto_norm(texto: object) -> str:
    """Remove acentos e caixa para comparar termos da pergunta."""
    sem_acento = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in sem_acento if not unicodedata.combining(c)).casefold()


def _contem_termo(texto: str, termo: str) -> bool:
    """Busca o termo como palavra/frase inteira, evitando 'norte' em 'nordeste'."""
    return re.search(rf"(?<!\w){re.escape(termo)}(?!\w)", texto) is not None


def aplicar_filtros(pergunta: str, df):
    """Interpreta filtros simples na pergunta e devolve (df_filtrado, descricoes).

    Entende anos, meses, "últimos N meses" e valores exatos presentes em colunas
    categóricas (ex.: Sudeste, Online, Premium). Não altera o DataFrame original.
    """
    if df is None or df.empty:
        return df, []

    texto = _texto_norm(pergunta)
    resultado = df
    descricoes: list[str] = []

    anos = re.findall(r"\b(20\d{2})\b", texto)
    meses = sorted({num for nome, num in MESES_PT.items() if _contem_termo(texto, nome)})
    ultimos = re.search(r"\bultimos\s+(\d+)\s+meses\b", texto)

    for coluna in df.columns:
        nome = _texto_norm(coluna)
        if not any(p in nome for p in COLUNAS_TEMPORAIS):
            continue
        serie = resultado[coluna].astype(str)
        aplicados: list[str] = []

        if anos:
            mascara = serie.apply(lambda valor: any(ano in valor for ano in anos))
            if mascara.any():
                resultado = resultado[mascara]
                serie = resultado[coluna].astype(str)
                aplicados.append("ano " + "/".join(anos))

        if meses:
            mascara = serie.apply(
                lambda valor: any(f"-{mes:02d}" in valor or f"/{mes:02d}" in valor for mes in meses)
            )
            if mascara.any():
                resultado = resultado[mascara]
                serie = resultado[coluna].astype(str)
                aplicados.append("mês " + "/".join(f"{mes:02d}" for mes in meses))

        if ultimos:
            quantidade = min(int(ultimos.group(1)), 24)
            valores = sorted(serie.unique())
            if len(valores) > quantidade:
                selecionados = valores[-quantidade:]
                resultado = resultado[serie.isin(selecionados)]
                aplicados.append(f"últimos {quantidade} períodos")

        if aplicados:
            descricoes.append(f"{coluna}: {', '.join(aplicados)}")

    for coluna in df.columns:
        if pd.api.types.is_numeric_dtype(df[coluna]):
            continue
        nome = _texto_norm(coluna)
        if any(p in nome for p in COLUNAS_TEMPORAIS):
            continue

        valores = []
        for valor in df[coluna].dropna().unique():
            texto_valor = str(valor).strip()
            if len(texto_valor) >= 3 and _contem_termo(texto, _texto_norm(texto_valor)):
                valores.append(valor)

        if valores:
            resultado = resultado[resultado[coluna].isin(valores)]
            descricoes.append(f"{coluna} = {', '.join(str(v) for v in valores)}")

    return resultado, descricoes


def _singular(palavra: str) -> str:
    """Reduz plurais comuns do português para melhorar a correspondência."""
    if palavra.endswith("coes"):
        return palavra[:-4] + "cao"
    if palavra.endswith("oes"):
        return palavra[:-3] + "ao"
    if palavra.endswith("ais"):
        return palavra[:-3] + "al"
    if palavra.endswith("eis"):
        return palavra[:-3] + "el"
    if palavra.endswith("es") and len(palavra) > 4:
        return palavra[:-2]
    if palavra.endswith("s") and len(palavra) > 3:
        return palavra[:-1]
    return palavra


def _tokens(texto: object) -> set[str]:
    return {_singular(p) for p in re.findall(r"[a-z0-9]+", normalizar(texto))}


def _tem(pergunta: str, *termos: str) -> bool:
    texto = normalizar(pergunta)
    return any(termo in texto for termo in termos)


def _valor_json(valor):
    """Converte valores pandas/numpy para tipos serializáveis em JSON."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return None
    if isinstance(valor, numbers.Integral):
        return int(valor)
    if isinstance(valor, numbers.Real):
        return round(float(valor), 2)
    return str(valor)


def _formatar(valor) -> str:
    if isinstance(valor, numbers.Real) and not isinstance(valor, bool):
        return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(valor)


def _eh_percentual(coluna: str) -> bool:
    nome = normalizar(coluna)
    return any(termo in nome for termo in ("pct", "percent", "proporcao", "share", "taxa", "indice"))


def _metrica_padrao(numericas: list[str]) -> str | None:
    """Escolhe uma medida de negócio; evita somar colunas de percentual."""
    if not numericas:
        return None

    def prioridade(coluna: str) -> int:
        nome = normalizar(coluna)
        if _eh_percentual(coluna):
            return 0
        if any(termo in nome for termo in ("receita", "faturamento", "lucro", "venda")):
            return 3
        if any(termo in nome for termo in ("unidade", "quantidade", "qtd", "ticket", "valor")):
            return 2
        return 1

    return max(numericas, key=prioridade)


def _resumo_grupos(
    df: pd.DataFrame,
    dimensoes: list[str],
    metrica: str | None,
    agregacao: str = "sum",
    limite: int | None = None,
    manter_ordem: bool = False,
) -> tuple[pd.DataFrame, str]:
    """Agrupa o DataFrame e devolve (tabela resumida, nome da coluna de valor)."""
    base = df.dropna(subset=dimensoes).copy()
    if metrica:
        rotulo = "Média" if agregacao == "mean" else "Total"
        coluna_valor = f"{rotulo} de {metrica}"
        agrupado = (
            base.groupby(dimensoes, dropna=False)[metrica]
            .agg(agregacao)
            .reset_index()
            .rename(columns={metrica: coluna_valor})
        )
        agrupado[coluna_valor] = agrupado[coluna_valor].round(2)
    else:
        coluna_valor = "Quantidade"
        agrupado = (
            base.groupby(dimensoes, dropna=False).size().reset_index(name=coluna_valor)
        )

    if not manter_ordem:
        agrupado = agrupado.sort_values(coluna_valor, ascending=False)
    if limite:
        agrupado = agrupado.head(limite)
    return agrupado, coluna_valor


def _registros_json(tabela: pd.DataFrame) -> list[dict]:
    return [
        {chave: _valor_json(valor) for chave, valor in linha.items()}
        for linha in tabela.to_dict(orient="records")
    ]


def construir_dashboard(
    pergunta: str,
    df: pd.DataFrame,
    metrica: str | None,
    categoricas: list[str],
    temporais: list[str],
    pontuacao,
    fonte: str,
    avisos: list[str],
) -> dict:
    """Monta um painel com KPIs, gráficos e tabela a partir dos dados carregados."""
    nome_metrica = metrica.replace("_", " ").capitalize() if metrica else "Registros"
    tempo = temporais[0] if temporais else None
    metrica_percentual = bool(metrica and _eh_percentual(metrica))
    agregacao = "mean" if metrica_percentual else "sum"
    rotulo_total = "Média" if metrica_percentual else "Total"

    kpis: list[dict] = []
    if metrica:
        kpis.append(
            {"label": f"{rotulo_total} de {nome_metrica}", "value": _formatar(df[metrica].agg(agregacao))}
        )
        kpis.append({"label": f"Média de {nome_metrica}", "value": _formatar(df[metrica].mean())})

    if tempo and metrica:
        serie = df.dropna(subset=[tempo]).groupby(tempo)[metrica].agg(agregacao).sort_index()
        if len(serie) >= 2 and serie.iloc[-2]:
            variacao = (float(serie.iloc[-1]) / float(serie.iloc[-2]) - 1) * 100
            kpis.append(
                {
                    "label": "Último período vs anterior",
                    "value": _formatar(serie.iloc[-1]),
                    "delta": f"{variacao:+.1f}%".replace(".", ","),
                }
            )
    kpis.append({"label": "Registros", "value": f"{len(df):,}".replace(",", ".")})
    if metrica:
        kpis.append({"label": "Maior valor", "value": _formatar(df[metrica].max())})
    kpis = kpis[:4]

    citadas = sorted(
        [coluna for coluna in categoricas if pontuacao(coluna) > 0],
        key=pontuacao,
        reverse=True,
    )
    dimensoes = [d for d in (citadas or sorted(categoricas, key=pontuacao, reverse=True)) if d != tempo][:2]

    blocos: list[dict] = []

    if tempo:
        serie_resumo, coluna = _resumo_grupos(
            df, [tempo], metrica, agregacao, limite=24, manter_ordem=True
        )
        blocos.append(
            {
                "type": "chart",
                "title": f"Evolução de {nome_metrica.lower()} por {tempo}",
                "chart_type": "line",
                "x": tempo,
                "y": coluna,
                "data": _registros_json(serie_resumo),
            }
        )

    tem_participacao = _tem(pergunta, *PALAVRAS_PARTICIPACAO)
    for indice, dimensao in enumerate(dimensoes):
        agrupado, coluna = _resumo_grupos(df, [dimensao], metrica, agregacao, limite=10)
        blocos.append(
            {
                "type": "chart",
                "title": f"{nome_metrica} por {dimensao}",
                "chart_type": "pie" if tem_participacao and indice == 0 else "bar",
                "x": dimensao,
                "y": coluna,
                "data": _registros_json(agrupado),
            }
        )

    if dimensoes:
        tabela, coluna = _resumo_grupos(df, dimensoes[:2], metrica, agregacao, limite=12)
        blocos.append(
            {
                "type": "table",
                "title": f"Resumo por {', '.join(dimensoes[:2])}",
                "columns": [str(c) for c in tabela.columns],
                "rows": [
                    [_valor_json(valor) for valor in linha]
                    for linha in tabela.itertuples(index=False, name=None)
                ],
            }
        )
        primeira_linha = tabela.iloc[0]
        rotulo_top = " / ".join(str(primeira_linha[d]) for d in dimensoes[:2])
        blocos.append(
            {
                "type": "insight",
                "text": (
                    f"{rotulo_top} aparece no topo do painel com "
                    f"{_formatar(primeira_linha[coluna])} em {nome_metrica.lower()}."
                ),
            }
        )

    descricao_dims = ", ".join(dimensoes) if dimensoes else "colunas disponíveis"
    answer = (
        f"Criei um dashboard com **{len(kpis)} indicadores** e **{len(blocos)} painéis** "
        f"a partir de **{len(df):,} registros** da fonte *{fonte}*. "
        f"Dimensões destacadas: {descricao_dims}"
        + (f"; período: {tempo}." if tempo else ".")
    )
    if avisos:
        answer = "> " + " ".join(avisos) + "\n\n" + answer

    return {
        "answer": answer,
        "blocks": [
            {
                "type": "dashboard",
                "title": f"Dashboard de {nome_metrica.lower()}",
                "kpis": kpis,
                "blocks": blocos,
            }
        ],
    }


def analisar(
    pergunta: str,
    df: pd.DataFrame | None,
    web_results: list[dict] | None = None,
    fonte: str = "Demo (integrada)",
    filtros: list[str] | None = None,
) -> dict:
    """Produz {"answer": str, "blocks": list} a partir da pergunta e dos dados."""
    web_results = web_results or []
    avisos: list[str] = []

    if (df is None or df.empty) and web_results:
        itens = [item for item in web_results if item.get("titulo")][:5]
        links = "\n".join(
            f"- [{item['titulo']}]({item['url']})"
            if item.get("url")
            else f"- {item['titulo']}"
            for item in itens
        )
        return {
            "answer": (
                "Não há dados tabulares carregados nesta fonte. "
                "Segue o que encontrei na busca:\n\n" + (links or "Nenhum trecho disponível.")
            ),
            "blocks": [],
        }

    if df is None or df.empty:
        df = demo_dataframe()
        avisos.append("Não havia dados carregados; usei o dataset de demonstração.")
    else:
        df = df.copy()

    df.columns = [str(coluna).strip() for coluna in df.columns]
    if df.empty:
        return {"answer": "Não há dados para analisar.", "blocks": []}

    if filtros is None:
        df, filtros = aplicar_filtros(pergunta, df)
    if filtros:
        avisos.append("Filtros aplicados: " + "; ".join(filtros) + ".")
    if df.empty:
        return {
            "answer": "Não encontrei registros com os filtros interpretados da pergunta.",
            "blocks": [],
        }

    tokens_pergunta = _tokens(pergunta)

    def pontuacao(coluna: str) -> int:
        return len(tokens_pergunta & _tokens(coluna))

    numericas = df.select_dtypes(include=["number"]).columns.tolist()
    categoricas = [coluna for coluna in df.columns if coluna not in numericas]

    def eh_temporal(coluna: str) -> bool:
        nome = normalizar(coluna)
        if pd.api.types.is_datetime64_any_dtype(df[coluna]):
            return True
        return any(p in nome for p in ("mes", "data", "ano", "trimestre", "periodo", "semana"))

    temporais = [coluna for coluna in categoricas if eh_temporal(coluna)]

    # Métrica: prioriza a coluna citada na pergunta.
    metrica = max(numericas, key=pontuacao, default=None) if numericas else None
    if numericas and pontuacao(metrica) == 0:
        metrica = _metrica_padrao(numericas)

    evolucao = _tem(pergunta, *PALAVRAS_EVOLUCAO)
    pede_tabela = _tem(pergunta, *PALAVRAS_TABELA)

    if _tem(pergunta, *PALAVRAS_DASHBOARD):
        return construir_dashboard(
            pergunta, df, metrica, categoricas, temporais,
            pontuacao, fonte, avisos,
        )

    # Dimensão: em perguntas temporais, o tempo manda; senão, a coluna citada.
    if evolucao and temporais:
        dimensao = temporais[0]
    elif categoricas:
        dimensao = max(categoricas, key=pontuacao)
    else:
        dimensao = df.columns[0]

    # Agregação.
    if _tem(pergunta, *PALAVRAS_MEDIA):
        agregacao, rotulo_ag = "mean", "Média"
    elif _tem(pergunta, *PALAVRAS_MAX):
        agregacao, rotulo_ag = "max", "Máximo"
    elif _tem(pergunta, *PALAVRAS_MIN):
        agregacao, rotulo_ag = "min", "Mínimo"
    elif _tem(pergunta, *PALAVRAS_PARTICIPACAO) and metrica and any(
        termo in normalizar(metrica) for termo in ("pct", "percent", "participa")
    ):
        agregacao, rotulo_ag = "mean", "Média"
    else:
        agregacao, rotulo_ag = "sum", "Total"

    # Tipo de visualização.
    if pede_tabela:
        tipo_grafico = None
    elif _tem(pergunta, *PALAVRAS_PARTICIPACAO):
        tipo_grafico = "pie"
    elif evolucao and dimensao in temporais:
        tipo_grafico = "line"
    elif categoricas:
        tipo_grafico = "bar"
    else:
        tipo_grafico = None

    # Em séries temporais, uma segunda dimensão citada vira a cor da linha.
    cor = None
    if tipo_grafico == "line":
        candidatos = [c for c in categoricas if c != dimensao and pontuacao(c) > 0]
        if candidatos:
            cor = max(candidatos, key=pontuacao)

    trabalho = df.dropna(subset=[dimensao]).copy()
    if cor:
        trabalho = trabalho.dropna(subset=[cor])

    ordem_temporal = None
    if tipo_grafico == "line" and dimensao in temporais:
        ordem_temporal = pd.to_datetime(trabalho[dimensao], errors="coerce")
        trabalho = trabalho.assign(_ordem=ordem_temporal).dropna(subset=["_ordem"])
        trabalho = trabalho.sort_values("_ordem")

    grupos = [dimensao] + ([cor] if cor else [])
    if metrica is None:
        resumo = (
            trabalho.groupby(grupos, sort=(tipo_grafico != "line"), dropna=False)
            .size()
            .reset_index(name="Quantidade")
        )
        coluna_valor = "Quantidade"
    else:
        resumo = (
            trabalho.groupby(grupos, sort=(tipo_grafico != "line"), dropna=False)[metrica]
            .agg(agregacao)
            .reset_index()
        )
        coluna_valor = f"{rotulo_ag} de {metrica}"
        resumo = resumo.rename(columns={metrica: coluna_valor})
        resumo[coluna_valor] = resumo[coluna_valor].round(2)

    if tipo_grafico in ("bar", "pie") or pede_tabela:
        resumo = resumo.sort_values(coluna_valor, ascending=False)

    total_grupos = len(resumo)
    limite = 60 if tipo_grafico == "line" else (12 if tipo_grafico == "pie" else 20)
    visivel = resumo.tail(limite) if tipo_grafico == "line" else resumo.head(limite)
    if total_grupos > limite:
        avisos.append(f"Mostrando {limite} de {total_grupos} grupos; use uma pergunta mais específica para ver todos.")

    # Blocos visuais.
    blocos: list[dict] = []
    registros_json = [
        {chave: _valor_json(valor) for chave, valor in linha.items()}
        for linha in visivel.to_dict(orient="records")
    ]
    titulo = f"{rotulo_ag} de {metrica or 'registros'} por {dimensao}" + (f" e {cor}" if cor else "")

    if tipo_grafico is not None:
        blocos.append(
            {
                "type": "chart",
                "title": titulo,
                "chart_type": tipo_grafico,
                "x": dimensao,
                "y": coluna_valor,
                **({"color": cor} if cor else {}),
                "data": registros_json,
            }
        )

    if tipo_grafico is None or total_grupos > limite:
        blocos.append(
            {
                "type": "table",
                "title": titulo,
                "columns": [str(c) for c in visivel.columns],
                "rows": [
                    [_valor_json(valor) for valor in linha]
                    for linha in visivel.itertuples(index=False, name=None)
                ],
            }
        )

    if visivel.empty:
        return {
            "answer": "Não encontrei registros com os filtros implícitos na pergunta.",
            "blocks": [],
        }

    primeira = visivel.loc[visivel[coluna_valor].idxmax()]
    rotulo_top = " / ".join(str(primeira[c]) for c in grupos)
    partes = [f"Analisei **{len(df):,} registros** da fonte *{fonte}*."]

    if metrica and agregacao == "mean":
        partes.append(
            f"Métrica: **{metrica}** (média). "
            f"Média geral: **{_formatar(df[metrica].mean())}**."
        )
    elif metrica:
        partes.append(
            f"Métrica: **{metrica}** ({rotulo_ag.lower()}). "
            f"Total geral: **{_formatar(df[metrica].sum())}**; "
            f"média geral: **{_formatar(df[metrica].mean())}**."
        )
    partes.append(
        f"Destaque: **{rotulo_top}** com **{_formatar(primeira[coluna_valor])}** "
        f"({coluna_valor.lower()})."
    )

    media_grupos = visivel[coluna_valor].mean()
    if len(visivel) > 1 and media_grupos:
        diferenca = (float(primeira[coluna_valor]) / float(media_grupos) - 1) * 100
        direcao = "acima" if diferenca >= 0 else "abaixo"
        blocos.append(
            {
                "type": "insight",
                "text": (
                    f"{rotulo_top} está {abs(diferenca):.1f}% {direcao} da média "
                    f"entre os grupos analisados ({_formatar(media_grupos)})."
                ),
            }
        )

    if web_results:
        itens = [item for item in web_results if item.get("titulo")][:3]
        if itens:
            links = "\n".join(
                f"- [{item['titulo']}]({item['url']})" if item.get("url") else f"- {item['titulo']}"
                for item in itens
            )
            partes.append(f"**Resultados da busca recente:**\n{links}")

    if avisos:
        partes.insert(0, "> " + " ".join(avisos))

    return {"answer": "\n\n".join(partes), "blocks": blocos}
