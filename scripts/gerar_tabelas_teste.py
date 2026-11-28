"""Gera as tabelas de teste da aba Modelo em data/tabelas_teste/.

Cenário: uma tabela fato de vendas com 5 anos completos (2022-2026) e
dimensões de produto, cliente, vendedor, loja e região. Os arquivos são
determinísticos (semente 42) e usam as chaves que a aba Modelo espera:

    vendas.produto_id   -> produtos.produto_id
    vendas.cliente_id   -> clientes.cliente_id
    vendas.vendedor_id  -> vendedores.vendedor_id
    vendas.loja_id      -> lojas.loja_id
    vendas.regiao_id    -> regioes.regiao_id

Uso:
    python scripts/gerar_tabelas_teste.py
"""

from __future__ import annotations

import csv
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "data" / "tabelas_teste"
INICIO = date(2022, 1, 1)
FIM = date(2026, 12, 31)
SEMENTE = 42

# ---------------------------------------------------------------------------
# Dimensões
# ---------------------------------------------------------------------------

# (regiao_id, regiao, uf_sede, pais, gerente_regional)
REGIOES = [
    (1, "Norte", "AM", "Brasil", "Rita Albuquerque"),
    (2, "Nordeste", "BA", "Brasil", "Carlos Mendes"),
    (3, "Centro-Oeste", "GO", "Brasil", "Fernanda Rocha"),
    (4, "Sudeste", "SP", "Brasil", "Marcos Tavares"),
    (5, "Sul", "PR", "Brasil", "Juliana Prado"),
]

# (loja_id, loja, cidade_loja, uf_loja, canal, tipo, area_m2)
LOJAS = [
    (1, "Loja Paulista", "São Paulo", "SP", "Loja física", "Flagship", 2200),
    (2, "Loja Campinas", "Campinas", "SP", "Loja física", "Padrão", 900),
    (3, "Loja Rio Centro", "Rio de Janeiro", "RJ", "Loja física", "Flagship", 1800),
    (4, "Loja Savassi", "Belo Horizonte", "MG", "Loja física", "Padrão", 850),
    (5, "Loja Batel", "Curitiba", "PR", "Loja física", "Padrão", 780),
    (6, "Loja Moinhos", "Porto Alegre", "RS", "Loja física", "Padrão", 820),
    (7, "Loja Salvador", "Salvador", "BA", "Loja física", "Padrão", 760),
    (8, "Loja Recife", "Recife", "PE", "Loja física", "Compacta", 520),
    (9, "Loja Manaus", "Manaus", "AM", "Loja física", "Compacta", 480),
    (10, "Loja Goiânia", "Goiânia", "GO", "Loja física", "Padrão", 700),
    (11, "Loja Online", "São Paulo", "SP", "Online", "E-commerce", 0),
    (12, "Marketplace", "São Paulo", "SP", "Marketplace", "Digital", 0),
    (13, "Distribuidores", "Curitiba", "PR", "Distribuidores", "Atacado", 0),
]

UF_REGIAO = {
    "AM": 1, "PA": 1, "RO": 1, "RR": 1, "AC": 1, "AP": 1, "TO": 1,
    "BA": 2, "PE": 2, "CE": 2, "RN": 2, "PB": 2, "AL": 2, "SE": 2, "PI": 2, "MA": 2,
    "GO": 3, "DF": 3, "MT": 3, "MS": 3,
    "SP": 4, "RJ": 4, "MG": 4, "ES": 4,
    "PR": 5, "RS": 5, "SC": 5,
}

# (vendedor_id, vendedor, equipe, cargo, base_regional, data_admissao)
VENDEDORES = [
    (1, "Ana Souza", "Campo", "Executiva de Vendas", "Sudeste", "2018-03-12"),
    (2, "Bruno Lima", "Campo", "Executivo de Vendas", "Sudeste", "2019-07-01"),
    (3, "Carla Nunes", "Key Account", "Gerente de Contas", "Sudeste", "2016-11-23"),
    (4, "Diego Alves", "Campo", "Executivo de Vendas", "Sul", "2020-01-15"),
    (5, "Elisa Prado", "Campo", "Executiva de Vendas", "Sul", "2021-05-10"),
    (6, "Felipe Costa", "Campo", "Executivo de Vendas", "Nordeste", "2019-02-04"),
    (7, "Gabriela Reis", "Key Account", "Gerente de Contas", "Nordeste", "2017-09-19"),
    (8, "Henrique Melo", "Campo", "Executivo de Vendas", "Centro-Oeste", "2020-08-03"),
    (9, "Isabela Freitas", "Campo", "Executiva de Vendas", "Centro-Oeste", "2022-02-14"),
    (10, "João Batista", "Campo", "Executivo de Vendas", "Norte", "2018-06-25"),
    (11, "Karina Lopes", "Campo", "Executiva de Vendas", "Norte", "2021-10-05"),
    (12, "Lucas Martins", "E-commerce", "Analista de Vendas", "Nacional", "2020-04-20"),
    (13, "Marina Dias", "E-commerce", "Analista de Vendas", "Nacional", "2022-07-11"),
    (14, "Nelson Rocha", "E-commerce", "Coordenador de Vendas", "Nacional", "2015-12-01"),
    (15, "Olívia Campos", "Key Account", "Gerente de Contas", "Nacional", "2016-08-30"),
    (16, "Paulo Sérgio", "Key Account", "Gerente de Contas", "Nacional", "2014-03-17"),
]

# (produto_id, produto, categoria, linha, preco_lista, custo_padrao)
PRODUTOS = [
    (1, "Notebook Essential 14", "Notebooks", "Entrada", 3199.00, 2380.00),
    (2, "Notebook Pro 14", "Notebooks", "Core", 5399.00, 4050.00),
    (3, "Notebook Ultra 16", "Notebooks", "Premium", 8299.00, 6350.00),
    (4, 'Monitor 24" Full HD', "Monitores", "Entrada", 899.00, 640.00),
    (5, 'Monitor 27" QHD', "Monitores", "Core", 1699.00, 1210.00),
    (6, 'Monitor 34" Ultrawide', "Monitores", "Premium", 3299.00, 2410.00),
    (7, "Teclado Mecânico ABNT2", "Periféricos", "Entrada", 349.00, 205.00),
    (8, "Mouse Sem Fio", "Periféricos", "Entrada", 189.00, 105.00),
    (9, "Headset USB com Microfone", "Áudio", "Core", 449.00, 285.00),
    (10, "Caixa de Som Bluetooth", "Áudio", "Entrada", 299.00, 175.00),
    (11, "Webcam Full HD", "Periféricos", "Core", 399.00, 245.00),
    (12, "SSD 1 TB NVMe", "Armazenamento", "Core", 649.00, 445.00),
    (13, "HD Externo 2 TB", "Armazenamento", "Entrada", 529.00, 375.00),
    (14, "Roteador Wi-Fi 6", "Redes", "Core", 799.00, 540.00),
    (15, "Switch 8 Portas Gigabit", "Redes", "Core", 459.00, 295.00),
    (16, "Dock Station USB-C", "Periféricos", "Premium", 899.00, 615.00),
    (17, "Cadeira Ergonômica", "Mobiliário", "Premium", 1899.00, 1290.00),
    (18, "Mesa Regulável", "Mobiliário", "Premium", 2599.00, 1810.00),
    (19, "Projetor Full HD", "Vídeo", "Core", 2199.00, 1580.00),
    (20, "Suporte Duplo para Monitor", "Periféricos", "Entrada", 259.00, 145.00),
]

PREFIXOS = [
    "Alfa", "Atlas", "Aurora", "Boreal", "Brasil", "Central", "Delta", "Estrela",
    "Fênix", "Global", "Horizonte", "Império", "Jaguar", "Litoral", "Meridiano",
    "Norte", "Órbita", "Pioneira", "Quasar", "Rio", "Solar", "Terra", "União",
    "Vale", "Vértice", "Zenith",
]
SUFIXOS = ["Comércio", "Tecnologia", "Distribuidora", "Serviços", "Indústria", "Logística"]
SEGMENTOS = ["Varejo", "Corporativo", "Pequena Empresa", "Governo", "Educação"]
PESOS_SEGMENTOS = [0.35, 0.30, 0.20, 0.08, 0.07]

CIDADES = [
    ("Manaus", "AM"), ("Belém", "PA"), ("Porto Velho", "RO"),
    ("Salvador", "BA"), ("Recife", "PE"), ("Fortaleza", "CE"), ("Natal", "RN"),
    ("Goiânia", "GO"), ("Brasília", "DF"), ("Cuiabá", "MT"), ("Campo Grande", "MS"),
    ("São Paulo", "SP"), ("Rio de Janeiro", "RJ"), ("Belo Horizonte", "MG"),
    ("Campinas", "SP"), ("Vitória", "ES"),
    ("Curitiba", "PR"), ("Porto Alegre", "RS"), ("Florianópolis", "SC"), ("Londrina", "PR"),
]
PESOS_CIDADES = [
    1.0, 1.0, 0.6,
    2.0, 2.0, 1.5, 0.8,
    1.5, 1.5, 1.0, 1.0,
    5.0, 4.0, 3.0, 2.0, 1.5,
    2.5, 2.0, 1.5, 1.5,
]

FORMAS_PAGAMENTO = [
    "Pix", "Cartão de crédito", "Cartão de débito", "Boleto", "Transferência",
    "Financiamento",
]
PESOS_PAGAMENTO = [0.34, 0.30, 0.14, 0.10, 0.08, 0.04]

DESCONTOS = {
    "Loja física": [0, 0, 0, 5, 5, 10, 15],
    "Online": [0, 0, 5, 5, 10, 10, 15, 20],
    "Marketplace": [5, 10, 10, 15, 15, 20, 25],
    "Distribuidores": [10, 15, 15, 20, 20, 25, 30],
}

# Produtos mais baratos giram mais; os pesos são inteiros para random.sample.
PESOS_PRODUTOS = [
    max(1, round(120 / (preco ** 0.42))) for _, _, _, _, preco, _ in PRODUTOS
]

NOME_REGIAO = {regiao_id: nome for regiao_id, nome, *_ in REGIOES}
LOJAS_FISICAS = [loja for loja in LOJAS if loja[4] == "Loja física"]
PESOS_LOJAS_FISICAS = [max(1, loja[6] // 100) for loja in LOJAS_FISICAS]
LOJA_POR_CANAL = {"Online": 11, "Marketplace": 12, "Distribuidores": 13}
PESOS_REGIAO_DIGITAL = [0.10, 0.17, 0.09, 0.47, 0.17]

MESES_NOME = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]
DIAS_SEMANA = [
    "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
    "Sexta-feira", "Sábado", "Domingo",
]


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------


def _ultima_sexta_de_novembro(ano: int) -> date:
    dia = date(ano, 11, 30)
    while dia.weekday() != 4:
        dia -= timedelta(days=1)
    return dia


def _peso_dia(dia: date, picos: set[date]) -> float:
    """Combina crescimento, dia da semana, sazonalidade e picos de novembro."""
    anos = (dia - INICIO).days / 365.25
    crescimento = 1 + 0.085 * anos
    fator_semana = [1.0, 1.02, 1.0, 1.05, 1.15, 0.68, 0.34][dia.weekday()]
    fator_mes = [
        0.0, 0.85, 0.90, 1.00, 0.98, 1.02, 0.95,
        0.90, 1.00, 1.03, 1.08, 1.35, 1.28,
    ][dia.month]
    fator_pico = 2.2 if dia in picos else 1.0
    return crescimento * fator_semana * fator_mes * fator_pico


def _quantidade(preco: float, aleatorio: random.Random) -> int:
    if preco >= 3000:
        return aleatorio.choice([1, 1, 1, 2])
    if preco >= 1000:
        return aleatorio.choice([1, 1, 2, 2, 3])
    if preco >= 500:
        return aleatorio.choice([1, 2, 2, 3, 4])
    return aleatorio.choice([1, 2, 3, 4, 5, 6])


def _pascoa(ano: int) -> date:
    """Calcula a Páscoa (algoritmo de Meeus/Jones/Butcher)."""
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def _feriados(ano: int) -> dict[date, str]:
    """Feriados nacionais brasileiros do ano."""
    pascoa = _pascoa(ano)
    feriados = {
        date(ano, 1, 1): "Confraternização Universal",
        date(ano, 4, 21): "Tiradentes",
        date(ano, 5, 1): "Dia do Trabalho",
        date(ano, 9, 7): "Independência do Brasil",
        date(ano, 10, 12): "Nossa Senhora Aparecida",
        date(ano, 11, 2): "Finados",
        date(ano, 11, 15): "Proclamação da República",
        date(ano, 12, 25): "Natal",
        pascoa - timedelta(days=48): "Carnaval",
        pascoa - timedelta(days=47): "Carnaval",
        pascoa - timedelta(days=2): "Sexta-feira Santa",
        pascoa + timedelta(days=60): "Corpus Christi",
    }
    if ano >= 2024:
        feriados[date(ano, 11, 20)] = "Consciência Negra"
    return feriados


def _estacao(dia: date) -> str:
    """Estação do ano no hemisfério sul."""
    chave = (dia.month, dia.day)
    if chave >= (12, 21) or chave < (3, 20):
        return "Verão"
    if chave < (6, 21):
        return "Outono"
    if chave < (9, 22):
        return "Inverno"
    return "Primavera"


def gerar_calendario() -> list[dict]:
    """Uma linha por dia do período, com atributos prontos para análise."""
    feriados_por_ano = {
        ano: _feriados(ano) for ano in range(INICIO.year, FIM.year + 1)
    }
    linhas = []
    dia = INICIO
    while dia <= FIM:
        feriados = feriados_por_ano[dia.year]
        linhas.append(
            {
                "data": dia,
                "ano": str(dia.year),
                "trimestre": f"{dia.year}-T{(dia.month - 1) // 3 + 1}",
                "mes": f"{dia.year}-{dia.month:02d}",
                "nome_mes": MESES_NOME[dia.month - 1],
                "mes_num": dia.month,
                "dia": dia.day,
                "dia_semana": DIAS_SEMANA[dia.weekday()],
                "dia_semana_num": dia.isoweekday(),
                "fim_de_semana": "Sim" if dia.weekday() >= 5 else "Não",
                "feriado": "Sim" if dia in feriados else "Não",
                "nome_feriado": feriados.get(dia, ""),
                "estacao": _estacao(dia),
            }
        )
        dia += timedelta(days=1)
    return linhas


def gerar_clientes(aleatorio: random.Random) -> list[dict]:
    combinacoes = [(p, s) for p in PREFIXOS for s in SUFIXOS]
    aleatorio.shuffle(combinacoes)
    clientes = []
    for cliente_id, (prefixo, sufixo) in enumerate(combinacoes[:80], start=1):
        cidade, uf = aleatorio.choices(CIDADES, weights=PESOS_CIDADES, k=1)[0]
        segmento = aleatorio.choices(SEGMENTOS, weights=PESOS_SEGMENTOS, k=1)[0]
        cadastro = date(2015, 1, 1) + timedelta(days=aleatorio.randint(0, 4000))
        clientes.append(
            {
                "cliente_id": cliente_id,
                "cliente": f"{prefixo} {sufixo} Ltda",
                "segmento": segmento,
                "cidade_cliente": cidade,
                "uf_cliente": uf,
                "data_cadastro": cadastro,
            }
        )
    return clientes


def gerar_vendas(
    aleatorio: random.Random, clientes: list[dict]
) -> tuple[list[dict], int]:
    picos: set[date] = set()
    for ano in range(INICIO.year, FIM.year + 1):
        black_friday = _ultima_sexta_de_novembro(ano)
        picos.add(black_friday)
        picos.add(black_friday + timedelta(days=3))  # Cyber Monday

    clientes_por_regiao: dict[int, list[dict]] = defaultdict(list)
    for cliente in clientes:
        clientes_por_regiao[UF_REGIAO[cliente["uf_cliente"]]].append(cliente)

    linhas: list[dict] = []
    contador_venda = 0
    contador_item = 0
    dia = INICIO

    while dia <= FIM:
        quantidade_pedidos = max(
            4,
            int(round(17 * _peso_dia(dia, picos) * aleatorio.uniform(0.88, 1.12))),
        )
        for _ in range(quantidade_pedidos):
            canal = aleatorio.choices(
                ["Loja física", "Online", "Marketplace", "Distribuidores"],
                weights=[0.62, 0.20, 0.10, 0.08],
                k=1,
            )[0]

            if canal == "Loja física":
                loja = aleatorio.choices(LOJAS_FISICAS, weights=PESOS_LOJAS_FISICAS, k=1)[0]
                regiao_id = UF_REGIAO[loja[3]]
            else:
                loja = next(item for item in LOJAS if item[0] == LOJA_POR_CANAL[canal])
                regiao_id = aleatorio.choices([1, 2, 3, 4, 5], weights=PESOS_REGIAO_DIGITAL, k=1)[0]

            nome_regiao = NOME_REGIAO[regiao_id]
            candidatos_vendedor = [
                vendedor
                for vendedor in VENDEDORES
                if vendedor[4] in {nome_regiao, "Nacional"}
            ]
            vendedor = aleatorio.choice(candidatos_vendedor)

            if clientes_por_regiao[regiao_id] and aleatorio.random() < 0.72:
                cliente = aleatorio.choice(clientes_por_regiao[regiao_id])
            else:
                cliente = aleatorio.choice(clientes)

            forma_pagamento = aleatorio.choices(
                FORMAS_PAGAMENTO, weights=PESOS_PAGAMENTO, k=1
            )[0]

            contador_venda += 1
            venda_id = f"V{contador_venda:06d}"
            itens = aleatorio.sample(
                PRODUTOS,
                k=aleatorio.choices([1, 2, 3], weights=[0.55, 0.30, 0.15], k=1)[0],
                counts=PESOS_PRODUTOS,
            )

            for produto in itens:
                contador_item += 1
                produto_id, _, _, _, preco_lista, custo_padrao = produto
                quantidade = _quantidade(preco_lista, aleatorio)
                desconto_pct = aleatorio.choice(DESCONTOS[canal])
                valor_bruto = round(quantidade * preco_lista, 2)
                valor_desconto = round(valor_bruto * desconto_pct / 100, 2)
                receita = round(valor_bruto - valor_desconto, 2)
                custo_total = round(quantidade * custo_padrao, 2)
                linhas.append(
                    {
                        "venda_id": venda_id,
                        "item_id": f"I{contador_item:07d}",
                        "data": dia,
                        "produto_id": produto_id,
                        "cliente_id": cliente["cliente_id"],
                        "vendedor_id": vendedor[0],
                        "loja_id": loja[0],
                        "regiao_id": regiao_id,
                        "quantidade": quantidade,
                        "preco_unitario": preco_lista,
                        "desconto_pct": desconto_pct,
                        "valor_bruto": valor_bruto,
                        "valor_desconto": valor_desconto,
                        "receita": receita,
                        "custo_unitario": custo_padrao,
                        "custo_total": custo_total,
                        "lucro": round(receita - custo_total, 2),
                        "forma_pagamento": forma_pagamento,
                    }
                )
        dia += timedelta(days=1)

    return linhas, contador_venda


# ---------------------------------------------------------------------------
# Escrita e validação
# ---------------------------------------------------------------------------


def _valor(campo: str, valor: object, moeda: tuple[str, ...]) -> object:
    if campo in moeda:
        return f"{valor:.2f}"
    if isinstance(valor, date):
        return valor.isoformat()
    return valor


def escrever(
    caminho: Path, linhas: list[dict], campos: list[str], moeda: tuple[str, ...] = ()
) -> None:
    with caminho.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        escritor.writeheader()
        for linha in linhas:
            escritor.writerow(
                {campo: _valor(campo, linha[campo], moeda) for campo in campos}
            )


def validar(vendas: list[dict], dimensoes: dict[str, list[dict]]) -> None:
    chaves = {
        "produtos": ("produto_id", {linha["produto_id"] for linha in dimensoes["produtos"]}),
        "clientes": ("cliente_id", {linha["cliente_id"] for linha in dimensoes["clientes"]}),
        "vendedores": ("vendedor_id", {linha["vendedor_id"] for linha in dimensoes["vendedores"]}),
        "lojas": ("loja_id", {linha["loja_id"] for linha in dimensoes["lojas"]}),
        "regioes": ("regiao_id", {linha["regiao_id"] for linha in dimensoes["regioes"]}),
    }
    for nome, (chave, valores) in chaves.items():
        if len(valores) != len(dimensoes[nome]):
            raise ValueError(f"{nome}.{chave} tem valores duplicados.")

    datas = [linha["data"] for linha in dimensoes["calendario"]]
    if len(set(datas)) != len(datas):
        raise ValueError("calendario.data tem valores duplicados.")
    datas_validas = set(datas)

    for linha in vendas:
        if linha["data"] not in datas_validas:
            raise ValueError(f"data={linha['data']} não existe no calendário.")
        for nome, (chave, valores) in chaves.items():
            if linha[chave] not in valores:
                raise ValueError(f"{chave}={linha[chave]!r} não existe em {nome}.")
        bruto = round(linha["quantidade"] * linha["preco_unitario"], 2)
        if abs(bruto - linha["valor_bruto"]) > 0.01:
            raise ValueError("valor_bruto inconsistente.")
        desconto = round(bruto * linha["desconto_pct"] / 100, 2)
        if abs(desconto - linha["valor_desconto"]) > 0.01:
            raise ValueError("valor_desconto inconsistente.")
        if abs(linha["valor_bruto"] - linha["valor_desconto"] - linha["receita"]) > 0.01:
            raise ValueError("receita inconsistente.")
        if abs(linha["receita"] - linha["custo_total"] - linha["lucro"]) > 0.01:
            raise ValueError("lucro inconsistente.")


def _br(valor: float, casas: int = 2) -> str:
    """Formata número no padrão brasileiro: 1.234,56."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def _br_int(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


def escrever_leia_me(contagens: dict[str, int], vendas: list[dict], total_vendas: int) -> None:
    receita = sum(linha["receita"] for linha in vendas)
    lucro = sum(linha["lucro"] for linha in vendas)
    ticket = receita / total_vendas
    margem = lucro / receita * 100

    conteudo = f"""# Tabelas de teste — aba Modelo

Dados **sintéticos** (semente 42) para testar upload múltiplo e montagem de
modelo estrela. Período: **{INICIO.isoformat()} a {FIM.isoformat()}** (5 anos completos).

| Arquivo | Papel | Linhas | Colunas | Chave |
| --- | --- | ---: | ---: | --- |
| `vendas.csv` | Fato (grão = item da venda) | {_br_int(contagens['vendas'])} | 18 | `venda_id` + `item_id` |
| `calendario.csv` | Dimensão calendário (1 linha por dia) | {_br_int(contagens['calendario'])} | 13 | `data` |
| `produtos.csv` | Dimensão produto | {_br_int(contagens['produtos'])} | 6 | `produto_id` |
| `clientes.csv` | Dimensão cliente | {_br_int(contagens['clientes'])} | 6 | `cliente_id` |
| `vendedores.csv` | Dimensão vendedor | {_br_int(contagens['vendedores'])} | 6 | `vendedor_id` |
| `lojas.csv` | Dimensão loja | {_br_int(contagens['lojas'])} | 7 | `loja_id` |
| `regioes.csv` | Dimensão região | {_br_int(contagens['regioes'])} | 5 | `regiao_id` |

Resumo: **{_br_int(total_vendas)} vendas**, **{_br_int(contagens['vendas'])} itens**,
receita de **R$ {_br(receita)}**, lucro de **R$ {_br(lucro)}**,
ticket médio de **R$ {_br(ticket)}** por venda e margem de **{_br(margem, 1)}%**.

## Como montar no app

1. Na barra lateral, escolha **Upload de CSV** e envie os **7 arquivos**.
2. Abra a aba **Modelo**.
3. Selecione `vendas.csv` como **tabela fato**.
4. Confira as chaves sugeridas (todas têm o mesmo nome nos dois lados):

   | Dimensão | Chave na fato | Chave na dimensão |
   | --- | --- | --- |
   | `calendario.csv` | `data` | `data` |
   | `produtos.csv` | `produto_id` | `produto_id` |
   | `clientes.csv` | `cliente_id` | `cliente_id` |
   | `vendedores.csv` | `vendedor_id` | `vendedor_id` |
   | `lojas.csv` | `loja_id` | `loja_id` |
   | `regioes.csv` | `regiao_id` | `regiao_id` |

5. Clique em **Aplicar modelo**. O chat passa a usar a tabela unificada.

As dimensões não repetem chaves umas das outras, então nenhuma coluna é
renomeada com `_x`/`_y` durante as junções.

## Colunas

**vendas.csv** (fato): `venda_id`, `item_id`, `data`, `produto_id`,
`cliente_id`, `vendedor_id`, `loja_id`, `regiao_id`, `quantidade`,
`preco_unitario`, `desconto_pct`, `valor_bruto`, `valor_desconto`, `receita`,
`custo_unitario`, `custo_total`, `lucro`, `forma_pagamento`.

**calendario.csv**: `data`, `ano`, `trimestre`, `mes`, `nome_mes`, `mes_num`,
`dia`, `dia_semana`, `dia_semana_num`, `fim_de_semana`, `feriado`,
`nome_feriado`, `estacao`. A chave é `data` (1 linha por dia, sem repetição);
`mes`, `ano` e `trimestre` servem para séries temporais, e `feriado`,
`dia_semana` e `estacao` para comparar comportamento por período. Os feriados
consideram as datas nacionais fixas e as móveis (Carnaval, Sexta-feira Santa e
Corpus Christi).

**produtos.csv**: `produto_id`, `produto`, `categoria`, `linha`,
`preco_lista`, `custo_padrao`.

**clientes.csv**: `cliente_id`, `cliente`, `segmento`, `cidade_cliente`,
`uf_cliente`, `data_cadastro`.

**vendedores.csv**: `vendedor_id`, `vendedor`, `equipe`, `cargo`,
`base_regional`, `data_admissao`.

**lojas.csv**: `loja_id`, `loja`, `cidade_loja`, `uf_loja`, `canal`, `tipo`,
`area_m2`.

**regioes.csv**: `regiao_id`, `regiao`, `uf_sede`, `pais`, `gerente_regional`.

## Perguntas para testar

- Qual a receita por categoria?
- Como evoluiu a receita por mês?
- Qual a receita por trimestre?
- Qual a receita por dia da semana?
- Como a receita se comporta em feriados?
- Quais lojas venderam mais?
- Qual a participação de cada região?
- Qual o lucro por vendedor?
- Qual o ticket médio por segmento?
- Crie um dashboard de receita por canal e região.

## Regerar

```powershell
& "$env:LOCALAPPDATA\\Programs\\Python\\Python312\\python.exe" scripts/gerar_tabelas_teste.py
```

Os arquivos são recriados do zero, sempre com os mesmos valores.
"""
    (SAIDA / "LEIA-ME.md").write_text(conteudo, encoding="utf-8")


def main() -> None:
    aleatorio = random.Random(SEMENTE)
    SAIDA.mkdir(parents=True, exist_ok=True)

    clientes = gerar_clientes(aleatorio)
    vendas, total_vendas = gerar_vendas(aleatorio, clientes)
    calendario = gerar_calendario()

    dimensoes = {
        "calendario": calendario,
        "produtos": [
            {
                "produto_id": produto_id,
                "produto": produto,
                "categoria": categoria,
                "linha": linha,
                "preco_lista": preco,
                "custo_padrao": custo,
            }
            for produto_id, produto, categoria, linha, preco, custo in PRODUTOS
        ],
        "clientes": clientes,
        "vendedores": [
            {
                "vendedor_id": vendedor_id,
                "vendedor": vendedor,
                "equipe": equipe,
                "cargo": cargo,
                "base_regional": base_regional,
                "data_admissao": date.fromisoformat(data_admissao),
            }
            for vendedor_id, vendedor, equipe, cargo, base_regional, data_admissao in VENDEDORES
        ],
        "lojas": [
            {
                "loja_id": loja_id,
                "loja": loja,
                "cidade_loja": cidade,
                "uf_loja": uf,
                "canal": canal,
                "tipo": tipo,
                "area_m2": area,
            }
            for loja_id, loja, cidade, uf, canal, tipo, area in LOJAS
        ],
        "regioes": [
            {
                "regiao_id": regiao_id,
                "regiao": regiao,
                "uf_sede": uf_sede,
                "pais": pais,
                "gerente_regional": gerente,
            }
            for regiao_id, regiao, uf_sede, pais, gerente in REGIOES
        ],
    }

    validar(vendas, dimensoes)

    escrever(
        SAIDA / "vendas.csv",
        vendas,
        [
            "venda_id", "item_id", "data", "produto_id", "cliente_id",
            "vendedor_id", "loja_id", "regiao_id", "quantidade", "preco_unitario",
            "desconto_pct", "valor_bruto", "valor_desconto", "receita",
            "custo_unitario", "custo_total", "lucro", "forma_pagamento",
        ],
        moeda=(
            "preco_unitario", "valor_bruto", "valor_desconto", "receita",
            "custo_unitario", "custo_total", "lucro",
        ),
    )
    escrever(
        SAIDA / "calendario.csv",
        dimensoes["calendario"],
        [
            "data", "ano", "trimestre", "mes", "nome_mes", "mes_num", "dia",
            "dia_semana", "dia_semana_num", "fim_de_semana", "feriado",
            "nome_feriado", "estacao",
        ],
    )
    escrever(
        SAIDA / "produtos.csv",
        dimensoes["produtos"],
        ["produto_id", "produto", "categoria", "linha", "preco_lista", "custo_padrao"],
        moeda=("preco_lista", "custo_padrao"),
    )
    escrever(
        SAIDA / "clientes.csv",
        dimensoes["clientes"],
        ["cliente_id", "cliente", "segmento", "cidade_cliente", "uf_cliente", "data_cadastro"],
    )
    escrever(
        SAIDA / "vendedores.csv",
        dimensoes["vendedores"],
        ["vendedor_id", "vendedor", "equipe", "cargo", "base_regional", "data_admissao"],
    )
    escrever(
        SAIDA / "lojas.csv",
        dimensoes["lojas"],
        ["loja_id", "loja", "cidade_loja", "uf_loja", "canal", "tipo", "area_m2"],
    )
    escrever(
        SAIDA / "regioes.csv",
        dimensoes["regioes"],
        ["regiao_id", "regiao", "uf_sede", "pais", "gerente_regional"],
    )

    contagens = {"vendas": len(vendas)} | {
        nome: len(linhas) for nome, linhas in dimensoes.items()
    }
    escrever_leia_me(contagens, vendas, total_vendas)

    receita = sum(linha["receita"] for linha in vendas)
    lucro = sum(linha["lucro"] for linha in vendas)
    por_ano: dict[int, dict[str, float]] = defaultdict(
        lambda: {"itens": 0, "receita": 0.0, "lucro": 0.0}
    )
    for linha in vendas:
        resumo = por_ano[linha["data"].year]
        resumo["itens"] += 1
        resumo["receita"] += linha["receita"]
        resumo["lucro"] += linha["lucro"]

    print(f"Pasta: {SAIDA}")
    print(f"Período: {INICIO} a {FIM} (5 anos completos)")
    print(f"Vendas: {total_vendas:,} | Itens: {len(vendas):,}")
    feriados = sum(
        1 for linha in dimensoes["calendario"] if linha["feriado"] == "Sim"
    )
    print(f"Calendário: {len(dimensoes['calendario']):,} dias | {feriados} feriados")
    print(f"Receita: R$ {receita:,.2f} | Lucro: R$ {lucro:,.2f}")
    print(f"Ticket médio por venda: R$ {receita / total_vendas:,.2f}")
    print("Por ano:")
    for ano in sorted(por_ano):
        resumo = por_ano[ano]
        print(
            f"  {ano}: {resumo['itens']:>7,} itens | "
            f"receita R$ {resumo['receita']:>15,.2f} | "
            f"lucro R$ {resumo['lucro']:>13,.2f}"
        )
    print("Arquivos:", ", ".join(sorted(caminho.name for caminho in SAIDA.glob("*.csv"))))


if __name__ == "__main__":
    main()
