"""Carregamento das fontes de dados: arquivos, SQLite, SQL remoto, web e demo."""

from __future__ import annotations

import io
import re
import sqlite3
import unicodedata
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
from sqlalchemy import create_engine, inspect, text

RAIZ = Path(__file__).resolve().parents[1]
CAMINHO_DEMO = RAIZ / "data" / "mercado_exemplo.csv"
CAMINHO_ESTRELA = RAIZ / "data" / "mercado_estrela.db"
VISAO_ESTRELA = "vw_vendas_analise"
CAMINHO_VENDAS = RAIZ / "data" / "vendas_exemplo.db"


def normalizar(texto: object) -> str:
    """Remove acentos e coloca em minúsculas para comparações simples."""
    return (
        unicodedata.normalize("NFKD", str(texto))
        .encode("ascii", "ignore")
        .decode("utf-8")
        .lower()
    )


def conectar_estrela(caminho: Path = CAMINHO_ESTRELA) -> sqlite3.Connection:
    """Abre o banco estrela da fonte testes em modo somente leitura."""
    if not caminho.exists():
        raise FileNotFoundError(
            f"Banco não encontrado em {caminho}. "
            "Gere com: python scripts/gerar_modelo_estrela.py"
        )
    return sqlite3.connect(
        f"{caminho.as_uri()}?mode=ro", uri=True, check_same_thread=False
    )


def modelo_estrela() -> list[dict]:
    """Lista tabelas e visões do modelo estrela, com a contagem de linhas."""
    if not CAMINHO_ESTRELA.exists():
        return []
    conexao = conectar_estrela()
    try:
        objetos = conexao.execute(
            "SELECT name, type FROM sqlite_master "
            "WHERE type IN ('table', 'view') ORDER BY type DESC, name"
        ).fetchall()
        resultado = []
        for nome, tipo in objetos:
            linhas = conexao.execute(f'SELECT COUNT(*) FROM "{nome}"').fetchone()[0]
            resultado.append({"objeto": nome, "tipo": tipo, "linhas": linhas})
        return resultado
    finally:
        conexao.close()


def demo_dataframe() -> pd.DataFrame:
    """Dataset da fonte testes, lido da visão do modelo estrela.

    A visão já traz os atributos das dimensões achatados, evitando que o
    motor de análise precise conhecer as chaves estrangeiras. Se o banco não
    existir, usa o CSV como fallback para não quebrar a execução.
    """
    if CAMINHO_ESTRELA.exists():
        try:
            conexao = conectar_estrela()
            try:
                df = pd.read_sql_query(
                    f'SELECT * FROM "{VISAO_ESTRELA}"', conexao
                )
            finally:
                conexao.close()
            # "ano" precisa ser texto: se vir número, o motor pode confundi-lo com métrica.
            for coluna in ("ano", "trimestre", "mes"):
                if coluna in df.columns:
                    df[coluna] = df[coluna].astype(str)
            return df
        except Exception:
            pass

    if CAMINHO_DEMO.exists():
        return pd.read_csv(CAMINHO_DEMO, dtype={"ano": str})
    return pd.DataFrame(
        {
            "mes": ["2025-01", "2025-02", "2025-03"],
            "regiao": ["Sudeste", "Nordeste", "Sul"],
            "receita_milhoes": [12.5, 9.8, 7.2],
        }
    )


def ler_arquivo(arquivo) -> pd.DataFrame:
    """Lê um upload de CSV ou Excel em um DataFrame."""
    nome = arquivo.name.lower()
    conteudo = arquivo.getvalue()

    if nome.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(conteudo))

    ultimo_erro: Exception | None = None
    for encoding in ("utf-8-sig", "latin-1"):
        for separador in (",", ";", "\t"):
            try:
                df = pd.read_csv(
                    io.BytesIO(conteudo), encoding=encoding, sep=separador
                )
                if len(df.columns) > 1:
                    return df
            except Exception as exc:  # tenta a próxima combinação
                ultimo_erro = exc
        try:
            return pd.read_csv(io.BytesIO(conteudo), encoding=encoding, sep=None, engine="python")
        except Exception as exc:
            ultimo_erro = exc

    raise ValueError(f"Não foi possível ler o arquivo: {ultimo_erro}")


def conectar_sqlite(arquivo) -> sqlite3.Connection:
    """Abre um arquivo .db enviado pelo usuário como conexão em memória."""
    dados = arquivo.getvalue()
    conexao = sqlite3.connect(":memory:", check_same_thread=False)
    try:
        conexao.deserialize(dados)  # disponível no Python 3.11+
        return conexao
    except (AttributeError, sqlite3.DatabaseError):
        conexao.close()
        caminho = Path("dados_upload.db")
        caminho.write_bytes(dados)
        return sqlite3.connect(str(caminho), check_same_thread=False)


def listar_tabelas(conexao: sqlite3.Connection) -> list[str]:
    linhas = conexao.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    return [linha[0] for linha in linhas]


def ler_tabela(conexao: sqlite3.Connection, tabela: str, limite: int = 5000) -> pd.DataFrame:
    """Lê até ``limite`` linhas de uma tabela, com o nome escapado com segurança."""
    nome_seguro = '"' + tabela.replace('"', '""') + '"'
    return pd.read_sql_query(
        f"SELECT * FROM {nome_seguro} LIMIT {int(limite)}", conexao
    )


def conectar_banco_vendas(caminho: Path = CAMINHO_VENDAS) -> sqlite3.Connection:
    """Abre o banco de exemplo do projeto em modo somente leitura."""
    if not caminho.exists():
        raise FileNotFoundError(
            f"Banco não encontrado em {caminho}. "
            "Gere com: python scripts/gerar_vendas_sqlite.py"
        )
    return sqlite3.connect(
        f"{caminho.as_uri()}?mode=ro", uri=True, check_same_thread=False
    )


def listar_tabelas_vendas(caminho: Path = CAMINHO_VENDAS) -> list[str]:
    """Lista as tabelas do banco de vendas, fechando a conexão ao final."""
    conexao = conectar_banco_vendas(caminho)
    try:
        return listar_tabelas(conexao)
    finally:
        conexao.close()


def ler_tabela_vendas(
    tabela: str, caminho: Path = CAMINHO_VENDAS, limite: int = 5000
) -> pd.DataFrame:
    """Lê uma tabela do banco de vendas, fechando a conexão ao final."""
    conexao = conectar_banco_vendas(caminho)
    try:
        return ler_tabela(conexao, tabela, limite)
    finally:
        conexao.close()


# ---------------------------------------------------------------------------
# Bancos SQL conectados por URL (PostgreSQL, MySQL, SQLite)
# ---------------------------------------------------------------------------

URL_SQL_PERMITIDA = ("postgresql", "postgres", "mysql", "sqlite")


def validar_url_sql(url: str) -> str:
    """Aceita apenas os dialetos cujos drivers estão no requirements.txt."""
    valor = (url or "").strip()
    if not valor.startswith(URL_SQL_PERMITIDA):
        raise ValueError(
            "Use uma URL postgresql://, mysql:// ou sqlite:// (com o driver instalado)."
        )
    return valor


def criar_engine_sql(url: str):
    """Cria um engine SQLAlchemy com verificação de conexão ativa."""
    return create_engine(validar_url_sql(url), pool_pre_ping=True, future=True)


def listar_tabelas_sql(engine) -> list[str]:
    """Lista as tabelas visíveis na conexão, em ordem alfabética."""
    return sorted(inspect(engine).get_table_names())


def ler_tabela_sql(engine, tabela: str, limite: int = 5000) -> pd.DataFrame:
    """Lê até ``limite`` linhas de uma tabela, escapando o nome com segurança."""
    if tabela not in listar_tabelas_sql(engine):
        raise ValueError(f"Tabela '{tabela}' não encontrada nesta conexão.")
    nome = engine.dialect.identifier_preparer.quote(tabela)
    consulta = text(f"SELECT * FROM {nome} LIMIT {int(limite)}")
    return pd.read_sql_query(consulta, engine)


def executar_sql(engine, consulta: str, limite: int = 5000) -> pd.DataFrame:
    """Executa uma consulta SELECT/WITH e limita o retorno para proteger a memória."""
    sql = (consulta or "").strip().rstrip(";")
    if not re.match(r"^(select|with)\b", sql, flags=re.IGNORECASE):
        raise ValueError("Por segurança, use apenas consultas SELECT ou WITH.")
    consulta_limitada = text(
        f"SELECT * FROM ({sql}) AS _consulta_limitada LIMIT {int(limite)}"
    )
    return pd.read_sql_query(consulta_limitada, engine)


def _buscar_wikipedia(termo: str, max_resultados: int) -> list[dict]:
    """Fallback público: busca na Wikipedia em português, sem chave de API."""
    resposta = requests.get(
        "https://pt.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": termo,
            "srlimit": max_resultados,
            "format": "json",
        },
        headers={"User-Agent": "AssistenteIM/1.0 (app local de inteligencia de mercado)"},
        timeout=20,
    )
    resposta.raise_for_status()
    itens = resposta.json().get("query", {}).get("search", [])
    return [
        {
            "titulo": item.get("title", ""),
            "resumo": re.sub(r"<[^>]+>", "", item.get("snippet", "")),
            "url": "https://pt.wikipedia.org/wiki/"
            + quote(item.get("title", "").replace(" ", "_")),
        }
        for item in itens
    ]


def buscar_web(termo: str, max_resultados: int = 5) -> list[dict]:
    """Busca rápida na web via DuckDuckGo, com fallback para Wikipedia."""
    try:
        from ddgs import DDGS

        with DDGS() as cliente:
            resultados = list(cliente.text(termo, max_results=max_resultados))
        if resultados:
            return [
                {
                    "titulo": item.get("title", ""),
                    "resumo": item.get("body", ""),
                    "url": item.get("href", ""),
                }
                for item in resultados
            ]
    except Exception:
        pass

    try:
        resultados = _buscar_wikipedia(termo, max_resultados)
        if resultados:
            return resultados
    except Exception:
        pass

    return [
        {
            "titulo": "Busca indisponível",
            "resumo": "Não foi possível consultar a web agora. Verifique a conexão com a internet.",
            "url": "",
        }
    ]


def descrever_schema(df: pd.DataFrame) -> str:
    """Descreve colunas, tipos e exemplos para incluir no contexto da IA."""
    if df is None or df.empty:
        return "(sem dados estruturados)"

    linhas = []
    for coluna in df.columns:
        tipo = str(df[coluna].dtype)
        exemplos = [
            str(valor)[:40]
            for valor in df[coluna].dropna().astype(str).unique()[:3]
        ]
        linhas.append(f"- {coluna} ({tipo}); exemplos: {', '.join(exemplos)}")
    return "\n".join(linhas)
