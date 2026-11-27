"""Assistente de Inteligência de Mercado — interface Streamlit."""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src import data_sources as fontes
from src.analyst import aplicar_filtros
from src.charts import criar_figura
from src.llm import Contexto, ProvedorOpenAI, ProvedorTeste

load_dotenv()


def ler_chave(nome: str) -> str:
    """Lê uma chave do .env local ou dos secrets do Streamlit Cloud."""
    valor = os.getenv(nome)
    if valor:
        return valor
    try:
        return str(st.secrets.get(nome, "") or "")
    except Exception:
        return ""


@st.cache_resource(show_spinner=False)
def engine_sql(url: str):
    """Mantém a conexão SQL viva entre as reruns do Streamlit."""
    return fontes.criar_engine_sql(url)


@st.cache_data(show_spinner=False, ttl=300)
def tabelas_de_sql(url: str) -> list[str]:
    return fontes.listar_tabelas_sql(engine_sql(url))


@st.cache_data(show_spinner=False, ttl=300)
def dados_tabela_sql(url: str, tabela: str, limite: int):
    return fontes.ler_tabela_sql(engine_sql(url), tabela, limite)


@st.cache_data(show_spinner=False, ttl=300)
def dados_consulta_sql(url: str, consulta: str, limite: int):
    return fontes.executar_sql(engine_sql(url), consulta, limite)


st.set_page_config(
    page_title="Assistente de Inteligência de Mercado",
    page_icon="📊",
    layout="wide",
)

TEMAS = {
    "Padrão (branco)": {
        "escuro": False,
        "fundo": "#FFFFFF",
        "painel": "#FFFFFF",
        "secundario": "#F7F8FA",
        "texto": "#2F2D2B",
        "texto_suave": "#6B7280",
        "acento": "#1565C0",
        "borda": "#E3E6EA",
        "chat_usuario": "#EAF2FB",
        "chat_assistente": "#FFFFFF",
        "raio": "0.6rem",
        "cores_grafico": [
            "#1565C0", "#42A5F5", "#0D47A1", "#64B5F6", "#1976D2",
            "#90CAF9", "#1E88E5", "#BBDEFB",
        ],
    },
    "Dark": {
        "escuro": True,
        "fundo": "#000000",
        "painel": "#141414",
        "secundario": "#0A0A0A",
        "texto": "#F5F5F5",
        "texto_suave": "#A3A3A3",
        "acento": "#3B82F6",
        "borda": "#2A2A2A",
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
      .block-container {{ padding-top: 1.6rem !important; padding-bottom: 3rem !important; }}
      h1, h2, h3 {{ font-weight: 600 !important; letter-spacing: -0.02em !important; }}
      [data-testid="stMarkdownContainer"] p {{ line-height: 1.55; font-size: 0.94rem; }}
      .corp-brand {{ display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1.2rem; }}
      .corp-mark {{
        display: grid; place-items: center;
        width: 2.4rem; height: 2.4rem;
        background-color: {t['acento']}; color: #FFFFFF;
        border-radius: {t['raio']};
        font-size: 0.82rem; font-weight: 700; letter-spacing: 0.04em;
      }}
      .corp-eyebrow {{
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.14em;
        text-transform: uppercase; color: {t['texto_suave']};
      }}
      .corp-title {{
        font-size: 1.4rem; font-weight: 650; line-height: 1.2;
        letter-spacing: -0.02em; color: {t['texto']};
      }}
      .corp-subtitle {{
        margin-top: 0.25rem; font-size: 0.85rem;
        color: {t['texto_suave']}; line-height: 1.4;
      }}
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
      [data-testid="stChatInputTextArea"]::placeholder,
      [data-testid="stTextInput"] input::placeholder,
      input::placeholder, textarea::placeholder {{
        color: {t['texto_suave']} !important;
        opacity: 1 !important;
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
      [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"])
        [data-testid="stChatMessageContent"] {{
        background-color: {t['chat_usuario']} !important;
        border-left: 3px solid {t['borda']} !important;
      }}
      [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"])
        [data-testid="stChatMessageContent"] {{
        border-left: 3px solid {t['acento']} !important;
      }}
      [data-testid="stChatMessageAvatarUser"] {{
        background-color: {t['acento']} !important;
      }}
      [data-testid="stChatMessageAvatarAssistant"] {{
        background-color: {t['secundario']} !important;
        border: 1px solid {t['borda']} !important;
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
      [data-testid="stTabs"] [role="tab"] {{ color: {t['texto_suave']} !important; }}
      [data-testid="stTabs"] [aria-selected="true"] {{
        color: {t['acento']} !important;
        border-color: {t['acento']} !important;
      }}
      hr {{ border-color: {t['borda']} !important; }}
    </style>
    """

SUGESTOES = [
    "Como evoluiu a receita por mês e região?",
    "Quais regiões tiveram a maior receita?",
    "Mostre uma tabela com a receita por canal",
    "Qual a participação de cada região?",
    "Crie um dashboard de receita por região e canal",
]

# (base URL, modelo sugerido, variável de ambiente da chave)
PROVEDORES = {
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini", "OPENAI_API_KEY"),
    "Google Gemini (grátis)": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-3.8-flash",
        "GEMINI_API_KEY",
    ),
    "Groq (grátis)": (
        "https://api.groq.com/openai/v1",
        "openai/gpt-oss-20b",
        "GROQ_API_KEY",
    ),
    "OpenRouter (modelos :free)": (
        "https://openrouter.ai/api/v1",
        "openrouter/free",
        "OPENROUTER_API_KEY",
    ),
    "Cerebras (grátis)": (
        "https://api.cerebras.ai/v1",
        "gpt-oss-120b",
        "CEREBRAS_API_KEY",
    ),
    "Ollama (local, grátis)": (
        "http://localhost:11434/v1",
        "llama3.2",
        "OLLAMA_API_KEY",
    ),
    "Personalizado": ("https://api.openai.com/v1", "gpt-4o-mini", "OPENAI_API_KEY"),
}

# Prefixos típicos de cada provedor; a chave nunca é exibida na interface.
PADROES_CHAVE = (
    ("OpenRouter (modelos :free)", ("sk-or-",)),
    ("Groq (grátis)", ("gsk_",)),
    ("Cerebras (grátis)", ("csk-", "csk_")),
    ("Google Gemini (grátis)", ("aiza",)),
    ("OpenAI", ("sk-",)),
    ("Ollama (local, grátis)", ("ollama",)),
)


def detectar_provedor(chave: str) -> str | None:
    """Infere o provedor a partir do formato da chave informada."""
    valor = (chave or "").strip().casefold()
    for nome, prefixos in PADROES_CHAVE:
        if any(valor.startswith(prefixo) for prefixo in prefixos):
            return nome
    return None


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
        st.dataframe(tabela, width="stretch", hide_index=True)
    elif tipo == "chart":
        figura = criar_figura(bloco, tema=tema)
        if figura is not None:
            st.plotly_chart(
                figura,
                width="stretch",
                key=chave or f"grafico_{id(bloco)}",
            )
    elif tipo == "insight":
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


# ---------------------------------------------------------------------------
# Barra lateral: fonte de dados e provedor
# ---------------------------------------------------------------------------
st.sidebar.markdown("### Configurações")
st.sidebar.markdown(
    '<div class="corp-side-label">Fonte de dados</div>', unsafe_allow_html=True
)
origem = st.sidebar.radio(
    "Fonte de dados",
    [
        "Demo (integrada)",
        "Upload de arquivo",
        "Banco SQLite",
        "Banco de dados (SQL)",
        "Pesquisa na web",
    ],
    label_visibility="collapsed",
    help="Escolha de onde vêm os dados usados para responder.",
)

df = None
descricao_origem = origem

if origem == "Demo (integrada)":
    df = fontes.demo_dataframe()
elif origem == "Upload de arquivo":
    arquivo = st.sidebar.file_uploader(
        "Envie um CSV ou Excel", type=["csv", "xlsx", "xls"], key="arquivo_dados"
    )
    if arquivo is not None:
        try:
            df = fontes.ler_arquivo(arquivo)
        except Exception as erro:
            st.sidebar.error(f"Falha ao ler o arquivo: {erro}")
    else:
        st.sidebar.info("Envie um arquivo ou use a fonte Demo.")
elif origem == "Banco SQLite":
    banco = st.sidebar.file_uploader(
        "Envie um arquivo .db / .sqlite", type=["db", "sqlite", "sqlite3"], key="arquivo_db"
    )
    if banco is not None:
        try:
            conexao = fontes.conectar_sqlite(banco)
            tabelas = fontes.listar_tabelas(conexao)
            if tabelas:
                tabela = st.sidebar.selectbox("Tabela", tabelas)
                df = fontes.ler_tabela(conexao, tabela)
                descricao_origem = f"SQLite: {tabela}"
            else:
                st.sidebar.warning("Nenhuma tabela encontrada no banco.")
        except Exception as erro:
            st.sidebar.error(f"Falha ao ler o banco: {erro}")
elif origem == "Banco de dados (SQL)":
    url_env = ler_chave("DATABASE_URL")
    usar_env = st.sidebar.checkbox(
        "Usar DATABASE_URL do .env / secrets",
        value=bool(url_env),
        key="usar_database_url",
        help="Evita digitar a URL — e a senha — na interface.",
    )
    url_sql = url_env if usar_env else st.sidebar.text_input(
        "URL de conexão",
        type="password",
        key="url_sql",
        help="Ex.: postgresql://usuario:senha@host:5432/banco ou mysql+pymysql://...",
    )
    if usar_env and not url_sql:
        st.sidebar.warning("DATABASE_URL não está definida no .env nem nos secrets.")
    if url_sql:
        try:
            with st.sidebar.spinner("Conectando ao banco..."):
                tabelas_sql = tabelas_de_sql(url_sql)
            limite_sql = st.sidebar.number_input(
                "Limite de linhas",
                min_value=100,
                max_value=50000,
                value=5000,
                step=500,
                key="limite_sql",
            )
            usar_consulta = st.sidebar.toggle(
                "Consulta SQL personalizada", key="usar_consulta_sql"
            )
            if usar_consulta:
                consulta_sql = st.sidebar.text_area(
                    "SQL (somente SELECT/WITH)",
                    value="SELECT * FROM sua_tabela",
                    height=90,
                    key="consulta_sql",
                )
                df = dados_consulta_sql(url_sql, consulta_sql, limite_sql)
                descricao_origem = "Consulta SQL"
            elif tabelas_sql:
                tabela_sql = st.sidebar.selectbox("Tabela", tabelas_sql, key="tabela_sql")
                df = dados_tabela_sql(url_sql, tabela_sql, limite_sql)
                descricao_origem = f"SQL: {tabela_sql}"
            else:
                st.sidebar.warning("Nenhuma tabela encontrada nesta conexão.")
        except Exception as erro:
            st.sidebar.error(f"Falha ao conectar: {erro}")
else:
    st.sidebar.info(
        "A pergunta será usada como termo de busca. Sem dados tabulares, "
        "a resposta traz os trechos encontrados."
    )

st.sidebar.divider()
st.sidebar.markdown(
    '<div class="corp-side-label">Assistente</div>', unsafe_allow_html=True
)
modo = st.sidebar.radio(
    "Modo",
    ["Teste (sem API)", "Com IA (API)"],
    label_visibility="collapsed",
    help="O modo teste analisa os dados com regras locais e não precisa de chave.",
)
provedor = ProvedorTeste()
nome_provedor = provedor.nome
modelo_usado = "motor local (sem modelo externo)"
base_usada = "—"
chave_ok = False
modelo_em_uso = "Motor local (regras)"

if modo == "Com IA (API)":
    chave_atual = st.session_state.get("api_key", "")
    if not chave_atual and not st.session_state.get("chave_auto_tentada"):
        for _, (_, _, variavel) in PROVEDORES.items():
            valor_env = ler_chave(variavel)
            if valor_env:
                st.session_state["api_key"] = valor_env
                chave_atual = valor_env
                break
        st.session_state["chave_auto_tentada"] = True

    detectado = detectar_provedor(chave_atual)
    nome_provedor = detectado or "Personalizado"
    base_padrao, modelo_padrao, _ = PROVEDORES[nome_provedor]
    st.session_state["base_url"] = base_padrao
    st.session_state["modelo"] = modelo_padrao

    chave = st.sidebar.text_input(
        "Chave de API",
        type="password",
        key="api_key",
        help="Cole somente a chave. Provedor, modelo e Base URL são detectados automaticamente.",
    )

    if detectado:
        st.sidebar.caption(f"Provedor detectado: **{detectado}**")
    elif chave:
        st.sidebar.caption(
            "Chave não reconhecida; usando uma configuração OpenAI-compatível padrão."
        )
    else:
        st.sidebar.caption("Cole a chave para detectar o provedor automaticamente.")

    modelo = st.session_state["modelo"]
    base_url = st.session_state["base_url"]
    modelo_usado = modelo
    base_usada = base_url
    chave_ok = bool(chave)

    if chave:
        provedor = ProvedorOpenAI(chave, modelo, base_url)
        modelo_em_uso = f"{nome_provedor} · {modelo}"
    else:
        modelo_em_uso = "Motor local (regras) — sem chave de API"
        st.sidebar.warning("Sem chave de API: usando o modo teste.")

if st.sidebar.button("Limpar conversa", width="stretch"):
    st.session_state.mensagens = []
    st.rerun()

# ---------------------------------------------------------------------------
# Cabeçalho, tema (no topo da página) e abas principais
# ---------------------------------------------------------------------------
if st.session_state.get("tema_escolhido") not in TEMAS:
    st.session_state["tema_escolhido"] = "Padrão (branco)"

col_brand, col_tema = st.columns([4, 1])
with col_brand:
    st.markdown(
        '<div class="corp-brand">'
        '<span class="corp-mark">IM</span>'
        '<div><div class="corp-eyebrow">Inteligência de mercado</div>'
        '<div class="corp-title">Assistente de Análise</div>'
        '<div class="corp-subtitle">Pergunte sobre seus dados e receba análise com gráficos.</div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )
with col_tema:
    st.markdown(
        '<div class="corp-side-label">Aparência</div>', unsafe_allow_html=True
    )
    tema = st.radio(
        "Tema",
        list(TEMAS),
        horizontal=True,
        key="tema_escolhido",
        label_visibility="collapsed",
        format_func=lambda nome: "Branco" if not TEMAS[nome]["escuro"] else "Dark",
        help="Escolha entre o tema branco padrão e o escuro corporativo. A preferência fica salva na sessão.",
    )

st.markdown(css_tema(tema), unsafe_allow_html=True)
tema_atual = TEMAS[tema]
st.divider()

aba_chat, aba_dados = st.tabs(["Chat", "Dados"])

with aba_chat:
    if "mensagens" not in st.session_state:
        st.session_state.mensagens = []

    col_info, col_acoes = st.columns([5, 1])
    with col_info:
        st.caption(f"Modelo em uso: **{modelo_em_uso}**")
    with col_acoes:
        if st.button(
            "Limpar",
            icon=":material/delete:",
            width="stretch",
            key="limpar_chat_topo",
            help="Limpar o histórico da conversa",
        ):
            st.session_state.mensagens = []
            st.rerun()

    st.markdown(
        '<div class="corp-side-label">Perguntas frequentes</div>',
        unsafe_allow_html=True,
    )
    colunas = st.columns(len(SUGESTOES))
    for coluna, sugestao in zip(colunas, SUGESTOES):
        if coluna.button(sugestao, width="stretch"):
            st.session_state.pergunta_sugerida = sugestao

    for indice_mensagem, mensagem in enumerate(st.session_state.mensagens):
        with st.chat_message(mensagem["role"]):
            st.markdown(mensagem["content"])
            for indice_bloco, bloco in enumerate(mensagem.get("blocks", [])):
                renderir_bloco(
                    bloco,
                    tema=tema_atual,
                    chave=f"historico_{indice_mensagem}_{indice_bloco}",
                )

    sugerida = st.session_state.pop("pergunta_sugerida", None)
    pergunta = st.chat_input("Ex.: Como evoluiu a receita por região?") or sugerida

    if pergunta:
        st.session_state.mensagens.append({"role": "user", "content": pergunta})
        with st.chat_message("user"):
            st.markdown(pergunta)

        with st.spinner("Analisando os dados..."):
            resultados_web = []
            if origem == "Pesquisa na web":
                resultados_web = fontes.buscar_web(pergunta)
            df_filtrado, filtros = aplicar_filtros(pergunta, df)
            contexto = Contexto(
                pergunta=pergunta,
                df=df_filtrado,
                web_results=resultados_web,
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
        with st.chat_message("assistant"):
            st.markdown(answer)
            for indice_bloco, bloco in enumerate(blocos):
                renderir_bloco(
                    bloco,
                    tema=tema_atual,
                    chave=f"resposta_{len(st.session_state.mensagens)}_{indice_bloco}",
                )

        st.session_state.mensagens.append(
            {"role": "assistant", "content": answer, "blocks": blocos}
        )

with aba_dados:
    st.subheader("Modelo em uso")
    st.markdown(
        f'<span class="corp-badge">{"API ativa" if chave_ok else "Motor local"}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(
        "| Item | Valor |\n| --- | --- |\n"
        f"| Modo | {modo} |\n"
        f"| Provedor selecionado | {nome_provedor} |\n"
        f"| Modelo selecionado | `{modelo_usado}` |\n"
        f"| Base URL | `{base_usada}` |\n"
        f"| Chave de API | {'configurada' if chave_ok else 'não informada'} |\n"
        f"| **Em uso agora** | **{modelo_em_uso}** |"
    )
    if not chave_ok and modo == "Com IA (API)":
        st.warning("Sem chave, o app responde com o motor de regras local.")
    elif modo == "Teste (sem API)":
        st.caption(
            "O modo teste não chama nenhum modelo externo: as respostas vêm das "
            "regras em `src/analyst.py`."
        )

    st.divider()
    st.subheader("Dados carregados")
    st.caption(f"Fonte selecionada: **{descricao_origem}**")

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
            st.dataframe(df.describe(include="all").T, width="stretch")
    else:
        st.info(
            "Nenhuma tabela carregada. No modo teste, o app usa o dataset de "
            "exemplo (`data/mercado_exemplo.csv`) para responder."
        )
