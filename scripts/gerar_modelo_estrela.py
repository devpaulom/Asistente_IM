"""Gera o banco SQLite em star schema usado pela Fonte testes.

Tabelas criadas:
- fato_vendas (medidas + chaves)
- dim_tempo, dim_regiao, dim_canal, dim_produto (atributos de governança)

A visão vw_vendas_analise já faz os JOINs e devolve uma tabela plana para o
motor de análise, sem duplicar medidas.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ORIGEM = RAIZ / "data" / "mercado_exemplo.csv"
SAIDA = RAIZ / "data" / "mercado_estrela.db"
VISAO = "vw_vendas_analise"

REGIOES = {
    "Norte": (1, "AM"),
    "Nordeste": (2, "BA"),
    "Centro-Oeste": (3, "GO"),
    "Sudeste": (4, "SP"),
    "Sul": (5, "PR"),
}
CANAIS = {
    "Online": (1, "Digital"),
    "Loja física": (2, "Físico"),
    "Distribuidores": (3, "Indireto"),
}
# produto -> (id, categoria, linha)
PRODUTOS = {
    "Básico": (1, "Entrada", "Acesso"),
    "Premium": (2, "Core", "Crescimento"),
    "Enterprise": (3, "Corporativo", "Estrategico"),
}


def main() -> None:
    with ORIGEM.open("r", encoding="utf-8-sig", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))

    if SAIDA.exists():
        SAIDA.unlink()

    conexao = sqlite3.connect(SAIDA)
    try:
        conexao.executescript(
            f"""
            CREATE TABLE dim_tempo (
                mes TEXT PRIMARY KEY,
                ano TEXT NOT NULL,
                trimestre TEXT NOT NULL,
                mes_num INTEGER NOT NULL
            );
            CREATE TABLE dim_regiao (
                regiao_id INTEGER PRIMARY KEY,
                regiao TEXT NOT NULL,
                uf TEXT NOT NULL,
                pais TEXT NOT NULL
            );
            CREATE TABLE dim_canal (
                canal_id INTEGER PRIMARY KEY,
                canal TEXT NOT NULL,
                tipo_canal TEXT NOT NULL
            );
            CREATE TABLE dim_produto (
                produto_id INTEGER PRIMARY KEY,
                produto TEXT NOT NULL,
                categoria TEXT NOT NULL,
                linha TEXT NOT NULL
            );
            CREATE TABLE fato_vendas (
                mes TEXT NOT NULL,
                regiao_id INTEGER NOT NULL,
                canal_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                receita_milhoes REAL NOT NULL,
                unidades_vendidas INTEGER NOT NULL,
                ticket_medio REAL NOT NULL,
                clientes_ativos INTEGER NOT NULL,
                participacao_pct REAL NOT NULL,
                PRIMARY KEY (mes, regiao_id, canal_id, produto_id),
                FOREIGN KEY (mes) REFERENCES dim_tempo(mes),
                FOREIGN KEY (regiao_id) REFERENCES dim_regiao(regiao_id),
                FOREIGN KEY (canal_id) REFERENCES dim_canal(canal_id),
                FOREIGN KEY (produto_id) REFERENCES dim_produto(produto_id)
            );
            CREATE VIEW {VISAO} AS
            SELECT
                CAST(f.mes AS TEXT) AS mes,
                CAST(t.ano AS TEXT) AS ano,
                CAST(t.trimestre AS TEXT) AS trimestre,
                t.mes_num,
                r.regiao_id,
                CAST(r.regiao AS TEXT) AS regiao,
                r.uf,
                r.pais,
                c.canal_id,
                CAST(c.canal AS TEXT) AS canal,
                c.tipo_canal,
                p.produto_id,
                CAST(p.produto AS TEXT) AS produto,
                p.categoria,
                p.linha,
                f.receita_milhoes,
                f.unidades_vendidas,
                f.ticket_medio,
                f.clientes_ativos,
                f.participacao_pct
            FROM fato_vendas f
            JOIN dim_tempo t ON t.mes = f.mes
            JOIN dim_regiao r ON r.regiao_id = f.regiao_id
            JOIN dim_canal c ON c.canal_id = f.canal_id
            JOIN dim_produto p ON p.produto_id = f.produto_id;
            """
        )

        meses = sorted({linha["mes"] for linha in linhas})
        conexao.executemany(
            "INSERT INTO dim_tempo VALUES (?, ?, ?, ?)",
            [
                (
                    mes,
                    mes[:4],
                    f"{mes[:4]}-T{(int(mes[5:]) - 1) // 3 + 1}",
                    int(mes[5:]),
                )
                for mes in meses
            ],
        )
        conexao.executemany(
            "INSERT INTO dim_regiao VALUES (?, ?, ?, ?)",
            [(i, nome, uf, "Brasil") for nome, (i, uf) in REGIOES.items()],
        )
        conexao.executemany(
            "INSERT INTO dim_canal VALUES (?, ?, ?)",
            [(i, nome, tipo) for nome, (i, tipo) in CANAIS.items()],
        )
        conexao.executemany(
            "INSERT INTO dim_produto VALUES (?, ?, ?, ?)",
            [(i, nome, categoria, linha) for nome, (i, categoria, linha) in PRODUTOS.items()],
        )

        conexao.executemany(
            """
            INSERT INTO fato_vendas (
                mes, regiao_id, canal_id, produto_id,
                receita_milhoes, unidades_vendidas, ticket_medio,
                clientes_ativos, participacao_pct
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    linha["mes"],
                    REGIOES[linha["regiao"]][0],
                    CANAIS[linha["canal"]][0],
                    PRODUTOS[linha["produto"]][0],
                    float(linha["receita_milhoes"]),
                    int(linha["unidades_vendidas"]),
                    float(linha["ticket_medio"]),
                    int(linha["clientes_ativos"]),
                    float(linha["participacao_pct"]),
                )
                for linha in linhas
            ],
        )
        conexao.commit()

        contagens = {
            tabela: conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
            for tabela in (
                "fato_vendas", "dim_tempo", "dim_regiao", "dim_canal", "dim_produto"
            )
        }
    finally:
        conexao.close()

    print(f"Gerado: {SAIDA}")
    print(f"Visão analítica: {VISAO}")
    print("Linhas por tabela:", contagens)


if __name__ == "__main__":
    main()
