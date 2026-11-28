"""Gera o banco SQLite de exemplo em star schema para vendas no varejo.

Modelo: uma tabela fato (``fato_vendas``, grão = item de uma venda) ligada a
seis dimensões (tempo, cliente, produto, loja, vendedor e pagamento). Todas as
chaves estrangeiras saem da fato; não há relate entre dimensões (sem snowflake).
A tabela ``vendas_detalhadas`` é apenas uma visão materializada para facilitar
o consumo no app, não faz parte do modelo estrela.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SAIDA = Path(__file__).resolve().parents[1] / "data" / "vendas_exemplo.db"
SEMENTE = 42
INICIO = date(2025, 1, 1)
FIM = date(2026, 11, 30)
QTD_VENDAS = 1200

# nome, cidade, uf, regiao, canal, peso (participação nas vendas)
LOJAS = [
    ("Matriz Paulista", "São Paulo", "SP", "Sudeste", "Loja física", 1.5),
    ("Shopping Center 3", "São Paulo", "SP", "Sudeste", "Loja física", 1.2),
    ("Rio Barra", "Rio de Janeiro", "RJ", "Sudeste", "Loja física", 1.2),
    ("BH Savassi", "Belo Horizonte", "MG", "Sudeste", "Outlet", 0.6),
    ("Curitiba Centro", "Curitiba", "PR", "Sul", "Loja física", 1.0),
    ("Porto Alegre Iguatemi", "Porto Alegre", "RS", "Sul", "Loja física", 0.9),
    ("Recife Boa Vista", "Recife", "PE", "Nordeste", "Loja física", 1.0),
    ("Manaus Point", "Manaus", "AM", "Norte", "Outlet", 0.5),
    ("Loja Online", "São Paulo", "SP", "Sudeste", "Online", 1.8),
]

# categoria, [(nome do produto, preço de custo, preço de venda), ...]
PRODUTOS = {
    "Eletroportáteis": [
        ("Air fryer 4L", 210.0, 399.9),
        ("Cafeteira espresso", 520.0, 899.9),
        ("Liquidificador 800W", 130.0, 249.9),
        ("Aspirador de pó", 340.0, 629.9),
        ("Micro-ondas 20L", 480.0, 849.9),
    ],
    "Informática": [
        ("Notebook 14pol i5", 2600.0, 3899.9),
        ("Monitor 24pol LED", 680.0, 1099.9),
        ("Teclado mecânico", 180.0, 349.9),
        ("Mouse sem fio", 55.0, 129.9),
        ("SSD 512GB", 210.0, 399.9),
    ],
    "Casa e Decoração": [
        ("Jogo de panelas 5pçs", 240.0, 459.9),
        ("Luminária de mesa", 85.0, 179.9),
        ("Tapete 2x3m", 190.0, 379.9),
        ("Organizador de armário", 40.0, 89.9),
        ("Cafeteira manual", 65.0, 139.9),
    ],
    "Moda e Acessórios": [
        ("Tênis casual", 160.0, 329.9),
        ("Camiseta básica", 35.0, 79.9),
        ("Mochila 30L", 90.0, 189.9),
        ("Relógio digital", 120.0, 259.9),
        ("Jaqueta corta-vento", 210.0, 429.9),
    ],
    "Beleza e Cuidados": [
        ("Perfume 100ml", 180.0, 389.9),
        ("Kit skincare", 95.0, 219.9),
        ("Secador de cabelo", 150.0, 299.9),
        ("Creme hidratante", 28.0, 69.9),
        ("Escova elétrica", 110.0, 229.9),
    ],
    "Esporte e Lazer": [
        ("Bicicleta urbana", 780.0, 1399.9),
        ("Halte 10kg", 95.0, 199.9),
        ("Garrafa térmica 1L", 35.0, 79.9),
        ("Esteira de yoga", 45.0, 99.9),
        ("Bola de futsal", 55.0, 119.9),
    ],
}

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]
DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
PAGAMENTOS = [
    ("Pix", "Digital"),
    ("Cartão de crédito", "Cartão"),
    ("Cartão de débito", "Cartão"),
    ("Dinheiro", "Dinheiro"),
    ("Boleto", "Boleto"),
]
PRIMEIROS_NOMES = [
    "Ana", "Bruno", "Carla", "Diego", "Elisa", "Felipe", "Gabriela", "Henrique",
    "Isabela", "João", "Karina", "Lucas", "Marina", "Nicolas", "Olívia", "Paulo",
    "Raquel", "Rafael", "Sofia", "Thiago",
]
SOBRENOMES = [
    "Almeida", "Barbosa", "Carvalho", "Dias", "Esteves", "Ferreira", "Gomes", "Horta",
    "Ibrahim", "Jardim", "Klein", "Lima", "Moraes", "Nunes", "Oliveira", "Pereira",
    "Queiroz", "Ribeiro", "Santos", "Teixeira",
]


def criar_esquema(conexao: sqlite3.Connection) -> None:
    """Cria dimensões e a tabela fato, com FKs apenas da fato para as dimensões."""
    conexao.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE dim_tempo (
            id_tempo INTEGER PRIMARY KEY,       -- AAAAMMDD
            data TEXT NOT NULL,
            ano INTEGER NOT NULL,
            mes TEXT NOT NULL,                  -- AAAAMM
            nome_mes TEXT NOT NULL,
            trimestre INTEGER NOT NULL,
            dia INTEGER NOT NULL,
            dia_semana TEXT NOT NULL
        );

        CREATE TABLE dim_cliente (
            id_cliente INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            cidade TEXT NOT NULL,
            uf TEXT NOT NULL,
            regiao TEXT NOT NULL,
            segmento TEXT NOT NULL CHECK (segmento IN ('Varejo', 'Atacado', 'VIP')),
            data_cadastro TEXT NOT NULL
        );

        CREATE TABLE dim_produto (
            id_produto INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,            -- atributo da dimensão, sem tabela de categorias
            preco_custo REAL NOT NULL CHECK (preco_custo >= 0),
            preco_venda REAL NOT NULL CHECK (preco_venda > 0),
            ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
        );

        CREATE TABLE dim_loja (
            id_loja INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            cidade TEXT NOT NULL,
            uf TEXT NOT NULL,
            regiao TEXT NOT NULL,
            canal TEXT NOT NULL CHECK (canal IN ('Loja física', 'Online', 'Outlet'))
        );

        CREATE TABLE dim_vendedor (
            id_vendedor INTEGER PRIMARY KEY,
            nome TEXT NOT NULL,
            comissao_pct REAL NOT NULL CHECK (comissao_pct BETWEEN 0 AND 20)
        );

        CREATE TABLE dim_pagamento (
            id_pagamento INTEGER PRIMARY KEY,
            forma_pagamento TEXT NOT NULL UNIQUE,
            grupo TEXT NOT NULL
        );

        CREATE TABLE fato_vendas (
            id_item_venda INTEGER PRIMARY KEY,
            id_venda INTEGER NOT NULL,          -- chave degenerada: pedido
            id_tempo INTEGER NOT NULL REFERENCES dim_tempo(id_tempo),
            id_cliente INTEGER NOT NULL REFERENCES dim_cliente(id_cliente),
            id_produto INTEGER NOT NULL REFERENCES dim_produto(id_produto),
            id_loja INTEGER NOT NULL REFERENCES dim_loja(id_loja),
            id_vendedor INTEGER NOT NULL REFERENCES dim_vendedor(id_vendedor),
            id_pagamento INTEGER NOT NULL REFERENCES dim_pagamento(id_pagamento),
            status TEXT NOT NULL CHECK (status IN ('Concluída', 'Cancelada', 'Devolvida')),
            quantidade INTEGER NOT NULL CHECK (quantidade > 0),
            preco_unitario REAL NOT NULL CHECK (preco_unitario > 0),
            desconto_pct REAL NOT NULL CHECK (desconto_pct BETWEEN 0 AND 50),
            valor_desconto REAL NOT NULL CHECK (valor_desconto >= 0),
            receita REAL NOT NULL,
            custo_total REAL NOT NULL,
            lucro REAL NOT NULL
        );

        CREATE INDEX idx_fato_tempo ON fato_vendas(id_tempo);
        CREATE INDEX idx_fato_cliente ON fato_vendas(id_cliente);
        CREATE INDEX idx_fato_produto ON fato_vendas(id_produto);
        CREATE INDEX idx_fato_loja ON fato_vendas(id_loja);
        CREATE INDEX idx_fato_vendedor ON fato_vendas(id_vendedor);
        CREATE INDEX idx_fato_pedido ON fato_vendas(id_venda);

        CREATE VIEW vw_vendas_analise AS
        SELECT
            f.id_item_venda,
            f.id_venda,
            f.status,
            t.mes,
            t.ano,
            t.data AS data_venda,
            t.nome_mes,
            t.trimestre,
            t.dia_semana,
            l.regiao,
            l.uf,
            l.cidade,
            l.canal,
            l.nome AS loja,
            vd.nome AS vendedor,
            c.nome AS cliente,
            c.segmento,
            p.categoria,
            p.nome AS produto,
            pg.forma_pagamento,
            f.quantidade,
            f.preco_unitario,
            f.desconto_pct,
            f.valor_desconto,
            f.receita,
            f.custo_total,
            f.lucro
        FROM fato_vendas AS f
        JOIN dim_tempo AS t ON t.id_tempo = f.id_tempo
        JOIN dim_cliente AS c ON c.id_cliente = f.id_cliente
        JOIN dim_produto AS p ON p.id_produto = f.id_produto
        JOIN dim_loja AS l ON l.id_loja = f.id_loja
        JOIN dim_vendedor AS vd ON vd.id_vendedor = f.id_vendedor
        JOIN dim_pagamento AS pg ON pg.id_pagamento = f.id_pagamento;
        """
    )


def main() -> None:
    aleatorio = random.Random(SEMENTE)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.unlink(missing_ok=True)
    conexao = sqlite3.connect(SAIDA)
    criar_esquema(conexao)

    # Dimensão tempo: um registro por dia do período.
    datas: list[date] = []
    dia = INICIO
    while dia <= FIM:
        datas.append(dia)
        dia += timedelta(days=1)
    conexao.executemany(
        """INSERT INTO dim_tempo
           (id_tempo, data, ano, mes, nome_mes, trimestre, dia, dia_semana)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                int(d.strftime("%Y%m%d")),
                d.isoformat(),
                d.year,
                d.strftime("%Y-%m"),
                MESES[d.month - 1],
                (d.month - 1) // 3 + 1,
                d.day,
                DIAS_SEMANA[d.weekday()],
            )
            for d in datas
        ],
    )

    conexao.executemany(
        "INSERT INTO dim_loja (id_loja, nome, cidade, uf, regiao, canal) VALUES (?, ?, ?, ?, ?, ?)",
        [(i, *loja[:5]) for i, loja in enumerate(LOJAS, 1)],
    )

    produtos = []
    id_produto = 1
    for categoria, itens in PRODUTOS.items():
        for nome, custo, preco in itens:
            produtos.append((id_produto, nome, categoria, custo, preco))
            id_produto += 1
    conexao.executemany(
        """INSERT INTO dim_produto
           (id_produto, nome, categoria, preco_custo, preco_venda)
           VALUES (?, ?, ?, ?, ?)""",
        produtos,
    )

    clientes = [
        (
            i,
            f"{PRIMEIROS_NOMES[(i - 1) % 20]} {SOBRENOMES[((i - 1) * 7) % 20]}",
            loja[1],
            loja[2],
            loja[3],
            aleatorio.choices(["Varejo", "VIP", "Atacado"], weights=[60, 20, 20])[0],
            (date(2023, 1, 1) + timedelta(days=aleatorio.randint(0, 1069))).isoformat(),
        )
        for i in range(1, 81)
        for loja in [aleatorio.choice(LOJAS)]
    ]
    conexao.executemany(
        """INSERT INTO dim_cliente
           (id_cliente, nome, cidade, uf, regiao, segmento, data_cadastro)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        clientes,
    )

    vendedores = [
        (
            i,
            f"{PRIMEIROS_NOMES[(i * 3) % 20]} {SOBRENOMES[(i * 11) % 20]}",
            round(aleatorio.uniform(1.5, 6.0), 1),
        )
        for i in range(1, 19)
    ]
    conexao.executemany(
        "INSERT INTO dim_vendedor (id_vendedor, nome, comissao_pct) VALUES (?, ?, ?)",
        vendedores,
    )
    conexao.executemany(
        "INSERT INTO dim_pagamento (id_pagamento, forma_pagamento, grupo) VALUES (?, ?, ?)",
        [(i, forma, grupo) for i, (forma, grupo) in enumerate(PAGAMENTOS, 1)],
    )

    # Datas com tendência de crescimento e pico de fim de ano.
    pesos = [
        (1 + 0.02 * ((d.year - INICIO.year) * 12 + d.month - INICIO.month))
        * (1.6 if d.month in (11, 12) else 1.0)
        for d in datas
    ]
    vendedores_por_loja: dict[int, list[int]] = {i: [] for i in range(1, len(LOJAS) + 1)}
    for id_vendedor in range(1, len(vendedores) + 1):
        vendedores_por_loja[(id_vendedor - 1) % len(LOJAS) + 1].append(id_vendedor)

    linhas_fato: list[tuple] = []
    id_venda = 0
    for dia_venda in sorted(aleatorio.choices(datas, weights=pesos, k=QTD_VENDAS)):
        # Cada venda pode ter vários itens; o ID da venda é o mesmo em todos eles.
        id_venda += 1
        id_loja = aleatorio.choices(
            range(1, len(LOJAS) + 1), weights=[loja[5] for loja in LOJAS]
        )[0]
        id_cliente = aleatorio.randint(1, len(clientes))
        id_vendedor = aleatorio.choice(vendedores_por_loja[id_loja])
        id_pagamento = aleatorio.choices([1, 2, 3, 4, 5], weights=[45, 30, 12, 8, 5])[0]
        status = aleatorio.choices(
            ["Concluída", "Cancelada", "Devolvida"], weights=[92, 5, 3]
        )[0]

        for produto in aleatorio.sample(
            produtos, aleatorio.choices([1, 2, 3, 4, 5], weights=[30, 30, 20, 13, 7])[0]
        ):
            quantidade = aleatorio.choices([1, 2, 3], weights=[75, 20, 5])[0]
            preco_unitario = produto[4]
            desconto_pct = aleatorio.choices(
                [0, 5, 10, 15, 20], weights=[55, 20, 15, 7, 3]
            )[0]
            valor_desconto = round(
                quantidade * preco_unitario * desconto_pct / 100.0, 2
            )
            receita = round(quantidade * preco_unitario - valor_desconto, 2)
            custo_total = round(quantidade * produto[3], 2)
            linhas_fato.append(
                (
                    len(linhas_fato) + 1,
                    id_venda,
                    int(dia_venda.strftime("%Y%m%d")),
                    id_cliente,
                    produto[0],
                    id_loja,
                    id_vendedor,
                    id_pagamento,
                    status,
                    quantidade,
                    preco_unitario,
                    desconto_pct,
                    valor_desconto,
                    receita,
                    custo_total,
                    round(receita - custo_total, 2),
                )
            )

    conexao.executemany(
        """INSERT INTO fato_vendas
           (id_item_venda, id_venda, id_tempo, id_cliente, id_produto, id_loja,
            id_vendedor, id_pagamento, status, quantidade, preco_unitario,
            desconto_pct, valor_desconto, receita, custo_total, lucro)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        linhas_fato,
    )

    # Visão materializada para a fonte SQLite do app (que lista só tabelas).
    conexao.execute(
        "CREATE TABLE vendas_detalhadas AS SELECT * FROM vw_vendas_analise"
    )
    conexao.commit()

    print(f"Gerado: {SAIDA} (star schema)")
    for tabela in (
        "dim_tempo", "dim_cliente", "dim_produto", "dim_loja", "dim_vendedor",
        "dim_pagamento", "fato_vendas", "vendas_detalhadas",
    ):
        total = conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
        print(f"  {tabela}: {total} linhas")
    divergencias = conexao.execute("PRAGMA foreign_key_check").fetchall()
    print("Integridade referencial:", "OK" if not divergencias else divergencias)
    receita = conexao.execute(
        "SELECT ROUND(SUM(receita), 2) FROM fato_vendas WHERE status = 'Concluída'"
    ).fetchone()[0]
    print(f"Receita de vendas concluídas: R$ {receita:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."))
    conexao.close()


if __name__ == "__main__":
    main()
