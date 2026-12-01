"""Bateria de testes como se fosse um analista de dados usando o app.

Executa perguntas reais, valida filtros, blocos, figuras e fontes de dados.
"""

from __future__ import annotations

import io
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.analyst import analisar, aplicar_filtros
from src.charts import criar_figura
from src.data_sources import (
    CAMINHO_ESTRELA,
    VISAO_ESTRELA,
    conectar_estrela,
    conectar_sqlite,
    criar_engine_sql,
    demo_dataframe,
    descrever_schema,
    executar_sql,
    ler_arquivo,
    ler_tabela,
    ler_tabela_sql,
    listar_tabelas,
    listar_tabelas_sql,
    modelo_estrela,
    validar_url_sql,
)
from src.llm import interpretar_resposta
from src.modelo import sugerir_chave, unir_tabelas
from src.providers import SELECAO_VAZIA, config_do_provedor, detectar_provedor

FALHAS: list[str] = []


def checar(condicao: bool, mensagem: str) -> None:
    if not condicao:
        FALHAS.append(mensagem)
        print(f"  [FALHA] {mensagem}")
    else:
        print(f"  [ok] {mensagem}")


def validar_blocos(blocos: list, pergunta: str) -> None:
    for indice, bloco in enumerate(blocos):
        tipo = bloco.get("type")
        checar(isinstance(bloco, dict) and tipo in {"table", "chart", "insight", "dashboard"},
               f"{pergunta[:42]}: bloco {indice} tem tipo válido ({tipo})")
        if tipo == "chart":
            checar(criar_figura(bloco) is not None, f"{pergunta[:42]}: gráfico {indice} gera figura")
        if tipo == "dashboard":
            checar(len(bloco.get("kpis") or []) <= 4, f"{pergunta[:42]}: dashboard com até 4 KPIs")
            checar(len(bloco.get("blocks") or []) <= 6, f"{pergunta[:42]}: dashboard com painéis razoáveis")
            validar_blocos(bloco.get("blocks") or [], pergunta)


def main() -> None:
    df = demo_dataframe()
    print(f"BASE: {len(df)} linhas, {len(df.columns)} colunas, "
          f"{df['mes'].nunique()} meses ({df['mes'].min()} a {df['mes'].max()})")
    checar(len(df) == 1620, "fonte testes tem 1.620 linhas")
    checar(df["mes"].nunique() == 36, "fonte testes tem 36 meses")
    checar(not pd.api.types.is_numeric_dtype(df["ano"]), "ano é texto (não vira métrica)")

    print("\n=== 1. Perguntas de analista ===")
    perguntas = [
        "Compare a receita por ano",
        "Como evoluiu a receita por mês e região?",
        "Quais regiões tiveram a maior receita?",
        "Mostre uma tabela com a receita por canal",
        "Qual a participação de cada região?",
        "Quais produtos tiveram maior receita em 2025?",
        "Mostre a receita dos últimos 12 meses para o Sudeste",
        "Qual a média de ticket médio por produto?",
        "Qual foi o máximo de receita por região?",
        "Qual o menor faturamento por canal?",
        "Crie um dashboard de receita por região e canal",
        "Visão geral de vendas por produto",
        "Quantos clientes ativos tivemos por região?",
        "evolução da receita em janeiro",
        "receita de março de 2024 no Norte",
    ]
    for pergunta in perguntas:
        try:
            resposta = analisar(pergunta, df)
        except Exception as erro:  # noqa: BLE001
            checar(False, f"{pergunta}: exceção {erro!r}")
            continue
        checar(bool(resposta.get("answer", "").strip()), f"{pergunta}: resposta não vazia")
        validar_blocos(resposta.get("blocks", []), pergunta)

    print("\n=== 2. Filtros ===")
    casos = [
        ("receita em 2025", 540, "ano 2025"),
        ("receita em 2025 no Sudeste e canal Online", 36, "regiao = Sudeste"),
        ("receita nos últimos 12 meses", 540, "últimos 12 períodos"),
        ("receita em março de 2024 no Norte", 9, "mês 03"),
    ]
    for pergunta, esperado, trecho in casos:
        filtrado, descricoes = aplicar_filtros(pergunta, df)
        checar(len(filtrado) == esperado,
               f"{pergunta}: {len(filtrado)} linhas (esperado {esperado})")
        checar(any(trecho in d for d in descricoes),
               f"{pergunta}: descrição '{trecho}' presente ({descricoes})")

    print("\n=== 3. Resultados conhecidos ===")
    r = analisar("Compare a receita por ano", df)
    graph = next(b for b in r["blocks"] if b["type"] == "chart")
    checar(graph["x"] == "ano" and len(graph["data"]) == 3, "comparação por ano: 3 pontos")
    checar(graph["y"].startswith("Total de receita"), "comparação por ano: métrica correta")

    r = analisar("Como evoluiu a receita por mês e região?", df)
    graph = next(b for b in r["blocks"] if b["type"] == "chart")
    checar(graph.get("color") == "regiao", "evolução: cor por região")
    checar(len(graph["data"]) == 180, f"evolução: 36 meses × 5 regiões ({len(graph['data'])})")
    checar("Mostrando" not in r["answer"], "evolução: sem aviso de corte")

    r = analisar("Crie um dashboard de receita por região e canal", df)
    painel = next(b for b in r["blocks"] if b["type"] == "dashboard")
    checar("Dashboard de receita" in painel["title"],
           f"dashboard: métrica de receita, não chave ({painel['title']})")
    checar(all("id" not in kpi["label"].casefold() for kpi in painel["kpis"]),
           "dashboard: KPIs não usam chaves como medida")
    serie = next(b for b in painel["blocks"] if b["chart_type"] == "line")
    checar(len(serie["data"]) == 36, f"dashboard: série completa de 36 meses ({len(serie['data'])})")
    checar(any(b["type"] == "insight" for b in painel["blocks"]), "dashboard: painel de insights")

    r = analisar("Qual a participação de cada região?", df)
    checar("regiao_id" not in r["answer"],
           "participação: chave da dimensão não vira métrica")
    checar("Métrica: **receita_milhoes**" in r["answer"],
           "participação: usa receita como medida")

    r = analisar("Quantos clientes ativos tivemos por região?", df)
    checar("Métrica: **clientes_ativos**" in r["answer"],
           "clientes ativos continua sendo a métrica, não regiao_id")

    print("\n=== 4. Casos limite ===")
    for pergunta in ("receita em 2030", "receita na Antártica", "região Antártica"):
        try:
            r = analisar(pergunta, df)
            checar("Não encontrei registros" in r.get("answer", ""),
                   f"caso limite {pergunta!r}: avisa que não há registros")
        except Exception as erro:  # noqa: BLE001
            checar(False, f"caso limite {pergunta!r}: exceção {erro!r}")
    for pergunta in ("", "   "):
        try:
            r = analisar(pergunta, df)
            checar(bool(r.get("answer")), f"caso limite {pergunta!r}: resposta controlada")
        except Exception as erro:  # noqa: BLE001
            checar(False, f"caso limite {pergunta!r}: exceção {erro!r}")

    print("\n=== 5. Fontes de dados ===")
    csv_texto = "mes;regiao;receita\n2025-01;Sul;10,5\n2025-02;Sul;12,0\n"
    checar(len(ler_arquivo(_arquivo(csv_texto, "vendas.csv"))) == 2, "CSV com ; e vírgula decimal")
    with tempfile.TemporaryDirectory() as tmp:
        xlsx = Path(tmp) / "vendas.xlsx"
        pd.DataFrame({"mes": ["2025-01"], "receita": [10.5]}).to_excel(xlsx, index=False)
        arquivo_xlsx = _arquivo(xlsx.read_bytes(), "vendas.xlsx")
        checar(len(ler_arquivo(arquivo_xlsx)) == 1, "Excel .xlsx lido")

        banco = Path(tmp) / "teste.db"
        conexao = sqlite3.connect(banco)
        conexao.execute("CREATE TABLE vendas (mes TEXT, receita REAL)")
        conexao.executemany("INSERT INTO vendas VALUES (?, ?)", [("2025-01", 10.5), ("2025-02", 12.0)])
        conexao.commit()
        conexao.close()

        conn = conectar_sqlite(_arquivo(banco.read_bytes(), "teste.db"))
        checar("vendas" in listar_tabelas(conn), "SQLite: tabela listada")
        checar(len(ler_tabela(conn, "vendas")) == 2, "SQLite: tabela lida")
        conn.close()

        url = f"sqlite:///{banco.as_posix()}"
        engine = criar_engine_sql(validar_url_sql(url))
        checar("vendas" in listar_tabelas_sql(engine), "SQL URL: tabela listada")
        checar(len(ler_tabela_sql(engine, "vendas")) == 2, "SQL URL: tabela lida")
        checar(len(executar_sql(engine, "SELECT * FROM vendas WHERE receita > 11", 100)) == 1,
               "SQL: consulta personalizada")
        try:
            executar_sql(engine, "DELETE FROM vendas", 100)
            checar(False, "SQL: DELETE bloqueado")
        except ValueError:
            checar(True, "SQL: DELETE bloqueado")
        engine.dispose()

    for url_invalida in ("mssql://user@host/db", "http://localhost", ""):
        try:
            validar_url_sql(url_invalida)
            checar(False, f"URL inválida aceita: {url_invalida!r}")
        except ValueError:
            checar(True, f"URL inválida rejeitada: {url_invalida!r}")

    checar("receita" in descrever_schema(df), "schema descreve colunas")

    print("\n=== 6. Interpretação de respostas de IA ===")
    casos_ia = [
        ('{"answer":"Ok","blocks":[{"type":"insight","text":"- teste"}]}', "JSON puro"),
        ('```json\n{"answer":"Ok","blocks":[]}\n```', "JSON cercado"),
        ('<think>raciocínio</think>{"answer":"Ok","blocks":[]}', "JSON com think"),
        ("texto simples", "texto simples"),
        ('prefixo {"answer":"Ok","blocks":[{"type":"chart","chart_type":"bar","x":"a","y":"b","data":[{"a":"x","b":1}]}]} suffixo',
         "JSON dentro de texto"),
        ('{"blocks":"invalido"}', "blocks com tipo inválido"),
    ]
    for conteudo, nome in casos_ia:
        try:
            r = interpretar_resposta(conteudo)
            checar(isinstance(r, dict) and "answer" in r and isinstance(r["blocks"], list),
                   f"IA: {nome}")
        except Exception as erro:  # noqa: BLE001
            checar(False, f"IA: {nome}: exceção {erro!r}")

    print("\n=== 7. Modelo estrela (governança) ===")
    checar(CAMINHO_ESTRELA.exists(), "banco estrela existe")
    informacoes = {item["objeto"]: item for item in modelo_estrela()}
    checar(informacoes.get("fato_vendas", {}).get("linhas") == 1620,
           "fato_vendas tem 1.620 linhas")
    checar(informacoes.get(VISAO_ESTRELA, {}).get("linhas") == 1620,
           "visão analítica devolve 1.620 linhas")
    checar(all(informacoes.get(tabela, {}).get("linhas") for tabela in
               ("dim_tempo", "dim_regiao", "dim_canal", "dim_produto")),
           "dimensões populadas")

    conexao = conectar_estrela()
    try:
        conexao.execute("PRAGMA foreign_keys = ON")
        for tabela in ("dim_tempo", "dim_regiao", "dim_canal", "dim_produto", "fato_vendas"):
            checar(
                conexao.execute(f"PRAGMA foreign_key_check({tabela})").fetchone() is None,
                f"chaves estrangeiras íntegras em {tabela}",
            )
        checar(
            conexao.execute(
                "SELECT COUNT(*) FROM (SELECT mes, regiao_id, canal_id, produto_id "
                "FROM fato_vendas GROUP BY 1, 2, 3, 4 HAVING COUNT(*) > 1)"
            ).fetchone()[0] == 0,
            "granularidade da fato sem duplicatas",
        )
        checar(
            abs(conexao.execute("SELECT SUM(receita_milhoes) FROM fato_vendas").fetchone()[0]
                - float(df["receita_milhoes"].sum())) < 0.01,
            "total da fato confere com o CSV",
        )
    finally:
        conexao.close()

    da_visao = demo_dataframe()
    checar(len(da_visao) == 1620, "Fonte testes lê a visão estrela")
    checar("categoria" in da_visao.columns and "uf" in da_visao.columns,
           "visão traz atributos das dimensões")
    checar(not pd.api.types.is_numeric_dtype(da_visao["ano"]),
           "ano continua texto na visão")

    print("\n=== 8. Montagem de modelo (aba Modelo) ===")
    fato_teste = pd.DataFrame(
        {
            "mes": ["2026-01", "2026-01", "2026-02"],
            "produto_id": [1, 2, 1],
            "vendedor_id": [10, 20, 10],
            "loja_id": [100, 100, 200],
            "regiao_id": [1, 1, 2],
            "receita": [10.0, 20.0, 30.0],
        }
    )
    dim_produto = pd.DataFrame(
        {
            "produto_id": [1, 2],
            "produto": ["Básico", "Premium"],
            "categoria": ["Entrada", "Core"],
        }
    )
    dim_vendedor = pd.DataFrame(
        {"vendedor_id": [10, 20], "vendedor": ["Ana", "Bia"]}
    )
    dim_loja = pd.DataFrame(
        {"loja_id": [100, 200], "loja": ["Loja Centro", "Loja Norte"]}
    )
    dim_regiao = pd.DataFrame(
        {"regiao_id": [1, 2], "regiao": ["Sudeste", "Sul"], "uf": ["SP", "PR"]}
    )

    checar(
        sugerir_chave(list(fato_teste.columns), list(dim_produto.columns))
        == ("produto_id", "produto_id"),
        "sugestão de chave encontra nome igual",
    )
    checar(
        sugerir_chave(["id_produto"], ["produto"]) == ("id_produto", "produto"),
        "sugestão de chave liga id_produto a produto",
    )

    especificacoes = [
        {"nome": "produtos", "tabela": dim_produto, "chave_fato": "produto_id",
         "chave_dim": "produto_id", "tipo": "left"},
        {"nome": "vendedores", "tabela": dim_vendedor, "chave_fato": "vendedor_id",
         "chave_dim": "vendedor_id", "tipo": "left"},
        {"nome": "lojas", "tabela": dim_loja, "chave_fato": "loja_id",
         "chave_dim": "loja_id", "tipo": "left"},
        {"nome": "regiões", "tabela": dim_regiao, "chave_fato": "regiao_id",
         "chave_dim": "regiao_id", "tipo": "left"},
    ]
    unificado, avisos = unir_tabelas(fato_teste, especificacoes)
    checar(len(unificado) == 3, "junções mantêm as 3 linhas da fato")
    checar(
        {"produto", "categoria", "vendedor", "loja", "regiao", "uf"}.issubset(unificado.columns),
        "tabela unificada traz atributos das dimensões",
    )
    checar(not avisos, "junções limpas não geram avisos")
    resposta_modelo = analisar("receita por categoria", unificado)
    grafico_modelo = next(
        bloco for bloco in resposta_modelo["blocks"] if bloco["type"] == "chart"
    )
    categorias_grafico = {linha.get("categoria") for linha in grafico_modelo["data"]}
    checar(
        "Entrada" in resposta_modelo["answer"]
        and {"Entrada", "Core"}.issubset(categorias_grafico),
        "chat analisa a tabela unificada por categoria",
    )

    duplicada = pd.DataFrame(
        {"produto_id": [1, 1], "produto": ["Básico", "Outro"]}
    )
    try:
        unir_tabelas(
            fato_teste,
            [{"nome": "produtos", "tabela": duplicada, "chave_fato": "produto_id",
              "chave_dim": "produto_id", "tipo": "left"}],
        )
        checar(False, "chave duplicada na dimensão é rejeitada")
    except ValueError as erro:
        checar("duplicada" in str(erro), "chave duplicada na dimensão é rejeitada")

    try:
        unir_tabelas(
            fato_teste,
            [{"nome": "regiões", "tabela": dim_regiao, "chave_fato": "regiao_inexistente",
              "chave_dim": "regiao_id", "tipo": "left"}],
        )
        checar(False, "chave inexistente na fato é rejeitada")
    except ValueError:
        checar(True, "chave inexistente na fato é rejeitada")

    parcial, avisos_parciais = unir_tabelas(
        fato_teste,
        [{"nome": "regiões", "tabela": dim_regiao.iloc[:1], "chave_fato": "regiao_id",
          "chave_dim": "regiao_id", "tipo": "inner"}],
    )
    checar(len(parcial) == 2, "junção inner remove linhas sem correspondência")
    checar(bool(avisos_parciais), "junção inner avisa sobre linhas removidas")

    print("\n=== 9. Tabelas de teste da aba Modelo ===")
    pasta_teste = Path(__file__).resolve().parents[1] / "data" / "tabelas_teste"
    chaves_teste = {
        "calendario": "data",
        "produtos": "produto_id",
        "clientes": "cliente_id",
        "vendedores": "vendedor_id",
        "lojas": "loja_id",
        "regioes": "regiao_id",
    }
    if not (pasta_teste / "vendas.csv").exists():
        print("  [aviso] data/tabelas_teste ausente; rode scripts/gerar_tabelas_teste.py")
    else:
        vendas_teste = pd.read_csv(pasta_teste / "vendas.csv")
        dimensoes_teste = {
            nome: pd.read_csv(pasta_teste / f"{nome}.csv") for nome in chaves_teste
        }
        checar(len(vendas_teste) >= 50_000, "fato de teste tem mais de 50 mil itens")
        checar(
            vendas_teste["data"].min() == "2022-01-01"
            and vendas_teste["data"].max() == "2026-12-31",
            "fato de teste cobre 2022 a 2026",
        )
        checar(
            vendas_teste["data"].nunique() == 1_826,
            "fato de teste tem os 1.826 dias do período",
        )
        checar(
            all(
                dimensoes_teste[nome][chave].is_unique
                for nome, chave in chaves_teste.items()
            ),
            "chaves das dimensões de teste são únicas",
        )
        checar(
            len(dimensoes_teste["calendario"]) == 1_826
            and set(dimensoes_teste["calendario"]["data"])
            == set(vendas_teste["data"]),
            "calendário cobre todos os dias da fato",
        )
        checar(
            (dimensoes_teste["calendario"]["feriado"] == "Sim").sum() >= 50,
            "calendário marca os feriados nacionais",
        )
        bruto_teste = (
            vendas_teste["quantidade"] * vendas_teste["preco_unitario"]
        ).round(2)
        checar(
            (bruto_teste - vendas_teste["valor_bruto"]).abs().max() < 0.01
            and (
                vendas_teste["valor_bruto"]
                - vendas_teste["valor_desconto"]
                - vendas_teste["receita"]
            ).abs().max() < 0.01
            and (
                vendas_teste["receita"]
                - vendas_teste["custo_total"]
                - vendas_teste["lucro"]
            ).abs().max() < 0.01,
            "medidas da fato de teste são consistentes",
        )
        especificacoes_teste = [
            {
                "nome": nome,
                "tabela": dimensoes_teste[nome],
                "chave_fato": chave,
                "chave_dim": chave,
                "tipo": "left",
            }
            for nome, chave in chaves_teste.items()
        ]
        unificado_teste, avisos_teste = unir_tabelas(
            vendas_teste, especificacoes_teste
        )
        checar(
            len(unificado_teste) == len(vendas_teste),
            "modelo de teste mantém a granularidade da fato",
        )
        checar(not avisos_teste, "modelo de teste não gera avisos de junção")
        checar(
            abs(unificado_teste["receita"].sum() - vendas_teste["receita"].sum()) < 0.01,
            "modelo de teste preserva a receita total",
        )
        checar(
            {"ano", "mes", "trimestre", "dia_semana", "feriado"}.issubset(
                unificado_teste.columns
            ),
            "modelo de teste inclui o calendário",
        )
        resposta_mes = analisar("evolução da receita por mês", unificado_teste)
        grafico_mes = next(
            (bloco for bloco in resposta_mes["blocks"] if bloco["type"] == "chart"),
            None,
        )
        periodos_mes = (
            {linha.get("mes") for linha in grafico_mes["data"]}
            if grafico_mes
            else set()
        )
        checar(
            grafico_mes is not None
            and grafico_mes.get("chart_type") == "line"
            and len(periodos_mes) == 60,
            "evolução por mês usa a coluna mes do calendário",
        )
        resposta_teste = analisar("receita por categoria", unificado_teste)
        grafico_teste = next(
            (bloco for bloco in resposta_teste["blocks"] if bloco["type"] == "chart"),
            None,
        )
        checar(
            grafico_teste is not None
            and {linha.get("categoria") for linha in grafico_teste["data"]}.issubset(
                set(dimensoes_teste["produtos"]["categoria"])
            ),
            "chat analisa o modelo de teste por categoria",
        )

    print("\n=== 10. Provedores e proteção da chave ===")
    checar(
        config_do_provedor("Personalizado") == ("", ""),
        "Personalizado não herda a configuração da OpenAI",
    )
    checar(
        config_do_provedor(SELECAO_VAZIA) == ("", ""),
        "seleção vazia não tem Base URL nem modelo padrão",
    )
    checar(
        config_do_provedor("Big Pickle (OpenCode)")
        == ("https://opencode.ai/inference/openai/v1", "big-pickle"),
        "Big Pickle aponta para o endpoint e o modelo corretos",
    )

    casos_chave = (
        ("oc_sk_abc", "Big Pickle (OpenCode)", "alta"),
        ("sk-or-v1-abc", "OpenRouter (modelos :free)", "alta"),
        ("gsk_abc", "Groq (grátis)", "alta"),
        ("csk-abc", "Cerebras (grátis)", "alta"),
        ("csk_abc", "Cerebras (grátis)", "alta"),
        ("AIzaSyABC", "Google Gemini (grátis)", "alta"),
        ("sk-proj-abc", "OpenAI", "baixa"),
        ("", None, ""),
        ("chave-qualquer", None, ""),
        ("ollama", None, ""),
    )
    for chave, esperado, confianca in casos_chave:
        nome, grau = detectar_provedor(chave)
        rotulo = esperado or "nenhum"
        checar(
            nome == esperado and grau == confianca,
            f"detecção de chave '{chave[:12] or '(vazia)'}' -> {rotulo} ({confianca or 'sem padrão'})",
        )

    texto_app = (Path(__file__).resolve().parents[1] / "app.py").read_text(
        encoding="utf-8"
    )
    checar("st.secrets" not in texto_app, "app não lê chaves dos Secrets")
    checar("load_dotenv" not in texto_app, "app não lê chaves do .env")
    checar('type="password"' in texto_app, "campo da chave é mascarado")
    checar(
        'key="api_key"' in texto_app,
        "chave fica no estado da sessão (somente memória)",
    )

    print("\n=== RESULTADO ===")
    if FALHAS:
        print(f"{len(FALHAS)} falha(s):")
        for falha in FALHAS:
            print(f"- {falha}")
        raise SystemExit(1)
    print("Todos os testes passaram.")


def _arquivo(texto: str | bytes, nome: str):
    dados = texto.encode("utf-8-sig") if isinstance(texto, str) else texto
    arquivo = io.BytesIO(dados)
    arquivo.name = nome
    return arquivo


if __name__ == "__main__":
    main()
