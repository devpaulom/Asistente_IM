# Assistente de Inteligência de Mercado

App web com chat que responde perguntas sobre dados de mercado usando **tabelas e gráficos** quando faz sentido. Funciona imediatamente no **modo teste**, sem chave de API, e permite plugar um provedor de IA depois.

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
| **Demo (integrada)** | Já vem com 180 registros sintéticos (`data/mercado_exemplo.csv`). Ideal para testar. |
| **Upload de arquivo** | Envie CSV ou Excel (`.csv`, `.xlsx`, `.xls`). Detecção automática de separador e encoding. |
| **Banco SQLite** | Envie um `.db`/`.sqlite`, escolha a tabela e o app lê até 5.000 linhas. |
| **Banco de dados (SQL)** | Conexão direta por URL: PostgreSQL/Supabase, MySQL/MariaDB ou SQLite. Escolha uma tabela ou escreva uma consulta `SELECT`. |
| **Pesquisa na web** | Usa DuckDuckGo (sem chave), com fallback para a Wikipedia, para buscar trechos relacionados à pergunta. |

### Conexão direta com banco SQL

Na fonte **Banco de dados (SQL)** você pode:

- marcar **Usar DATABASE_URL do .env / secrets** e definir `DATABASE_URL` no `.env` local ou nos secrets do Streamlit Cloud; ou
- digitar a URL de conexão diretamente no campo (ela aparece em modo senha e nunca é exibida na interface).

Exemplos de URL:

```text
postgresql://usuario:senha@host:5432/banco
mysql+pymysql://usuario:senha@host:3306/banco
sqlite:///C:/caminho/arquivo.db
```

Depois de conectar, escolha uma tabela ou ative **Consulta SQL personalizada** (apenas `SELECT`/`WITH`). O app limita o retorno a 5.000 linhas por padrão para não sobrecarregar a memória. As tabelas e os resultados ficam em cache por 5 minutos.

Drivers incluídos: `psycopg[binary]` (PostgreSQL/Supabase) e `PyMySQL` (MySQL/MariaDB). Para outro banco, adicione o driver correspondente ao `requirements.txt` e use a URL no formato do SQLAlchemy.

## Modos do assistente

- **Teste (sem API)** — padrão. O motor em `src/analyst.py` interpreta a pergunta em português, escolhe métrica, dimensão, agregação e tipo de visualização:
  - evolução/tendência temporal → gráfico de linha (com cor por região, se citada);
  - ranking/comparação → gráfico de barras;
  - participação/distribuição → gráfico de pizza;
  - "tabela", "lista", "detalhes" → tabela.
  Se nenhum dado for carregado, ele usa o dataset de demonstração e avisa isso na resposta.
- **Com IA (API)** — cole somente a chave: o app reconhece o provedor pelo prefixo e preenche modelo e Base URL automaticamente. Se houver chave no `.env`, ela é carregada sozinha. O modelo recebe o esquema, um resumo calculado e uma amostra dos dados, e devolve JSON com texto + blocos visuais.

### Provedores prontos para testar

| Provedor | Modelo sugerido | Chave gratuita? | Observações |
| --- | --- | --- | --- |
| Google Gemini | `gemini-3.8-flash` | Sim (Flash, com limites por projeto) | [AI Studio](https://aistudio.google.com/apikey). Modelos Pro são pagos. |
| Groq | `openai/gpt-oss-20b` | Sim, sem cartão | [Console](https://console.groq.com/keys). Muito rápido. |
| OpenRouter | `openrouter/free` | Sim (modelos `:free`) | [Chaves](https://openrouter.ai/keys). Limites baixos na conta sem créditos. |
| Cerebras | `gpt-oss-120b` | Sim, com cotas diárias | [Console](https://cloud.cerebras.ai). |
| Ollama local | `llama3.2` | Sim, 100% local | Instale o Ollama e rode `ollama pull llama3.2`; use qualquer texto como chave. |

Copie `.env.example` para `.env` para deixar as chaves salvas. Limites e modelos mudam com frequência — confirme sempre nos sites dos provedores. O arquivo `.env` está no `.gitignore`; nunca compartilhe ou commite sua chave.

Para provedores com limite baixo (como Groq free), o app envia um resumo calculado sobre **todos** os registros mais uma amostra curta, e limita a saída da IA. Se a chamada falhar (chave inválida, limite atingido ou parâmetro recusado), o app avisa e entrega o dashboard gerado pelo motor local.

## Filtros em linguagem natural

O app interpreta filtros direto na pergunta, antes de chamar o motor local ou a IA:

- **ano e mês**: “somente 2025”, “em janeiro”, “jan/2025”;
- **período**: “últimos 3 meses”;
- **valores categóricos**: “região Sudeste”, “canal Online”, “produto Premium”.

Os filtros são aplicados ao DataFrame e informados na resposta. No modo IA, os filtros já vão aplicados no contexto enviado ao modelo, que não precisa recalculá-los.

## Abas Chat e Dados

A área principal tem duas abas:

- **Chat** — conversa, sugestões de perguntas e respostas com gráficos/tabelas/dashboards. O caption mostra qual modelo está em uso e há um botão compacto **Limpar** com ícone no topo.
- **Dados** — mostra o provedor detectado, o modelo, a base URL, o status da chave e qual motor está respondendo de fato. Também traz a tabela carregada, o esquema das colunas e estatísticas descritivas.

Sem chave de API, a linha **Em uso agora** indica `Motor local (regras)`, mesmo que exista uma chave salva em outro provedor no `.env`.

## Temas

No topo da página, ao lado do cabeçalho, o seletor de tema em botões horizontais troca entre **Branco** e **Dark**. O padrão é o branco; o Dark usa base preta/cinza, cantos mais retos e azul apenas como acento. A escolha vale para a sessão e muda:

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
- tabela-resumo e uma observação automática.

O painel aparece dentro da conversa, em um cartão destacado, e também funciona com arquivos enviados ou banco SQLite. O mesmo formato de bloco `"dashboard"` está no contrato JSON usado pelo modo OpenAI.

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
5. Em **Advanced settings**, mantenha Python **3.12** e cole no campo **Secrets** a chave da sua IA, por exemplo:

```toml
GROQ_API_KEY = "sua_chave_aqui"
```

6. Clique em **Deploy**. Cada `git push` na branch atualiza o app automaticamente.

Na nuvem o app não lê `.env` (ele não vai para o GitHub): a chave vem dos **Secrets**. Localmente, o `.env` continua funcionando. O plano gratuito desliga o app após cerca de 12 horas sem acesso, então o primeiro acesso pode demorar um pouco para acordar.

> Nunca commite `.env` nem `.streamlit/secrets.toml` — ambos estão no `.gitignore`.

## Estrutura

```
app.py                         interface Streamlit (chat + sidebar)
src/analyst.py                 motor de regras do modo teste
src/llm.py                     ProvedorTeste e ProvedorOpenAI
src/data_sources.py            CSV/Excel, SQLite, web e dataset demo
src/charts.py                  figuras Plotly
src/prompts.py                 contrato JSON do provedor de IA
scripts/gerar_dados_exemplo.py gera o CSV de demonstração
scripts/teste_rapido.py        smoke test do modo teste
data/mercado_exemplo.csv       dados sintéticos
.streamlit/secrets.toml.example modelo de chaves para o Cloud
```

## Próximos passos possíveis

- Filtros visuais (período, região, canal) complementando os filtros em linguagem natural.
- Perguntas em linguagem natural com geração de SQL sobre o banco.
- Histórico persistente e exportação dos gráficos.
- Outros provedores (Gemini, Anthropic, Ollama) implementando a interface `Provedor`.
