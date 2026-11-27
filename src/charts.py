"""Criação de figuras Plotly a partir dos blocos de resposta."""

from __future__ import annotations

import pandas as pd
import plotly.express as px


def criar_figura(bloco: dict, tema: dict | None = None):
    """Converte um bloco ``chart`` em uma figura Plotly (ou None se vazio)."""
    dados = bloco.get("data") or []
    if not dados:
        return None

    df = pd.DataFrame(dados)
    if df.empty:
        return None

    x = bloco.get("x") or df.columns[0]
    y = bloco.get("y") or df.columns[-1]
    if x not in df.columns or y not in df.columns:
        return None

    titulo = bloco.get("title") or ""
    tipo = str(bloco.get("chart_type", "bar")).lower()

    cor = bloco.get("color")
    if cor is not None and cor not in df.columns:
        cor = None

    if tipo == "pie":
        fig = px.pie(df, names=x, values=y, title=titulo)
    elif tipo == "line":
        fig = px.line(
            df, x=x, y=y, color=cor, markers=True, title=titulo,
            labels={x: x, y: y},
        )
    else:
        fig = px.bar(df, x=x, y=y, title=titulo)

    fig.update_layout(
        height=400,
        margin=dict(t=60, b=40, l=50, r=20),
        hovermode="closest",
    )

    if tema:
        template = "plotly_dark" if tema.get("escuro") else "plotly_white"
        cores = tema.get("cores_grafico") or [tema.get("acento", "#1565C0")]
        fig.update_layout(
            template=template,
            colorway=cores,
            paper_bgcolor=tema.get("painel"),
            plot_bgcolor=tema.get("painel"),
            font={"color": tema.get("texto")},
            title={"font": {"color": tema.get("texto")}},
            legend={"font": {"color": tema.get("texto_suave")}},
        )
        eixo = {
            "gridcolor": tema.get("borda"),
            "zerolinecolor": tema.get("borda"),
            "tickfont": {"color": tema.get("texto_suave")},
            "title_font": {"color": tema.get("texto_suave")},
        }
        fig.update_xaxes(**eixo)
        fig.update_yaxes(**eixo)
    else:
        fig.update_layout(template="plotly_white")
    return fig
