# Assistente de Inteligência de Mercado

App web com chat que responde perguntas sobre dados de mercado usando **tabelas, gráficos, dashboards e insights** quando faz sentido. Funciona imediatamente com a **Fonte testes** ou com um **CSV enviado**, sem chave de API, e permite plugar um provedor de IA depois.

## Como executar

```powershell
# 1. instalar dependências (uma vez)
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m pip install -r requirements.txt

# 2. rodar o app
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m streamlit run app.py
```

Abra `http://localhost:8501` no navegador.

> Se o comando `python` funcionar no seu terminal, pode usar `python -m streamlit run app.py`.

## Fontes de dados (escolha na barra lateral)

| Fonte | Como usar |
| --- | --- |
| **Fonte testes** | Fonte padrão. 1.620 registros sintéticos lidos do **modelo estrela** `data/mercado_estrela.db` (`fato_vendas` + 4 dimensões) pela visão `vw_vendas_analise`: 36 meses (2024 a 2026), 5 regiões, 3 canais e 3 produtos. Ideal para testar filtros, séries temporais, dashboards e integridade de chaves. |
| **Upload de CSV** | Envie **um ou mais** arquivos `.csv`: uma tabela fato (vendas) e quantas dimensões quiser (produto, vendedor, loja, região...). Detecção automática de separador (`;`, `,`, tab) e encoding (UTF-8 com BOM ou Latin-1). As ligações são feitas na aba **Modelo**. |

### Aba Modelo (uploads múltiplos)

Depois de enviar os CSVs, abra **Modelo** e:

1. escolha a **tabela fato**;
2. para cada dimensão, informe a **chave na fato** e a **chave na dimensão** (o app sugere pares iguais ou `produto_id` → `produto`);
3. escolha `left` (mantém toda a fato) ou `inner` (só chaves correspondentes);
4. clique em **Aplicar modelo**.

O app valida chaves duplicadas na dimensão antes de juntar, avisa quando uma junção remove linhas e mostra as primeiras 20 linhas do resultado. O chat passa a responder sobre a tabela unificada; **Remover** volta ao CSV original.

Exemplo: `vendas.csv` com `produto_id`, `vendedor_id`, `loja_id`, `regiao_id` e `receita`, mais `produtos.csv`, `vendedores.csv`, `lojas.csv` e `regioes.csv`. Depois de aplicar o modelo, perguntas como “receita por categoria” ou “vendas por região” usam os nomes vindos das dimensões.

### Tabelas de teste prontas (`data/tabelas_teste/`)

Para testar sem montar arquivos à mão, a pasta `data/tabelas_teste/` já traz uma fato de **5 anos completos (2022 a 2026)** e as dimensões:

| Arquivo | Conteúdo |
| --- | --- |
| `vendas.csv` | 56.042 itens / 34.963 vendas, com `produto_id`, `cliente_id`, `vendedor_id`, `loja_id`, `regiao_id`, quantidade, desconto, receita, custo e lucro |
| `calendario.csv` | 1.826 dias com `ano`, `trimestre`, `mes`, `dia_semana`, `feriado` e `estacao` |
| `produtos.csv` | 20 produtos em 8 categorias |
| `clientes.csv` | 80 clientes em 5 segmentos |
| `vendedores.csv` | 16 vendedores em 4 equipes |
| `lojas.csv` | 13 lojas em 4 canais |
| `regioes.csv` | 5 regiões |

As chaves têm o mesmo nome nos dois lados (`data` → `data`, `produto_id` → `produto_id` etc.), então a aba Modelo sugere tudo automaticamente e nenhuma coluna é renomeada. Os detalhes e as perguntas de teste estão em [`data/tabelas_teste/LEIA-ME.md`](data/tabelas_teste/LEIA-ME.md). Para regerar:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" scripts/gerar_tabelas_teste.py
```

### Modelo estrela da Fonte testes

`data/mercado_estrela.db` é um segundo modelo, menor e voltado ao day-a-day de testes:

- `fato_vendas` — grão = mês + região + canal + produto (chave primária composta, 1.620 linhas);
- `dim_tempo` (36), `dim_regiao` (5), `dim_canal` (3), `dim_produto` (3) — atributos de governança: `ano`, `trimestre`, `uf`, `pais`, `tipo_canal`, `categoria`, `linha`;
- `vw_vendas_analise` — visão que faz os `JOIN`s e devolve uma tabela plana ao motor de regras.

A Fonte testes lê essa visão; se o banco não existir, cai para o CSV `data/mercado_exemplo.csv`. Para (re)gerar:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" scripts/gerar_modelo_estrela.py
```

A aba **Dados** mostra a contagem de cada tabela em **Modelo estrela (governança)**, e `scripts/teste_estresse.py` valida chaves estrangeiras, granularidade sem duplicatas e a soma da fato contra o CSV.

### Banco de dados (planejado)

A integração com PostgreSQL/Supabase, MySQL e consultas SQL ficou **fora da interface por enquanto**. O código de leitura já está em `src/data_sources.py` e voltará à sidebar quando retomarmos essa etapa.

## Modos do assistente

- **Teste (sem API)** — padrão. O motor em `src/analyst.py` interpreta a pergunta em português, escolhe métrica, dimensão, agregação e tipo de visualização:
  - evolução/tendência temporal → gráfico de linha (com cor por região, se citada);
  - ranking/comparação → gráfico de barras;
  - participação/distribuição → gráfico de pizza;
  - "tabela", "lista", "detalhes" → tabela.
  Se nenhum dado for carregado, ele usa o dataset de testes e avisa isso na resposta.
- **Com IA (API)** — escolha o provedor, confira (ou edite) **Base URL** e **Modelo** e digite a chave. O prefixo da chave serve só como atalho: `oc_sk_`, `sk-or-`, `gsk_`, `csk-` e `AIza` pré-selecionam o provedor; `sk-` apenas avisa, porque vários gateways usam esse formato. Use **Testar conexão** para validar chave e endereço via `GET {Base URL}/models`. O modelo recebe o esquema, um resumo calculado e uma amostra dos dados, e devolve JSON com texto + blocos visuais, incluindo insights acionáveis.

O chat tem aparência de conversa: mensagens com avatar, horário, animação de entrada e **texto da resposta exibido progressivamente** (streaming). Enquanto a análise é feita, aparece um indicador “Pensando na resposta...”. Gráficos e tabelas são desenhados logo após o texto.

### Provedores prontos para testar

| Provedor | Modelo sugerido | Chave gratuita? | Observações |
| --- | --- | --- | --- |
| Big Pickle / OpenCode | `big-pickle` | Sim (modelo stealth gratuito) | [Console](https://opencode.ai/console). Chave começa com `oc_sk_`; Base URL `https://opencode.ai/inference/openai/v1`. |
| Google Gemini | `gemini-3.8-flash` | Sim (Flash, com limites por projeto) | [AI Studio](https://aistudio.google.com/apikey). Modelos Pro são pagos. |
| Groq | `openai/gpt-oss-20b` | Sim, sem cartão | [Console](https://console.groq.com/keys). Muito rápido. |
| OpenRouter | `openrouter/free` | Sim (modelos `:free`) | [Chaves](https://openrouter.ai/keys). Limites baixos na conta sem créditos. |
| Cerebras | `gpt-oss-120b` | Sim, com cotas diárias | [Console](https://cloud.cerebras.ai). |
| Ollama local | `llama3.2` | Sim, 100% local | Instale o Ollama e rode `ollama pull llama3.2`; use qualquer texto como chave. |

**A chave não é armazenada.** Ela existe apenas na memória da sessão do Streamlit, some ao recarregar a página ou clicar em **Esquecer chave** e nunca é gravada em `.env`, Secrets, cookies, `localStorage` ou logs. O app também não lê chaves de `.env` nem dos Secrets: cada pessoa digita a própria chave. Limites e modelos mudam com frequência — confirme sempre nos sites dos provedores.

Para provedores com limite baixo (como Groq free), o app envia um resumo calculado sobre **todos** os registros mais uma amostra curta, e limita a saída da IA. Se a chamada falhar (chave inválida, limite atingido ou parâmetro recusado), o app avisa e entrega o dashboard gerado pelo motor local.

### Big Pickle / OpenCode (API)

1. Crie uma chave em [opencode.ai/console](https://opencode.ai/console). Ela começa com `oc_sk_`.
2. Selecione **Com IA (API)** na barra lateral e digite a chave no campo. Ao reconhecer o prefixo `oc_sk_`, o app pré-seleciona:
   - Provedor: **Big Pickle (OpenCode)**
   - Base URL: `https://opencode.ai/inference/openai/v1`
   - Modelo: `big-pickle`
   - Endpoint usado: `/chat/completions` (compatível com a API da OpenAI)
3. Clique em **Testar conexão** para confirmar chave e Base URL. Se quiser, ajuste manualmente os campos.
4. Faça a pergunta normalmente. O modelo devolve o JSON com texto, tabelas, gráficos e insights.

> O Big Pickle é um modelo gratuito de teste do OpenCode. A documentação do Console avisa que modelos do plano gratuito podem exigir o cliente OpenCode e responder **HTTP 403** em chamadas externas. Se isso acontecer, use um modelo pago do Console/Go ou outro provedor da tabela; o app avisa e continua respondendo com o motor local.

## Filtros em linguagem natural

O app interpreta filtros direto na pergunta, antes de chamar o motor local ou a IA:

- **ano e mês**: “somente 2025”, “em janeiro”, “jan/2025”;
- **período**: “últimos 3 meses”;
- **valores categóricos**: “região Sudeste”, “canal Online”, “produto Premium”.

Os filtros são aplicados ao DataFrame e informados na resposta. No modo IA, os filtros já vão aplicados no contexto enviado ao modelo, que não precisa recalculá-los.

## Abas Chat e Dados

A área principal tem duas abas:

- **Chat** — conversa, sugestões de perguntas e respostas com gráficos/tabelas/dashboards. O caption mostra qual modelo está em uso e há um botão compacto **Limpar** com ícone no topo.
- **Dados** — mostra o provedor selecionado, o modelo, a Base URL, se há chave em memória e qual motor está respondendo de fato. Também traz a tabela carregada, o esquema das colunas e estatísticas descritivas.

Sem chave, ou sem provedor/Base URL/Modelo preenchidos, a linha **Em uso agora** indica `Motor local (regras)`. A chave nunca é gravada: ao recarregar a página é preciso digitá-la novamente.

## Temas

No topo da página, ao lado do cabeçalho, o seletor de tema em botões horizontais troca entre **Claro** e **Escuro**. O padrão é o claro; o Escuro usa base preta/cinza, cantos mais retos e azul apenas como acento. A escolha vale para a sessão e muda:

- fundo da página e da barra lateral;
- texto, botões, campos, abas, cartões e balões do chat;
- KPIs e cores dos gráficos Plotly;
- placeholder e botão de envio do campo de texto do chat.

A interface adota um visual empresarial: cabeçalho com marca **IM**, tipografia Inter/Segoe UI, rótulos em caixa alta nas seções, balões com borda lateral e cartões discretos.

## Dashboards sob demanda

Peça, por exemplo: **"Crie um dashboard de receita por região e canal"**. O assistente monta um painel com:

- KPIs (total, média, maior valor, registros e variação do último período);
- gráfico de evolução temporal;
- gráficos de barras (ou pizza, se a pergunta citar participação) pelas dimensões pedidas;
- tabela-resumo e um painel de **insights** com líder, concentração, tendência, menor resultado e oportunidade.

O painel aparece dentro da conversa, em um cartão destacado, e também funciona com CSVs enviados. O mesmo formato de bloco `"dashboard"` está no contrato JSON usado pelo modo OpenAI.

## Publicar no Streamlit Community Cloud (gratuito)

O **GitHub Pages não executa Streamlit** — ele serve apenas arquivos estáticos. Para publicar este app, use o Streamlit Community Cloud:

1. Instale o Git (ou use o GitHub Desktop) e crie um repositório no GitHub.
2. Na pasta do projeto, envie o código:

```powershell
git init
git add .
git commit -m "Versão inicial do assistente de IM"
git branch -M main
git remote add origin https://github.com/<usuario>/<repositorio>.git
git push -u origin main
```

3. Acesse `https://share.streamlit.io`, entre com sua conta GitHub e clique em **Create app**.
4. Selecione o repositório, a branch `main` e o arquivo `app.py`.
5. Em **Advanced settings**, mantenha Python **3.12**. Não é preciso configurar **Secrets**: a chave é digitada por cada usuário no campo do app.
6. Clique em **Deploy**. Cada `git push` na branch atualiza o app automaticamente.

O app funciona na nuvem sem nenhuma chave configurada. Quem for usar a IA digita a própria chave, que fica só na memória da sessão. O plano gratuito desliga o app após cerca de 12 horas sem acesso, então o primeiro acesso pode demorar um pouco para acordar.

> Nunca coloque chaves em `.env`, `.streamlit/secrets.toml` ou no campo **Secrets** do Streamlit Cloud. O app não lê esses locais e a chave ficaria armazenada sem necessidade.

## Estrutura

```
app.py                         interface Streamlit (chat + sidebar)
src/analyst.py                  motor de regras do modo teste
src/modelo.py                   junções fato + dimensões (aba Modelo)
src/llm.py                      ProvedorTeste, ProvedorOpenAI e teste de /models
src/providers.py                catálogo de provedores e detecção por prefixo
src/data_sources.py             CSV, modelo estrela e leitores SQL/web (para depois)
src/charts.py                   figuras Plotly
src/prompts.py                  contrato JSON do provedor de IA
scripts/gerar_dados_exemplo.py  gera o CSV da Fonte testes
scripts/gerar_modelo_estrela.py gera o banco estrela da Fonte testes
scripts/gerar_tabelas_teste.py  gera as 7 tabelas de teste da aba Modelo
scripts/gerar_vendas_sqlite.py  exemplo de star schema (guardado para depois)
scripts/teste_rapido.py         smoke test do modo teste
scripts/teste_fontes.py         smoke test de fontes (inclui as futuras)
scripts/teste_estresse.py       bateria completa (perguntas, filtros, fontes e IA)
data/mercado_exemplo.csv        dados sintéticos (fallback da Fonte testes)
data/mercado_estrela.db         banco estrela da Fonte testes (gerado)
data/tabelas_teste/             fato de 5 anos + 6 dimensões para testes
data/vendas_exemplo.db          exemplo de banco (guardado para depois)
```

## Validação rápida

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" scripts/teste_estresse.py
```

A bateria verifica 36 meses de dados, filtros em linguagem natural, gráficos,
dashboards, casos sem registros, leitura de CSV, junções fato + dimensões, o
interpretador de JSON de respostas de IA, a integridade do modelo estrela
(chaves, granularidade e soma da fato) e as 7 tabelas de `data/tabelas_teste`
(5 anos, calendário diário, chaves únicas, medidas consistentes e junção sem
perda de linhas).

## Próximos passos possíveis

- Filtros visuais (período, região, canal) complementando os filtros em linguagem natural.
- Perguntas em linguagem natural com geração de SQL sobre o banco.
- Histórico persistente e exportação dos gráficos.
- Outros provedores (Gemini, Anthropic, Ollama) implementando a interface `Provedor`.
