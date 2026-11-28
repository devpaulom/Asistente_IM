"""Smoke test das fontes de dados (CSV, SQLite e web)."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_sources import (  # noqa: E402
    CAMINHO_VENDAS,
    conectar_sqlite,
    demo_dataframe,
    ler_arquivo,
    ler_tabela,
    ler_tabela_vendas,
    listar_tabelas,
    listar_tabelas_vendas,
)


class UploadFalso:
    def __init__(self, nome: str, conteudo: bytes) -> None:
        self.name = nome
        self._conteudo = conteudo

    def getvalue(self) -> bytes:
        return self._conteudo


csv = Path(__file__).resolve().parents[1] / "data" / "mercado_exemplo.csv"
upload_csv = UploadFalso("mercado.csv", csv.read_bytes())
df_csv = ler_arquivo(upload_csv)
print(f"CSV: {df_csv.shape[0]} linhas, {df_csv.shape[1]} colunas")

with tempfile.TemporaryDirectory() as tmp:
    caminho_db = Path(tmp) / "teste.db"
    conexao = sqlite3.connect(caminho_db)
    demo_dataframe().to_sql("mercado", conexao, index=False)
    conexao.close()

    upload_db = UploadFalso("teste.db", caminho_db.read_bytes())
    conexao_memoria = conectar_sqlite(upload_db)
    tabelas = listar_tabelas(conexao_memoria)
    df_db = ler_tabela(conexao_memoria, tabelas[0])
    print(f"SQLite: tabelas={tabelas}, {df_db.shape[0]} linhas")

if CAMINHO_VENDAS.exists():
    tabelas_vendas = listar_tabelas_vendas()
    df_vendas = ler_tabela_vendas("vendas_detalhadas")
    print(
        f"Vendas SQLite: {len(tabelas_vendas)} tabelas, "
        f"{df_vendas.shape[0]} linhas, {df_vendas.shape[1]} colunas"
    )
else:
    print("Vendas SQLite: banco não gerado (rode scripts/gerar_vendas_sqlite.py)")

try:
    from src.data_sources import buscar_web

    resultados = buscar_web("inteligência de mercado Brasil", 2)
    print(f"Web: {len(resultados)} resultado(s) -> {resultados[0]['titulo'][:80]}")
except Exception as erro:
    print(f"Web: erro inesperado -> {erro}")
