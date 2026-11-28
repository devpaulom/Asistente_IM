# Tabelas de teste — aba Modelo

Dados **sintéticos** (semente 42) para testar upload múltiplo e montagem de
modelo estrela. Período: **2022-01-01 a 2026-12-31** (5 anos completos).

| Arquivo | Papel | Linhas | Colunas | Chave |
| --- | --- | ---: | ---: | --- |
| `vendas.csv` | Fato (grão = item da venda) | 56.042 | 18 | `venda_id` + `item_id` |
| `calendario.csv` | Dimensão calendário (1 linha por dia) | 1.826 | 13 | `data` |
| `produtos.csv` | Dimensão produto | 20 | 6 | `produto_id` |
| `clientes.csv` | Dimensão cliente | 80 | 6 | `cliente_id` |
| `vendedores.csv` | Dimensão vendedor | 16 | 6 | `vendedor_id` |
| `lojas.csv` | Dimensão loja | 13 | 7 | `loja_id` |
| `regioes.csv` | Dimensão região | 5 | 5 | `regiao_id` |

Resumo: **34.963 vendas**, **56.042 itens**,
receita de **R$ 110.449.073,85**, lucro de **R$ 28.496.978,85**,
ticket médio de **R$ 3.159,03** por venda e margem de **25,8%**.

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
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" scripts/gerar_tabelas_teste.py
```

Os arquivos são recriados do zero, sempre com os mesmos valores.
