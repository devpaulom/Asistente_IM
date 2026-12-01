"""Assistente de Inteligência de Mercado — interface Streamlit."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime

import pandas as pd
import streamlit as st

from src import data_sources as fontes
from src import modelo as modelador
from src.analyst import aplicar_filtros
from src.charts import criar_figura
from src.llm import (
    Contexto,
    ErroProvedor,
    ProvedorOpenAI,
    ProvedorTeste,
    listar_modelos,
)
from src.providers import (
    PROVEDORES,
    SELECAO_VAZIA,
    config_do_provedor,
    detectar_provedor,
)


st.set_page_config(
    page_title="Assistente de Inteligência de Mercado",
    page_icon="📊",
    layout="wide",
)

TEMAS = {
    "Claro": {
        "escuro": False,
        "fundo": "#FFFFFF",
        "painel": "#FFFFFF",
        "secundario": "#F7F8FA",
        "texto": "#2F2D2B",
        "texto_suave": "#6B7280",
        "acento": "#1565C0",
        "acento2": "#0EA5A5",
        "topo": "linear-gradient(120deg, #0B2545 0%, #123C6E 55%, #1565C0 100%)",
        "borda": "#E3E6EA",
        "sombra": "0 10px 30px rgba(15, 35, 65, 0.08)",
        "chat_usuario": "#EAF2FB",
        "chat_assistente": "#FFFFFF",
        "raio": "0.6rem",
        "cores_grafico": [
            "#1565C0", "#42A5F5", "#0D47A1", "#64B5F6", "#1976D2",
            "#90CAF9", "#1E88E5", "#BBDEFB",
        ],
    },
    "Escuro": {
        "escuro": True,
        "fundo": "#000000",
        "painel": "#141414",
        "secundario": "#0A0A0A",
        "texto": "#F5F5F5",
        "texto_suave": "#A3A3A3",
        "acento": "#3B82F6",
        "acento2": "#22D3EE",
        "topo": "linear-gradient(120deg, #060B14 0%, #0D1B2E 55%, #123C6E 100%)",
        "borda": "#2A2A2A",
        "sombra": "0 10px 30px rgba(0, 0, 0, 0.45)",
        "chat_usuario": "#172033",
        "chat_assistente": "#141414",
        "raio": "0.35rem",
        "cores_grafico": [
            "#3B82F6", "#64748B", "#1D4ED8", "#94A3B8", "#2563EB",
            "#475569", "#60A5FA", "#CBD5E1",
        ],
    },
}


def css_tema(nome: str) -> str:
    """Devolve CSS que aplica as cores do tema escolhido a toda a interface."""
    t = TEMAS[nome]
    esquema = "dark" if t["escuro"] else "light"
    return f"""
    <style>
      *, *::before, *::after {{ box-sizing: border-box; }}
      body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{
        background-color: {t['fundo']} !important;
        color: {t['texto']} !important;
        color-scheme: {esquema};
        font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif !important;
      }}
      .block-container {{ padding-top: 3rem !important; padding-bottom: 3rem !important; }}
      [data-testid="stDecoration"] {{ display: none !important; }}
      [data-testid="stHeader"], .stAppHeader {{
        background-color: {t['fundo']} !important;
        color: {t['texto']} !important;
      }}
      h1, h2, h3 {{ font-weight: 600 !important; letter-spacing: -0.02em !important; }}
      [data-testid="stMarkdownContainer"] p {{ line-height: 1.55; font-size: 0.94rem; }}
      .corp-header {{
        display: flex; align-items: flex-start; justify-content: space-between;
        gap: 1rem; flex-wrap: wrap;
        margin: 0 0 1rem; padding: 1.35rem 1.5rem;
        background: {t['topo']};
        border-radius: calc({t['raio']} * 1.6);
        box-shadow: {t['sombra']};
        position: relative; overflow: hidden;
      }}
      .corp-header::after {{
        content: ""; position: absolute; right: -60px; top: -80px;
        width: 260px; height: 260px; border-radius: 50%;
        background: radial-gradient(circle, rgba(255,255,255,0.14), transparent 65%);
        pointer-events: none;
      }}
      .corp-brand {{ display: flex; align-items: center; gap: 0.85rem; position: relative; z-index: 1; }}
      .corp-mark {{
        display: grid; place-items: center;
        width: 2.7rem; height: 2.7rem; flex: 0 0 2.7rem;
        background: linear-gradient(135deg, {t['acento']}, {t['acento2']});
        color: #FFFFFF;
        border-radius: calc({t['raio']} * 1.2);
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.25);
        font-size: 0.86rem; font-weight: 800; letter-spacing: 0.06em;
      }}
      .corp-eyebrow {{
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.14em;
        text-transform: uppercase; color: rgba(255,255,255,0.72) !important;
      }}
      .corp-title {{
        font-size: 1.5rem; font-weight: 700; line-height: 1.2;
        letter-spacing: -0.02em; color: #FFFFFF !important;
      }}
      .corp-subtitle {{
        margin-top: 0.25rem; font-size: 0.85rem;
        color: rgba(255,255,255,0.78) !important; line-height: 1.4;
      }}
      .corp-status {{
        display: inline-flex; align-items: center; gap: 0.45rem;
        padding: 0.34rem 0.7rem; border-radius: 999px;
        background: rgba(255,255,255,0.10);
        border: 1px solid rgba(255,255,255,0.22);
        color: #FFFFFF; font-size: 0.72rem; font-weight: 600;
        letter-spacing: 0.03em; position: relative; z-index: 1;
        white-space: nowrap;
      }}
      .corp-status-dot {{
        width: 0.45rem; height: 0.45rem; border-radius: 50%;
        background: #34D399; box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.22);
      }}
      .corp-header-main {{ min-width: 0; }}
      .corp-header .corp-pill {{
        background: rgba(255,255,255,0.10);
        border-color: rgba(255,255,255,0.22);
        color: rgba(255,255,255,0.88);
      }}
      .corp-header .corp-pill::before {{ background-color: {t['acento2']}; }}
      .corp-side-brand {{
        display: flex; align-items: center; gap: 0.6rem;
        margin: 0 0 0.9rem; padding-bottom: 0.8rem;
        border-bottom: 1px solid {t['borda']};
      }}
      .corp-side-brand .corp-mark {{
        width: 2rem; height: 2rem; flex: 0 0 2rem;
        font-size: 0.7rem; border-radius: {t['raio']};
      }}
      .corp-side-name {{ font-size: 0.9rem; font-weight: 700; color: {t['texto']}; line-height: 1.2; }}
      .corp-side-plan {{ font-size: 0.66rem; color: {t['texto_suave']}; letter-spacing: 0.05em; text-transform: uppercase; }}
      .corp-side-label {{
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.12em;
        text-transform: uppercase; color: {t['texto_suave']};
        margin: 0.2rem 0 0.35rem;
      }}
      .corp-badge {{
        display: inline-block; padding: 0.15rem 0.5rem;
        border-radius: {t['raio']}; border: 1px solid {t['borda']};
        background-color: {t['secundario']}; color: {t['texto_suave']};
        font-size: 0.7rem; font-weight: 600; letter-spacing: 0.05em;
        text-transform: uppercase;
      }}
      .corp-pill-row {{
        display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.8rem;
      }}
      .corp-pill {{
        display: inline-flex; align-items: center; gap: 0.38rem;
        padding: 0.28rem 0.62rem; border: 1px solid {t['borda']};
        border-radius: 999px; background-color: {t['secundario']};
        color: {t['texto_suave']}; font-size: 0.7rem; font-weight: 600;
        letter-spacing: 0.02em;
      }}
      .corp-pill::before {{
        content: ""; width: 0.4rem; height: 0.4rem;
        border-radius: 50%; background-color: {t['acento']};
      }}
      .corp-hero {{
        margin: 0.45rem 0 1rem; padding: 1.25rem 1.35rem;
        border: 1px solid {t['borda']}; border-radius: calc({t['raio']} * 1.3);
        background: linear-gradient(135deg, {t['secundario']}, {t['painel']});
        border-left: 4px solid {t['acento']};
        box-shadow: {t['sombra']};
      }}
      .corp-hero-kicker {{
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.14em;
        text-transform: uppercase; color: {t['acento']};
      }}
      .corp-hero-title {{
        margin-top: 0.35rem; font-size: 1.35rem; font-weight: 650;
        line-height: 1.25; letter-spacing: -0.02em; color: {t['texto']};
      }}
      .corp-hero-text {{
        margin-top: 0.35rem; max-width: 48rem; font-size: 0.86rem;
        line-height: 1.5; color: {t['texto_suave']};
      }}
      .corp-feature {{
        height: 100%; padding: 0.95rem 1rem;
        border: 1px solid {t['borda']}; border-radius: calc({t['raio']} * 1.2);
        background-color: {t['painel']};
        box-shadow: 0 4px 14px rgba(15, 35, 65, 0.05);
        transition: transform 160ms ease, box-shadow 160ms ease, border-color 160ms ease;
      }}
      .corp-feature:hover {{
        transform: translateY(-2px);
        border-color: {t['acento']};
        box-shadow: {t['sombra']};
      }}
      .corp-feature-kicker {{
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.12em;
        color: {t['acento']};
      }}
      .corp-feature-title {{
        margin-top: 0.25rem; font-size: 0.95rem; font-weight: 650;
        color: {t['texto']};
      }}
      .corp-feature-text {{
        margin-top: 0.2rem; font-size: 0.78rem; line-height: 1.45;
        color: {t['texto_suave']};
      }}
      .corp-footer {{
        margin-top: 0.85rem; text-align: center; font-size: 0.7rem;
        color: {t['texto_suave']};
      }}
      [data-testid="stSidebar"], [data-testid="stSidebarContent"],
      [data-testid="stSidebarNav"] {{
        background-color: {t['secundario']} !important;
        color: {t['texto']} !important;
      }}
      h1, h2, h3, h4, h5, h6, [data-testid="stMarkdownContainer"],
      [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
      [role="radiogroup"] label, [data-testid="stRadio"] label {{
        color: {t['texto']} !important;
      }}
      [data-testid="stCaptionContainer"], .st-caption,
      [data-testid="stWidgetLabel"] [data-testid="stCaptionContainer"] {{
        color: {t['texto_suave']} !important;
      }}
      a {{ color: {t['acento']} !important; }}
      [data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
        font-size: 0.85rem; font-weight: 500;
      }}
      [data-testid="stButton"] button[kind="primary"],
      [data-testid="stFormSubmitButton"] button[kind="primary"] {{
        background-color: {t['acento']} !important;
        color: #FFFFFF !important;
        border-color: {t['acento']} !important;
      }}
      [data-testid="stChatInputTextArea"],
      [data-testid="stChatInput"] textarea, [data-testid="stTextInput"] input,
      [data-testid="stSelectbox"] div[data-baseweb="select"] > div,
      input, textarea {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border-color: {t['borda']} !important;
      }}
      [data-testid="stChatInputTextArea"] {{
        caret-color: {t['acento']} !important;
      }}
      [data-testid="stChatInput"] > div {{
        background-color: {t['painel']} !important;
        border-color: {t['borda']} !important;
        border-radius: {t['raio']} !important;
      }}
      [data-testid="stChatInput"] > div:focus-within {{
        border-color: {t['acento']} !important;
        box-shadow: 0 0 0 1px {t['acento']} !important;
      }}
      .stVerticalBlock.st-key-chat_area {{
        height: calc(100vh - 560px) !important;
        min-height: 240px;
        overflow-y: auto !important;
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
        padding: 0.35rem 0.5rem !important;
        background-color: {t['fundo']} !important;
      }}
      .st-key-chat_area::-webkit-scrollbar {{
        width: 8px;
      }}
      .st-key-chat_area::-webkit-scrollbar-thumb {{
        background-color: {t['borda']};
        border-radius: 999px;
      }}
      [data-testid="stBottom"] {{
        background-color: {t['fundo']} !important;
        border-top: 1px solid {t['borda']} !important;
      }}
      [data-testid="stBottom"] > div {{
        background-color: {t['fundo']} !important;
      }}
      [data-testid="stBottomBlockContainer"] {{
        padding-top: 0.65rem !important;
        padding-bottom: 0.65rem !important;
      }}
      [data-testid="stMain"]:has([data-testid="stTabs"] [role="tab"]:nth-child(2)[aria-selected="true"]) [data-testid="stBottom"],
      [data-testid="stMain"]:has([data-testid="stTabs"] [role="tab"]:nth-child(3)[aria-selected="true"]) [data-testid="stBottom"] {{
        display: none !important;
      }}
      [data-testid="stChatInputTextArea"]::placeholder,
      [data-testid="stTextInput"] input::placeholder,
      input::placeholder, textarea::placeholder {{
        color: {t['texto_suave']} !important;
        opacity: 1 !important;
      }}
      [data-testid="stSelectbox"] [role="group"] {{
        background-color: {t['painel']} !important;
        border-color: {t['borda']} !important;
        border-radius: {t['raio']} !important;
      }}
      [data-testid="stSelectbox"] input {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border-color: {t['borda']} !important;
        border-radius: {t['raio']} !important;
      }}
      [role="listbox"],
      [role="listbox"] > div,
      div:has(> [role="listbox"]) {{
        background-color: {t['painel']} !important;
        border-color: {t['borda']} !important;
      }}
      [role="listbox"] [role="option"] {{
        color: {t['texto']} !important;
      }}
      [role="listbox"] [role="option"][aria-selected="true"] {{
        background-color: {t['secundario']} !important;
      }}
      [data-testid="stChatInputSubmitButton"] {{
        background-color: {t['acento']} !important;
        color: #FFFFFF !important;
        border-color: {t['acento']} !important;
        border-radius: {t['raio']} !important;
      }}
      [data-testid="stChatInputSubmitButton"]:disabled {{
        background-color: {t['borda']} !important;
        color: {t['texto_suave']} !important;
        border-color: {t['borda']} !important;
      }}
      [data-testid="stChatMessage"] [data-testid="stChatMessageContent"] {{
        background-color: {t['chat_assistente']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
        padding: 0.5rem 0.8rem !important;
      }}
      [data-testid="stChatMessageContent"][aria-label="Chat message from user"] {{
        background-color: {t['chat_usuario']} !important;
        border-left: 3px solid {t['acento']} !important;
      }}
      [data-testid="stChatMessageContent"][aria-label="Chat message from assistant"] {{
        border-left: 3px solid {t['acento']} !important;
      }}
      [data-testid="stChatMessage"] > div[aria-hidden="true"] {{
        display: grid !important;
        place-items: center !important;
        flex: 0 0 2rem !important;
        width: 2rem !important;
        height: 2rem !important;
        border-radius: 50% !important;
        background-color: {t['acento']} !important;
        color: #FFFFFF !important;
        font-size: 0.95rem !important;
      }}
      [data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"])
        > div[aria-hidden="true"] {{
        background-color: {t['secundario']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
      }}
      [data-testid="stChatMessage"]:last-child {{
        animation: mensagemEntrada 260ms ease-out both;
      }}
      @keyframes mensagemEntrada {{
        from {{ opacity: 0; transform: translateY(8px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      [data-testid="stChatMessage"] [data-testid="stCaptionContainer"] {{
        font-size: 0.68rem !important;
        color: {t['texto_suave']} !important;
      }}
      [data-testid="stMetric"], [data-testid="stExpander"],
      [data-testid="stAlert"], [data-testid="stContainer"] {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
      }}
      [data-testid="stMetricLabel"] {{ color: {t['texto_suave']} !important; }}
      [data-testid="stMetricValue"] {{ color: {t['texto']} !important; }}
      [data-testid="stDataFrame"] {{ border: 1px solid {t['borda']} !important; border-radius: {t['raio']}; }}
      /* Alertas (st.info/success/warning/error) são desenhados pelo Streamlit
         por dentro; o CSS precisa alcançar os elementos internos também. */
      [data-testid="stAlert"] [data-testid="stAlertContainer"],
      [data-testid="stAlert"] [data-testid="stAlertContentInfo"],
      [data-testid="stAlert"] [data-testid="stAlertContentSuccess"],
      [data-testid="stAlert"] [data-testid="stAlertContentWarning"],
      [data-testid="stAlert"] [data-testid="stAlertContentError"] {{
        background-color: {t['secundario']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
      }}
      [data-testid="stAlert"] [data-testid="stAlertContentInfo"],
      [data-testid="stAlert"] [data-testid="stAlertContentSuccess"],
      [data-testid="stAlert"] [data-testid="stAlertContentWarning"],
      [data-testid="stAlert"] [data-testid="stAlertContentError"],
      [data-testid="stAlert"] [data-testid="stMarkdownContainer"],
      [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p {{
        color: {t['texto']} !important;
      }}
      [data-testid="stAlert"] svg {{
        color: {t['acento']} !important;
        fill: {t['acento']} !important;
      }}
      /* Tabelas estáticas (st.table) usam DOM, então obedecem ao tema do app.
         O canvas do st.dataframe, por outro lado, é desenhado pelo tema nativo. */
      [data-testid="stTable"] {{
        border: 1px solid {t['borda']} !important;
        border-radius: {t['raio']} !important;
        overflow: hidden;
      }}
      [data-testid="stTable"] table {{
        border-collapse: collapse; width: 100%;
      }}
      [data-testid="stTable"] th,
      [data-testid="stTable"] td {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border-bottom: 1px solid {t['borda']} !important;
        border-right: 1px solid {t['borda']} !important;
      }}
      [data-testid="stTable"] th {{
        background-color: {t['secundario']} !important;
        color: {t['texto_suave']} !important;
        font-weight: 600;
      }}
      [data-testid="stElementToolbarButtonContainer"] {{
        background-color: {t['painel']} !important;
      }}
      [data-testid="stBaseButton-elementToolbar"],
      [data-testid="stElementToolbarButtonIcon"] {{
        color: {t['texto_suave']} !important;
      }}
      [data-testid="stTabs"] [role="tab"] {{ color: {t['texto_suave']} !important; }}
      [data-testid="stTabs"] [aria-selected="true"] {{
        color: {t['acento']} !important;
        border-color: {t['acento']} !important;
      }}
      [data-testid="stTabs"] [role="tablist"] {{
        gap: 0.3rem; padding: 0.28rem; width: fit-content;
        background-color: {t['secundario']};
        border: 1px solid {t['borda']};
        border-radius: 999px;
      }}
      [data-testid="stTabs"] .react-aria-SelectionIndicator {{
        display: none !important;
      }}
      [data-testid="stTabs"] [data-testid="stTab"] {{
        border-radius: 999px; padding: 0.35rem 1.05rem;
        font-weight: 600; border: none !important;
      }}
      [data-testid="stTabs"] [aria-selected="true"] {{
        background-color: {t['painel']} !important;
        color: {t['acento']} !important;
        box-shadow: 0 2px 8px rgba(15, 35, 65, 0.10);
      }}
      [data-testid="stSidebar"] {{
        border-right: 1px solid {t['borda']} !important;
      }}
      [data-testid="stButton"] button {{
        transition: transform 140ms ease, box-shadow 140ms ease, border-color 140ms ease;
        white-space: normal !important;
        height: auto !important;
        min-height: 2.5rem;
      }}
      [data-testid="stButton"] button p {{
        white-space: normal !important;
        line-height: 1.3;
        text-align: center;
      }}
      [data-testid="stButton"] button:hover {{
        border-color: {t['acento']} !important;
        color: {t['acento']} !important;
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(15, 35, 65, 0.10);
      }}
      [data-testid="stButton"] button[kind="primary"]:hover {{
        color: #FFFFFF !important;
        filter: brightness(1.06);
      }}
      [data-testid="stMetric"] {{
        border-left: 3px solid {t['acento']} !important;
        box-shadow: 0 4px 14px rgba(15, 35, 65, 0.05);
      }}
      .st-key-chat_area {{
        box-shadow: inset 0 1px 0 {t['borda']}, {t['sombra']} !important;
      }}
      /* Upload de CSV: o componente nativo mantém cores claras e precisa
         acompanhar o tema escolhido. */
      [data-testid="stFileUploaderDropzone"] {{
        background-color: {t['painel']} !important;
        border: 1px dashed {t['borda']} !important;
      }}
      [data-testid="stFileUploaderDropzone"] * {{ color: {t['texto']} !important; }}
      [data-testid="stFileUploaderDropzone"] small {{ color: {t['texto_suave']} !important; }}
      [data-testid="stFileChip"] {{
        background-color: {t['secundario']} !important;
        border: 1px solid {t['borda']} !important;
        color: {t['texto']} !important;
      }}
      [data-testid="stFileChip"] > div:first-child {{
        background-color: {t['painel']} !important;
        color: {t['acento']} !important;
      }}
      [data-testid="stFileChip"] div,
      [data-testid="stFileChip"] small {{ color: {t['texto']} !important; }}
      [data-testid="stFileChip"] [data-testid="stFileChipName"] {{
        color: {t['texto']} !important; font-weight: 600;
      }}
      [data-testid="stFileUploader"] [data-testid="stBaseButton-secondary"] {{
        background-color: {t['painel']} !important;
        color: {t['texto']} !important;
        border: 1px solid {t['borda']} !important;
      }}
      [data-testid="stFileUploader"] [data-testid="stBaseButton-minimal"] {{
        background-color: transparent !important;
        color: {t['texto_suave']} !important;
      }}
      .st-key-tema_claro button {{
        background-color: #F7F8FA !important;
        color: #2F2D2B !important;
        border: 1px solid #D7DCE3 !important;
      }}
      .st-key-tema_escuro button {{
        background-color: #141414 !important;
        color: #F5F5F5 !important;
        border: 1px solid #2A2A2A !important;
      }}
      .st-key-tema_claro button:hover,
      .st-key-tema_escuro button:hover {{
        filter: brightness(1.08);
        transform: translateY(-1px);
      }}
      hr {{ border-color: {t['borda']} !important; }}
    </style>
    """

SUGESTOES = [
    "Como evoluiu a receita por mês e região?",
    "Compare a receita por ano",
    "Quais regiões tiveram a maior receita?",
    "Mostre uma tabela com a receita por canal",
    "Qual a participação de cada região?",
    "Crie um dashboard de receita por região e canal",
]

def renderir_bloco(
    bloco: dict,
    profundidade: int = 0,
    tema: dict | None = None,
    chave: str | None = None,
) -> None:
    """Desenha um bloco da resposta (tabela, gráfico, insight ou dashboard).

    ``chave`` precisa ser única por elemento: gráficos idênticos no histórico
    geram o mesmo ID interno e causam StreamlitDuplicateElementId.
    """
    tipo = bloco.get("type")
    titulo = bloco.get("title", "")

    if tipo == "table":
        if titulo:
            st.markdown(f"**{titulo}**")
        tabela = pd.DataFrame(bloco.get("rows") or [], columns=bloco.get("columns") or [])
        st.table(tabela, width="stretch", hide_index=True)
    elif tipo == "chart":
        figura = criar_figura(bloco, tema=tema)
        if figura is not None:
            st.plotly_chart(
                figura,
                width="stretch",
                key=chave or f"grafico_{id(bloco)}",
            )
    elif tipo == "insight":
        if titulo:
            st.markdown(f"**{titulo}**")
        st.info(bloco.get("text", ""))
    elif tipo == "dashboard" and profundidade == 0:
        with st.container(border=True):
            if titulo:
                st.subheader(titulo)
            kpis = bloco.get("kpis") or []
            if kpis:
                colunas_kpi = st.columns(min(len(kpis), 4))
                for coluna, kpi in zip(colunas_kpi, kpis[:4]):
                    with coluna:
                        st.metric(
                            label=kpi.get("label", ""),
                            value=kpi.get("value", ""),
                            delta=kpi.get("delta"),
                        )
            for indice, filho in enumerate(bloco.get("blocks", [])):
                renderir_bloco(
                    filho,
                    profundidade + 1,
                    tema=tema,
                    chave=f"{chave}_painel_{indice}" if chave else None,
                )


AVATARES = {"user": "👤", "assistant": "📊"}


def hora_atual() -> str:
    """Horário curto exibido abaixo de cada mensagem."""
    return datetime.now().strftime("%H:%M")


def stream_texto(texto: str, pausa: float = 0.012):
    """Entrega o texto em pedaços para simular a digitação do chat."""
    for pedaco in re.findall(r"\S+\s*", texto or ""):
        yield pedaco
        time.sleep(pausa)


# ---------------------------------------------------------------------------
# Barra lateral: fonte de dados e provedor
# ---------------------------------------------------------------------------
st.sidebar.markdown(
    '<div class="corp-side-brand">'
    '<span class="corp-mark">IM</span>'
    '<div><div class="corp-side-name">Assistente IM</div>'
    '<div class="corp-side-plan">Análise comercial</div></div>'
    '</div>',
    unsafe_allow_html=True,
)
st.sidebar.markdown(
    '<div class="corp-side-label">Fonte de dados</div>', unsafe_allow_html=True
)
origem = st.sidebar.selectbox(
    "Fonte de dados",
    ["Fonte testes", "Upload de CSV"],
    label_visibility="collapsed",
    help="Escolha de onde vêm os dados usados para responder.",
)

df = None
descricao_origem = origem
tabelas_upload: dict[str, pd.DataFrame] = {}

if origem == "Fonte testes":
    df = fontes.demo_dataframe()
    st.sidebar.caption(
        "Modelo estrela: `fato_vendas` + 4 dimensões. "
        "A leitura usa a visão `vw_vendas_analise`."
    )
else:
    arquivos = st.sidebar.file_uploader(
        "Envie um ou mais CSVs",
        type=["csv"],
        accept_multiple_files=True,
        key="arquivos_csv",
        help="Envie a tabela fato e as dimensões; depois monte as ligações na aba Modelo.",
    )
    if arquivos:
        for arquivo in arquivos:
            try:
                tabelas_upload[arquivo.name] = fontes.ler_arquivo(arquivo)
            except Exception as erro:
                st.sidebar.error(f"Falha ao ler {arquivo.name}: {erro}")
        st.session_state["tabelas_upload"] = tabelas_upload
        if tabelas_upload:
            primeiro = next(iter(tabelas_upload))
            df = tabelas_upload[primeiro]
            descricao_origem = f"CSV: {primeiro}"
        if len(tabelas_upload) > 1:
            st.sidebar.caption(
                f"{len(tabelas_upload)} tabelas carregadas. Monte as ligações na aba **Modelo**."
            )
    else:
        st.session_state.pop("tabelas_upload", None)
        for chave in ("modelo_df", "modelo_assinatura", "modelo_descricao", "avisos_modelo"):
            st.session_state.pop(chave, None)
        st.sidebar.info("Envie um ou mais CSVs ou use a fonte testes.")

st.sidebar.divider()
st.sidebar.markdown(
    '<div class="corp-side-label">Assistente</div>', unsafe_allow_html=True
)


def ao_mudar_modo() -> None:
    """Ao sair do modo API, remove a chave da memória da sessão."""
    if st.session_state.get("modo") != "Com IA (API)":
        st.session_state.pop("api_key", None)
        st.session_state.pop("dica_provedor", None)


modo = st.sidebar.selectbox(
    "Modo",
    ["Teste (sem API)", "Com IA (API)"],
    key="modo",
    label_visibility="collapsed",
    help="O modo teste analisa os dados com regras locais e não precisa de chave.",
    on_change=ao_mudar_modo,
)

provedor = ProvedorTeste()
nome_provedor = "Nenhum (motor local)"
modelo_usado = "—"
base_usada = "—"
chave = ""
chave_ok = False
api_ativa = False
modelo_em_uso = "Motor local (regras)"

if modo == "Com IA (API)":
    if st.session_state.get("provedor") not in PROVEDORES and st.session_state.get(
        "provedor"
    ) != SELECAO_VAZIA:
        st.session_state["provedor"] = SELECAO_VAZIA
    st.session_state.setdefault("provedor", SELECAO_VAZIA)
    st.session_state.setdefault("base_url", "")
    st.session_state.setdefault("modelo", "")

    def ao_mudar_provedor() -> None:
        """Preenche Base URL e Modelo com os padrões do provedor escolhido."""
        base, modelo_padrao = config_do_provedor(st.session_state["provedor"])
        st.session_state["base_url"] = base
        st.session_state["modelo"] = modelo_padrao
        st.session_state.pop("dica_provedor", None)

    def ao_mudar_chave() -> None:
        """Usa o prefixo só como atalho: alta confiança pré-seleciona o provedor."""
        nome, confianca = detectar_provedor(st.session_state.get("api_key", ""))
        if nome and confianca == "alta":
            # Se o provedor já é o mesmo, preserva edições manuais de Base URL/modelo.
            if st.session_state.get("provedor") != nome:
                st.session_state["provedor"] = nome
                base, modelo_padrao = config_do_provedor(nome)
                st.session_state["base_url"] = base
                st.session_state["modelo"] = modelo_padrao
            st.session_state.pop("dica_provedor", None)
        elif nome:
            st.session_state["dica_provedor"] = nome
        else:
            st.session_state.pop("dica_provedor", None)

    def esquecer_chave() -> None:
        """Apaga a chave da memória da sessão."""
        st.session_state["api_key"] = ""
        st.session_state.pop("dica_provedor", None)

    st.sidebar.selectbox(
        "Provedor",
        [SELECAO_VAZIA, *PROVEDORES],
        key="provedor",
        on_change=ao_mudar_provedor,
        help=(
            "Escolha o provedor ou use Personalizado para qualquer endpoint "
            "compatível com OpenAI."
        ),
    )
    st.sidebar.text_input(
        "Base URL",
        key="base_url",
        placeholder="https://api.exemplo.com/v1",
        help="O app chama {Base URL}/chat/completions.",
    )
    st.sidebar.text_input(
        "Modelo",
        key="modelo",
        placeholder="nome-do-modelo",
        help="Identificador do modelo aceito pelo provedor.",
    )
    chave = st.sidebar.text_input(
        "Chave de API",
        type="password",
        key="api_key",
        on_change=ao_mudar_chave,
        help=(
            "A chave fica apenas na memória desta sessão. Não é gravada em disco, "
            "no navegador nem nos logs."
        ),
    )
    chave = (chave or "").strip()

    dica = st.session_state.get("dica_provedor")
    if dica and st.session_state["provedor"] != dica:
        st.sidebar.caption(
            f"O formato da chave também é usado por **{dica}** e outros gateways. "
            "Confirme o provedor e use **Testar conexão**."
        )
    elif chave and st.session_state["provedor"] == SELECAO_VAZIA:
        st.sidebar.caption(
            "Chave não reconhecida. Escolha o provedor ou use **Personalizado**."
        )

    st.sidebar.caption(
        "🔒 A chave não é armazenada: fica só na memória desta sessão e some ao "
        "recarregar a página."
    )

    base_url = st.session_state["base_url"].strip()
    modelo = st.session_state["modelo"].strip()
    selecionado = st.session_state["provedor"]
    configurado = selecionado != SELECAO_VAZIA and bool(base_url) and bool(modelo)

    col_teste, col_esquecer = st.sidebar.columns(2)
    with col_teste:
        testar = st.button(
            "Testar conexão",
            width="stretch",
            disabled=not (chave and configurado),
        )
    with col_esquecer:
        st.button(
            "Esquecer chave",
            width="stretch",
            disabled=not chave,
            on_click=esquecer_chave,
        )

    if testar:
        with st.sidebar:
            with st.spinner("Testando conexão..."):
                try:
                    modelos = listar_modelos(base_url, chave)
                except ErroProvedor as erro:
                    st.error(str(erro))
                else:
                    if modelos:
                        st.success(
                            f"Conexão OK — {len(modelos)} modelo(s) disponível(is)."
                        )
                        amostra = ", ".join(modelos[:8])
                        if len(modelos) > 8:
                            amostra += ", ..."
                        st.caption(amostra)
                    else:
                        st.success("Conexão OK (o provedor não listou modelos).")

    modelo_usado = modelo or "—"
    base_usada = base_url or "—"
    chave_ok = bool(chave)
    api_ativa = bool(chave) and configurado

    if api_ativa:
        provedor = ProvedorOpenAI(chave, modelo, base_url)
        nome_provedor = selecionado
        modelo_em_uso = f"{selecionado} · {modelo}"
    else:
        nome_provedor = (
            selecionado if selecionado != SELECAO_VAZIA else "Nenhum (motor local)"
        )
        modelo_em_uso = "Motor local (regras)"
        if not chave:
            st.sidebar.warning("Sem chave de API: usando o motor local.")
        elif not configurado:
            st.sidebar.warning(
                "Escolha o provedor e preencha Base URL e Modelo para usar a API."
            )

if st.sidebar.button("Limpar conversa", width="stretch"):
    st.session_state.mensagens = []
    st.rerun()

# ---------------------------------------------------------------------------
# Aparência (superior direita) e cabeçalho
# ---------------------------------------------------------------------------
tema_salvo = st.session_state.get("tema_escolhido")
if tema_salvo in ("Dark", "Noturno"):
    st.session_state["tema_escolhido"] = "Escuro"
elif tema_salvo in ("Padrão (branco)", None) or tema_salvo not in TEMAS:
    st.session_state["tema_escolhido"] = "Claro"
tema = st.session_state.get("tema_escolhido", "Claro")
if tema not in TEMAS:
    tema = "Claro"
    st.session_state["tema_escolhido"] = tema

# ---------------------------------------------------------------------------
# Cabeçalho e abas principais
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="corp-header">'
    '<div class="corp-header-main">'
    '<div class="corp-brand">'
    '<span class="corp-mark">IM</span>'
    '<div><div class="corp-eyebrow">Inteligência de mercado</div>'
    '<div class="corp-title">Assistente de Análise Comercial</div>'
    '<div class="corp-subtitle">Transforme dados em decisões: pergunte em português e receba gráficos, KPIs e dashboards.</div>'
    '</div>'
    '</div>'
    '<div class="corp-pill-row">'
    '<span class="corp-pill">Dados conectados</span>'
    '<span class="corp-pill">Dashboards automáticos</span>'
    '<span class="corp-pill">IA opcional</span>'
    '</div>'
    '</div>'
    f'<div class="corp-status"><span class="corp-status-dot"></span>'
    f'{"API ativa" if api_ativa else "Análise local"}</div>'
    '</div>',
    unsafe_allow_html=True,
)

_, col_tema_baixo = st.columns([4, 2])
with col_tema_baixo:
    st.markdown(
        '<div class="corp-side-label" style="text-align:right;">Aparência</div>',
        unsafe_allow_html=True,
    )
    col_claro, col_escuro = st.columns(2)
    with col_claro:
        if st.button(
            "Claro ✓" if tema == "Claro" else "Claro",
            key="tema_claro",
            width="stretch",
            help="Tema claro",
        ):
            st.session_state["tema_escolhido"] = "Claro"
            st.rerun()
    with col_escuro:
        if st.button(
            "Escuro ✓" if tema == "Escuro" else "Escuro",
            key="tema_escuro",
            width="stretch",
            help="Tema escuro",
        ):
            st.session_state["tema_escolhido"] = "Escuro"
            st.rerun()

st.markdown(css_tema(tema), unsafe_allow_html=True)
tema_atual = TEMAS[tema]

aba_chat, aba_dados, aba_modelo = st.tabs(["Chat", "Dados", "Modelo"])

assinatura_modelo = None

# A aba Modelo é renderizada antes do chat para que o DataFrame unificado já
# esteja disponível quando a pergunta for processada nesta mesma rerun.
with aba_modelo:
    st.subheader("Modelo de dados")
    if origem != "Upload de CSV" or not tabelas_upload:
        st.info("Envie um ou mais CSVs na barra lateral para montar o modelo.")
    elif len(tabelas_upload) < 2:
        st.info(
            "Envie pelo menos 2 CSVs: uma tabela fato (ex.: vendas) e dimensões "
            "(ex.: produtos, vendedores, lojas e regiões)."
        )
    else:
        st.caption(
            "Escolha a tabela fato e, para cada dimensão, as colunas que ligam as tabelas."
        )
        st.table(
            pd.DataFrame(
                [
                    {"tabela": nome, "linhas": len(tabela), "colunas": len(tabela.columns)}
                    for nome, tabela in tabelas_upload.items()
                ]
            ),
            width="stretch",
            hide_index=True,
        )

        nomes_tabelas = list(tabelas_upload)
        fato_nome = st.selectbox("Tabela fato", nomes_tabelas, key="modelo_fato")
        fato_df = tabelas_upload[fato_nome]
        especificacoes: list[dict] = []

        for indice, nome in enumerate(n for n in nomes_tabelas if n != fato_nome):
            dimensao = tabelas_upload[nome]
            with st.expander(f"Dimensão: {nome}", expanded=indice < 2):
                usar = st.checkbox("Usar no modelo", value=True, key=f"modelo_usar_{indice}")
                if not usar:
                    continue
                col_fato, col_dim = st.columns(2)
                colunas_fato = list(fato_df.columns)
                colunas_dim = list(dimensao.columns)
                sugerida_fato, sugerida_dim = modelador.sugerir_chave(colunas_fato, colunas_dim)
                with col_fato:
                    chave_fato = st.selectbox(
                        "Chave na fato",
                        colunas_fato,
                        index=(
                            colunas_fato.index(sugerida_fato)
                            if sugerida_fato in colunas_fato else 0
                        ),
                        key=f"modelo_chave_fato_{indice}",
                    )
                with col_dim:
                    chave_dim = st.selectbox(
                        "Chave na dimensão",
                        colunas_dim,
                        index=(
                            colunas_dim.index(sugerida_dim)
                            if sugerida_dim in colunas_dim else 0
                        ),
                        key=f"modelo_chave_dim_{indice}",
                    )
                tipo = st.selectbox(
                    "Tipo de junção", ["left", "inner"], key=f"modelo_tipo_{indice}"
                )
                especificacoes.append(
                    {
                        "nome": nome,
                        "tabela": dimensao,
                        "chave_fato": chave_fato,
                        "chave_dim": chave_dim,
                        "tipo": tipo,
                    }
                )

        assinatura_modelo = json.dumps(
            {
                "fato": fato_nome,
                "dimensoes": [
                    {
                        "nome": item["nome"],
                        "chave_fato": item["chave_fato"],
                        "chave_dim": item["chave_dim"],
                        "tipo": item["tipo"],
                    }
                    for item in especificacoes
                ],
            },
            sort_keys=True,
            ensure_ascii=False,
        )

        col_aplicar, col_remover = st.columns([3, 1])
        with col_aplicar:
            if st.button("Aplicar modelo", type="primary", width="stretch"):
                try:
                    unificado, avisos = modelador.unir_tabelas(fato_df, especificacoes)
                    st.session_state["modelo_df"] = unificado
                    st.session_state["modelo_assinatura"] = assinatura_modelo
                    st.session_state["modelo_descricao"] = (
                        f"Modelo: {fato_nome} + {len(especificacoes)} dimensões"
                    )
                    st.session_state["avisos_modelo"] = avisos
                    st.session_state.mensagens = []
                    st.success(
                        f"Modelo aplicado: {len(unificado):,} linhas e "
                        f"{len(unificado.columns)} colunas. O chat já usa este modelo."
                    )
                except ValueError as erro:
                    st.error(str(erro))
        with col_remover:
            if st.button("Remover", width="stretch"):
                for chave in (
                    "modelo_df", "modelo_assinatura", "modelo_descricao", "avisos_modelo"
                ):
                    st.session_state.pop(chave, None)
                st.session_state.mensagens = []
                st.rerun()

        if (
            st.session_state.get("modelo_df") is not None
            and st.session_state.get("modelo_assinatura") == assinatura_modelo
        ):
            st.success(st.session_state.get("modelo_descricao", "Modelo ativo."))
            st.table(
                st.session_state["modelo_df"].head(20), width="stretch", hide_index=True
            )
            for aviso in st.session_state.get("avisos_modelo", []):
                st.warning(aviso)
        elif st.session_state.get("modelo_df") is not None:
            st.warning("A configuração mudou. Clique em **Aplicar modelo** para atualizar.")

if (
    origem == "Upload de CSV"
    and st.session_state.get("modelo_df") is not None
    and assinatura_modelo is not None
    and st.session_state.get("modelo_assinatura") == assinatura_modelo
):
    df = st.session_state["modelo_df"].copy()
    descricao_origem = st.session_state.get("modelo_descricao", "Modelo")
elif origem != "Upload de CSV":
    for chave in ("modelo_df", "modelo_assinatura", "modelo_descricao", "avisos_modelo"):
        st.session_state.pop(chave, None)

with aba_chat:
    if "mensagens" not in st.session_state:
        st.session_state.mensagens = []

    st.caption(f"Modelo em uso: **{modelo_em_uso}**")

    with st.bottom:
        pergunta = st.chat_input("Ex.: Como evoluiu a receita por região?")

    pergunta_pendente = pergunta or st.session_state.get("pergunta_sugerida")

    if not st.session_state.mensagens and not pergunta_pendente:
        st.markdown(
            '<div class="corp-side-label">Comece por uma pergunta</div>',
            unsafe_allow_html=True,
        )
        colunas = st.columns(3)
        for indice, sugestao in enumerate(SUGESTOES):
            if colunas[indice % 3].button(sugestao, width="stretch"):
                st.session_state.pergunta_sugerida = sugestao
                st.rerun()

        st.markdown(
            '<div class="corp-hero">'
            '<div class="corp-hero-kicker">Do dado à decisão</div>'
            '<div class="corp-hero-title">Pergunte e receba sua análise pronta.</div>'
            '<div class="corp-hero-text">Use a fonte testes ou envie um CSV, faça perguntas e gere '
            'gráficos, KPIs e dashboards em segundos.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        colunas_features = st.columns(3)
        recursos = [
            ("01", "Conecte", "Fonte testes pronta ou upload de CSV."),
            ("02", "Pergunte", "Filtros por período, região e canal em linguagem natural."),
            ("03", "Visualize", "Gráficos, tabelas e dashboards prontos para apresentar."),
        ]
        for coluna, (numero, titulo, texto) in zip(colunas_features, recursos):
            with coluna:
                st.markdown(
                    f'<div class="corp-feature">'
                    f'<div class="corp-feature-kicker">{numero}</div>'
                    f'<div class="corp-feature-title">{titulo}</div>'
                    f'<div class="corp-feature-text">{texto}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    sugerida = st.session_state.pop("pergunta_sugerida", None)
    pergunta = pergunta or sugerida

    if st.session_state.mensagens or pergunta:
        area_chat = st.container(
            height=420, key="chat_area", autoscroll=True, border=True
        )
        with area_chat:
            for indice_mensagem, mensagem in enumerate(st.session_state.mensagens):
                with st.chat_message(
                    mensagem["role"], avatar=AVATARES.get(mensagem["role"])
                ):
                    st.markdown(mensagem["content"])
                    for indice_bloco, bloco in enumerate(mensagem.get("blocks", [])):
                        renderir_bloco(
                            bloco,
                            tema=tema_atual,
                            chave=f"historico_{indice_mensagem}_{indice_bloco}",
                        )
                    if mensagem.get("hora"):
                        st.caption(mensagem["hora"])

            if pergunta:
                hora = hora_atual()
                st.session_state.mensagens.append(
                    {"role": "user", "content": pergunta, "hora": hora}
                )
                with st.chat_message("user", avatar=AVATARES["user"]):
                    st.markdown(pergunta)
                    st.caption(hora)

                with st.chat_message("assistant", avatar=AVATARES["assistant"]):
                    with st.spinner("Pensando na resposta..."):
                        df_filtrado, filtros = aplicar_filtros(pergunta, df)
                        contexto = Contexto(
                            pergunta=pergunta,
                            df=df_filtrado,
                            fonte=descricao_origem,
                            filtros=filtros,
                        )
                        try:
                            resposta = provedor.responder(contexto)
                        except Exception as erro:
                            # Se a IA falhar, o usuário ainda recebe o painel montado localmente.
                            resposta = ProvedorTeste().responder(contexto)
                            resposta["answer"] = (
                                f"> ⚠️ Não foi possível usar **{nome_provedor}**: {erro}\n\n"
                                "Gerei a resposta abaixo com o motor local, sem API.\n\n"
                                + resposta["answer"]
                            )

                    answer = resposta.get("answer", "")
                    blocos = resposta.get("blocks", [])
                    st.write_stream(stream_texto(answer))
                    for indice_bloco, bloco in enumerate(blocos):
                        renderir_bloco(
                            bloco,
                            tema=tema_atual,
                            chave=f"resposta_{len(st.session_state.mensagens)}_{indice_bloco}",
                        )
                    st.caption(hora)

                st.session_state.mensagens.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "blocks": blocos,
                        "hora": hora,
                    }
                )

    st.markdown(
        '<div class="corp-footer">Análise local • IA opcional • Sua chave não é armazenada</div>',
        unsafe_allow_html=True,
    )

with aba_dados:
    st.subheader("Modelo em uso")
    st.markdown(
        f'<span class="corp-badge">{"API ativa" if api_ativa else "Motor local"}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(
        "| Item | Valor |\n| --- | --- |\n"
        f"| Modo | {modo} |\n"
        f"| Provedor selecionado | {nome_provedor} |\n"
        f"| Modelo selecionado | `{modelo_usado}` |\n"
        f"| Base URL | `{base_usada}` |\n"
        f"| Chave de API | {'em memória' if chave_ok else 'não informada'} |\n"
        f"| **Em uso agora** | **{modelo_em_uso}** |"
    )
    if modo == "Com IA (API)" and not api_ativa:
        if not chave_ok:
            st.warning("Sem chave, o app responde com o motor de regras local.")
        else:
            st.warning(
                "Escolha o provedor e preencha Base URL e Modelo para usar a API."
            )
    elif modo == "Teste (sem API)":
        st.caption(
            "O modo teste não chama nenhum modelo externo: as respostas vêm das "
            "regras em `src/analyst.py`."
        )

    st.divider()
    st.subheader("Dados carregados")
    st.caption(f"Fonte selecionada: **{descricao_origem}**")

    if origem == "Fonte testes":
        with st.expander("Modelo estrela (governança)"):
            st.caption(
                "Fato + dimensões no banco `data/mercado_estrela.db`. "
                "O app lê a visão `vw_vendas_analise`, que já faz os JOINs."
            )
            st.table(
                pd.DataFrame(fontes.modelo_estrela()),
                width="stretch",
                hide_index=True,
            )

    if df is not None and not df.empty:
        colunas_resumo = st.columns(3)
        colunas_resumo[0].metric("Linhas", f"{len(df):,}".replace(",", "."))
        colunas_resumo[1].metric("Colunas", len(df.columns))
        colunas_resumo[2].metric("Células vazias", int(df.isna().sum().sum()))

        with st.expander("Tabela de dados", expanded=True):
            st.dataframe(df, width="stretch", hide_index=True)
        with st.expander("Esquema das colunas"):
            st.code(fontes.descrever_schema(df), language="text")
        with st.expander("Estatísticas descritivas"):
            st.table(df.describe(include="all").T, width="stretch")
    else:
        st.info(
            "Nenhuma tabela carregada. Na fonte testes, o app usa o dataset de "
            "testes (`data/mercado_exemplo.csv`) para responder."
        )
