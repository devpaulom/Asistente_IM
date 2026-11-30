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

# Datas de cadastro/admissão descrevem a entidade, não a venda: filtrar por elas
# reduziria as linhas erradamente (ex.: "receita em 2025" cairia para clientes
# cadastrados em 2025).
COLUNAS_TEMPORAIS_METADADO = (
    "data_cadastro", "data_admissao", "data_nascimento",
    "data_criacao", "data_atualizacao",
)

# Palavras de ligação não devem escolher dimensões: sem isso, "de" casa com
# "fim_de_semana" e vence "regiao" em "participação de cada região".
STOPWORDS = {
    "a", "as", "e", "em", "de", "da", "das", "do", "dos", "no", "na",
    "nos", "nas", "o", "os", "por", "para", "com", "um", "uma", "uns",
    "umas", "cada", "qual", "quais", "como",
}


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

    def _sem_registros(descricao: str):
        vazio = resultado.iloc[0:0].copy()
        vazio.attrs["filtro_sem_registros"] = True
        return vazio, [descricao]

    anos = re.findall(r"\b(20\d{2})\b", texto)
    meses = sorted({num for nome, num in MESES_PT.items() if _contem_termo(texto, nome)})
    ultimos = re.search(r"\bultimos\s+(\d+)\s+meses\b", texto)
    colunas_temporais = [
        coluna for coluna in df.columns
        if any(p in _texto_norm(coluna) for p in COLUNAS_TEMPORAIS)
        and not any(p in _texto_norm(coluna) for p in COLUNAS_TEMPORAIS_METADADO)
    ]
    coluna_periodo = next(
        (coluna for coluna in colunas_temporais if _texto_norm(coluna) == "mes"),
        next((coluna for coluna in colunas_temporais if _texto_norm(coluna) == "data"), None),
    )

    def _tem_valor_temporal(trechos: list[str]) -> bool:
        for coluna in colunas_temporais:
            serie = df[coluna].astype(str)
            if any(
                serie.str.contains(re.escape(trecho), case=False, regex=True).any()
                for trecho in trechos
            ):
                return True
        return False

    # Um ano/mês pedido que não existe deve gerar "sem registros", nunca um
    # relatório de toda a base (isso enganaria quem está analisando).
    if anos and not _tem_valor_temporal(anos):
        return _sem_registros(f"ano {'/'.join(anos)} (sem registros)")
    if meses:
        trechos_mes = (
            [f"-{mes:02d}" for mes in meses]
            + [f"/{mes:02d}" for mes in meses]
            + [nome for nome, numero in MESES_PT.items() if numero in meses]
        )
        if not _tem_valor_temporal(trechos_mes):
            rotulo = ", ".join(f"{mes:02d}" for mes in meses)
            return _sem_registros(f"mês {rotulo} (sem registros)")

    for coluna in colunas_temporais:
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

        # "Últimos N meses" deve usar uma única granularidade mensal. Em bases
        # com data diária + mês, aplicar em ambos deixaria só os últimos dias.
        if ultimos and coluna == coluna_periodo:
            quantidade = min(int(ultimos.group(1)), 24)
            serie_periodo = serie
            if _texto_norm(coluna) == "data":
                serie_periodo = serie.str.slice(0, 7)
            valores = sorted(serie_periodo.dropna().unique())
            if len(valores) > quantidade:
                selecionados = valores[-quantidade:]
                resultado = resultado[serie_periodo.isin(selecionados)]
                aplicados.append(f"últimos {quantidade} períodos")

        if aplicados:
            rotulo = ", ".join(aplicados)
            descricoes.append(
                rotulo if rotulo.startswith(("ano ", "mês ", "últimos ")) else f"{coluna}: {rotulo}"
            )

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

    # Categoria citada explicitamente mas inexistente também é "sem registros".
    colunas_categoricas = [
        coluna for coluna in df.columns
        if not pd.api.types.is_numeric_dtype(df[coluna]) and coluna not in colunas_temporais
    ]
    valores_conhecidos: set[str] = set()
    for coluna in colunas_categoricas:
        valores_conhecidos.update(
            _texto_norm(valor) for valor in df[coluna].dropna().unique()
        )

    for coluna in colunas_categoricas:
        nome = _texto_norm(coluna)
        if nome not in ("regiao", "canal", "produto"):
            continue
        valores_coluna = {_texto_norm(v) for v in df[coluna].dropna().unique()}
        padrao = rf"\b{nome}\s+(?:de\s+|do\s+|da\s+|no\s+|na\s+)?([\wÀ-ÿ-]+)"
        for encontrado in re.finditer(padrao, texto, flags=re.IGNORECASE):
            valor = encontrado.group(1)
            if len(valor) < 3 or valor in {"de", "do", "da", "por", "com", "ou", "nos"}:
                continue
            if _texto_norm(valor) not in valores_coluna:
                return _sem_registros(f"{coluna} = {valor} (sem registros)")

    ignorar = {
        "dashboard", "painel", "visao", "geral", "relatorio", "tabela", "lista",
        "med", "media", "max", "maximo", "min", "minimo", "participacao",
        "evolucao", "tendencia", "receita", "venda", "vendas", "faturamento",
        "cliente", "clientes", "produto", "produtos", "regiao", "regioes",
        "canal", "canais", "ultimos", "meses", "ano", "quantos", "qual",
        "quais", "como", "crie", "mostre", "compare", "analise",
    }
    for encontrado in re.finditer(r"\b(?:na|no|em)\s+([A-ZÀ-Ý][\wÀ-ÿ-]*)", pergunta):
        valor = encontrado.group(1)
        normalizado = _texto_norm(valor)
        if normalizado in valores_conhecidos or normalizado in ignorar or normalizado in MESES_PT:
            continue
        return _sem_registros(f"valor = {valor} (sem registros)")

    # A mesma condição pode aparecer em colunas como "mes" e "ano".
    return resultado, list(dict.fromkeys(descricoes))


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
    tokens = {_singular(p) for p in re.findall(r"[a-z0-9]+", normalizar(texto))}
    return tokens - STOPWORDS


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


def _rotulo_fonte(fonte: str) -> str:
    """Evita 'fonte Fonte testes' quando o nome da origem já começa com 'fonte'."""
    return fonte if fonte.strip().casefold().startswith("fonte") else f"fonte {fonte}"


def _formatar_pct(valor: float) -> str:
    """Percentual com uma casa decimal no padrão brasileiro."""
    return f"{valor:.1f}%".replace(".", ",")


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


def _insights_resumo(
    df: pd.DataFrame,
    visivel: pd.DataFrame,
    coluna_valor: str,
    grupos: list[str],
    metrica: str | None,
    agregacao: str,
    nome_metrica: str,
    temporal: str | None,
    eh_temporal: bool,
) -> list[str]:
    """Gera observações acionáveis para acompanhar gráficos e tabelas."""
    if visivel.empty or coluna_valor not in visivel.columns:
        return []

    ordenado = visivel.sort_values(coluna_valor, ascending=False)
    topo = ordenado.iloc[0]
    rotulo_topo = " / ".join(str(topo[grupo]) for grupo in grupos)
    insights: list[str] = []

    if eh_temporal:
        insights.append(
            f"Pico em **{rotulo_topo}**, com **{_formatar(topo[coluna_valor])}**."
        )
        if temporal and metrica and temporal in df.columns:
            serie = (
                df.dropna(subset=[temporal])
                .groupby(temporal)[metrica]
                .agg(agregacao)
                .sort_index()
            )
            if len(serie) >= 2 and float(serie.iloc[0]):
                variacao = (float(serie.iloc[-1]) / float(serie.iloc[0]) - 1) * 100
                direcao = "cresceu" if variacao >= 0 else "recuou"
                insights.append(
                    f"De **{serie.index[0]}** a **{serie.index[-1]}**, "
                    f"{nome_metrica.lower()} {direcao} **{_formatar_pct(abs(variacao))}**."
                )
        if len(ordenado) > 1:
            media = float(ordenado[coluna_valor].mean())
            if media:
                acima = (float(topo[coluna_valor]) / media - 1) * 100
                if abs(acima) >= 5:
                    insights.append(
                        f"O pico está **{_formatar_pct(abs(acima))}** "
                        f"{'acima' if acima >= 0 else 'abaixo'} da média dos períodos "
                        f"(**{_formatar(media)}**)."
                    )
        return insights[:4]

    total = float(ordenado[coluna_valor].sum())
    if len(ordenado) > 1:
        segundo = ordenado.iloc[1]
        rotulo_segundo = " / ".join(str(segundo[grupo]) for grupo in grupos)
        if float(segundo[coluna_valor]):
            diferenca = (float(topo[coluna_valor]) / float(segundo[coluna_valor]) - 1) * 100
            insights.append(
                f"**{rotulo_topo}** lidera, **{_formatar_pct(abs(diferenca))}** "
                f"{'acima' if diferenca >= 0 else 'abaixo'} de **{rotulo_segundo}**."
            )

    if total and metrica and not _eh_percentual(metrica):
        participacao = float(topo[coluna_valor]) / total * 100
        if participacao >= 15:
            insights.append(
                f"**{rotulo_topo}** concentra **{_formatar_pct(participacao)}** do total de "
                f"{nome_metrica.lower()}."
            )

    if len(ordenado) > 2:
        menor = ordenado.iloc[-1]
        rotulo_menor = " / ".join(str(menor[grupo]) for grupo in grupos)
        insights.append(
            f"**{rotulo_menor}** tem o menor resultado: "
            f"**{_formatar(menor[coluna_valor])}**."
        )

    media = float(ordenado[coluna_valor].mean())
    if media and len(ordenado) > 1:
        diferenca = (float(topo[coluna_valor]) / media - 1) * 100
        if abs(diferenca) >= 5:
            insights.append(
                f"O líder está **{_formatar_pct(abs(diferenca))}** "
                f"{'acima' if diferenca >= 0 else 'abaixo'} da média entre os grupos "
                f"(**{_formatar(media)}**)."
            )

    return insights[:4]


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
    insights_dashboard: list[str] = []

    if tempo:
        serie_resumo, coluna = _resumo_grupos(
            df, [tempo], metrica, agregacao, limite=36, manter_ordem=True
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
        insights_dashboard.extend(
            _insights_resumo(
                df, serie_resumo, coluna, [tempo], metrica, agregacao,
                nome_metrica, tempo, True,
            )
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
        if indice == 0:
            insights_dashboard.extend(
                _insights_resumo(
                    df, agrupado, coluna, [dimensao], metrica, agregacao,
                    nome_metrica, tempo, False,
                )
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

    if insights_dashboard:
        blocos.append(
            {
                "type": "insight",
                "title": "Insights principais",
                "text": "\n".join(f"- {item}" for item in insights_dashboard[:4]),
            }
        )

    descricao_dims = ", ".join(dimensoes) if dimensoes else "colunas disponíveis"
    answer = (
        f"Criei um dashboard com **{len(kpis)} indicadores** e **{len(blocos)} painéis** "
        f"a partir de **{len(df):,} registros** da {_rotulo_fonte(fonte)}. "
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
    fonte: str = "Fonte testes",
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

    if df is not None and df.empty and getattr(df, "attrs", {}).get("filtro_sem_registros"):
        return {
            "answer": "Não encontrei registros com os filtros interpretados da pergunta.",
            "blocks": [],
        }
    if df is None or df.empty:
        df = demo_dataframe()
        avisos.append("Não havia dados carregados; usei o dataset de testes.")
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

    def eh_chave(coluna: str) -> bool:
        """Chaves de dimensão não são medidas nem dimensões de análise."""
        nome = normalizar(coluna)
        return re.search(r"(^|_)(id|num|cod|codigo)$", nome) is not None

    colunas_chave = [coluna for coluna in df.columns if eh_chave(coluna)]
    numericas = [
        coluna for coluna in df.select_dtypes(include=["number"]).columns
        if coluna not in colunas_chave
        and normalizar(coluna) not in {"ano", "mes", "data", "periodo"}
    ]
    categoricas = [
        coluna for coluna in df.columns
        if coluna not in numericas and coluna not in colunas_chave
    ]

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
    if (
        _tem(pergunta, *PALAVRAS_PARTICIPACAO)
        and metrica
        and _eh_percentual(metrica)
    ):
        # "participação por região" é participação da receita, não a média de
        # uma coluna de percentual pré-calculada linha a linha.
        receitas = [
            coluna for coluna in numericas
            if any(termo in normalizar(coluna) for termo in ("receita", "faturamento", "venda"))
        ]
        if receitas:
            metrica = receitas[0]

    evolucao = _tem(pergunta, *PALAVRAS_EVOLUCAO)
    pede_tabela = _tem(pergunta, *PALAVRAS_TABELA)

    if _tem(pergunta, *PALAVRAS_DASHBOARD):
        return construir_dashboard(
            pergunta, df, metrica, categoricas, temporais,
            pontuacao, fonte, avisos,
        )

    # Dimensão: em perguntas temporais, o tempo manda; se a pergunta citar uma
    # granularidade (mês, ano, data), usa a coluna citada em vez da data diária.
    if evolucao and temporais:
        citadas = [
            coluna
            for coluna in temporais
            if pontuacao(coluna) > 0
            and (
                normalizar(coluna) in {"data", "mes", "ano", "periodo", "semana"}
                or normalizar(coluna).startswith("data_")
            )
        ]
        dimensao = max(citadas, key=pontuacao) if citadas else temporais[0]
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
        rotulos_dimensao = {
            f"nome_{normalizar(dimensao)}",
            f"{normalizar(dimensao)}_nome",
        }
        candidatos = [
            c
            for c in categoricas
            if c != dimensao
            and pontuacao(c) > 0
            and normalizar(c) not in rotulos_dimensao
        ]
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
    truncado = False
    if tipo_grafico == "line":
        # Em séries com cor, cada período tem várias linhas; limite por período,
        # não por linha, para não cortar 3 anos de histórico em 12 meses.
        periodos = resumo[dimensao].dropna().unique().tolist()
        limite_periodos = 60
        visivel = resumo
        if len(periodos) > limite_periodos:
            selecionados = set(periodos[-limite_periodos:])
            visivel = resumo[resumo[dimensao].isin(selecionados)]
            truncado = True
            avisos.append(
                f"Mostrando os últimos {limite_periodos} de {len(periodos)} períodos."
            )
    else:
        limite = 12 if tipo_grafico == "pie" else 20
        visivel = resumo.head(limite)
        truncado = total_grupos > limite
        if truncado:
            avisos.append(
                f"Mostrando {limite} de {total_grupos} grupos; use uma pergunta mais específica para ver todos."
            )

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

    if tipo_grafico is None or (tipo_grafico in ("bar", "pie") and truncado):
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
    partes = [f"Analisei **{len(df):,} registros** da {_rotulo_fonte(fonte)}."]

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

    nome_metrica = metrica.replace("_", " ").capitalize() if metrica else "Registros"
    insights = _insights_resumo(
        df,
        visivel,
        coluna_valor,
        grupos,
        metrica,
        agregacao,
        nome_metrica,
        dimensao if tipo_grafico == "line" and dimensao in temporais else None,
        tipo_grafico == "line",
    )
    if insights:
        blocos.append(
            {
                "type": "insight",
                "title": "Insights",
                "text": "\n".join(f"- {item}" for item in insights),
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
