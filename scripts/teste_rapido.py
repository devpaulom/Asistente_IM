"""Smoke test do modo teste (sem interface)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analyst import analisar  # noqa: E402
from src.charts import criar_figura  # noqa: E402
from src.data_sources import demo_dataframe  # noqa: E402

df = demo_dataframe()
print(f"Dataset: {df.shape[0]} linhas, {df.shape[1]} colunas")

PERGUNTAS = [
    "Como evoluiu a receita por mês e região?",
    "Quais regiões tiveram a maior receita?",
    "Mostre uma tabela com a receita por canal",
    "Qual a participação de cada região?",
    "Qual a média de ticket medio por canal?",
    "Crie um dashboard de receita por região e canal",
]

for pergunta in PERGUNTAS:
    resposta = analisar(pergunta, df, [], "Demo (integrada)")
    print(f"\n--- {pergunta}")
    print(resposta["answer"][:320].replace("\n", " | "))
    for bloco in resposta["blocks"]:
        detalhe = bloco.get("chart_type", bloco.get("title", ""))
        print(f"  bloco: {bloco['type']} ({detalhe})")
        if bloco["type"] == "chart":
            figura = criar_figura(bloco)
            print(f"  figura: {type(figura).__name__ if figura else 'None'}")
        if bloco["type"] == "dashboard":
            print(f"  kpis: {[k['label'] for k in bloco.get('kpis', [])]}")
            for filho in bloco.get("blocks", []):
                print(f"    painel: {filho['type']} ({filho.get('chart_type', '')})")
                if filho["type"] == "chart":
                    figura = criar_figura(filho)
                    print(f"      figura: {type(figura).__name__ if figura else 'None'}")
