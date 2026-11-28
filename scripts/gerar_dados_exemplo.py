"""Gera o dataset sintético usado na fonte testes (executar uma vez)."""

from __future__ import annotations

import csv
import random
from collections import defaultdict
from pathlib import Path

SAIDA = Path(__file__).resolve().parents[1] / "data" / "mercado_exemplo.csv"
MESES = [f"{ano}-{mes:02d}" for ano in (2024, 2025, 2026) for mes in range(1, 13)]
REGIOES = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
CANAIS = ["Online", "Loja física", "Distribuidores"]
PRODUTOS = ["Básico", "Premium", "Enterprise"]

BASE_REGIAO = {
    "Norte": 3.2,
    "Nordeste": 5.1,
    "Centro-Oeste": 4.4,
    "Sudeste": 9.8,
    "Sul": 6.7,
}
FATOR_CANAL = {"Online": 1.25, "Loja física": 1.0, "Distribuidores": 0.8}
FATOR_PRODUTO = {"Básico": 0.75, "Premium": 1.0, "Enterprise": 1.45}
FAIXA_TICKET = {
    "Básico": (70, 110),
    "Premium": (100, 170),
    "Enterprise": (180, 320),
}


def main() -> None:
    aleatorio = random.Random(42)
    linhas = []
    total_por_mes: dict[str, float] = defaultdict(float)

    for indice_mes, mes in enumerate(MESES):
        for regiao in REGIOES:
            for canal in CANAIS:
                for produto in PRODUTOS:
                    tendencia = 1 + indice_mes * 0.012
                    sazonalidade = 1 + 0.12 * (indice_mes % 12 in (10, 11))
                    ruido = aleatorio.uniform(0.92, 1.08)
                    receita = round(
                        BASE_REGIAO[regiao]
                        * FATOR_CANAL[canal]
                        * FATOR_PRODUTO[produto]
                        * tendencia
                        * sazonalidade
                        * ruido,
                        2,
                    )
                    ticket = round(aleatorio.uniform(*FAIXA_TICKET[produto]), 2)
                    unidades = int(receita * 1_000_000 / ticket)
                    clientes = int(unidades * aleatorio.uniform(0.55, 0.8))
                    linhas.append(
                        {
                            "mes": mes,
                            "ano": mes[:4],
                            "regiao": regiao,
                            "canal": canal,
                            "produto": produto,
                            "receita_milhoes": receita,
                            "unidades_vendidas": unidades,
                            "ticket_medio": ticket,
                            "clientes_ativos": clientes,
                            "participacao_pct": 0.0,
                        }
                    )
                    total_por_mes[mes] += receita

    por_mes_regiao: dict[tuple[str, str], float] = defaultdict(float)
    for linha in linhas:
        por_mes_regiao[(linha["mes"], linha["regiao"])] += linha["receita_milhoes"]

    for linha in linhas:
        chave = (linha["mes"], linha["regiao"])
        linha["participacao_pct"] = round(
            por_mes_regiao[chave] / total_por_mes[linha["mes"]] * 100, 2
        )

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with SAIDA.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"Gerado: {SAIDA} ({len(linhas)} linhas, {len(MESES)} meses)")
    print(f"Período: {MESES[0]} a {MESES[-1]}")


if __name__ == "__main__":
    main()
