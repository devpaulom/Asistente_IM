"""Abstração dos provedores de resposta: modo teste e OpenAI (opcional)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Protocol

import requests

from .analyst import _eh_percentual, _metrica_padrao, analisar
from .data_sources import descrever_schema
from .prompts import SYSTEM_PROMPT


class ErroProvedor(RuntimeError):
    """Falha ao consultar um provedor, já em linguagem compreensível."""


def _resumo_contexto(df) -> dict:
    """Estatísticas de todos os registros, em formato compacto para o prompt."""
    numericas = df.select_dtypes(include=["number"]).columns.tolist()
    categoricas = [coluna for coluna in df.columns if coluna not in numericas]
    principal = _metrica_padrao(numericas)

    resumo: dict = {
        "total_de_registros": len(df),
        "colunas": [str(c) for c in df.columns],
        "metricas": {},
        "agrupamentos": {},
    }
    for coluna in numericas:
        resumo["metricas"][coluna] = {
            "total": round(float(df[coluna].sum()), 2),
            "media": round(float(df[coluna].mean()), 2),
            "maximo": round(float(df[coluna].max()), 2),
            "minimo": round(float(df[coluna].min()), 2),
        }

    if principal:
        agregacao = "mean" if _eh_percentual(principal) else "sum"
        for coluna in categoricas:
            if df[coluna].nunique(dropna=True) > 30:
                continue
            serie = (
                df.dropna(subset=[coluna])
                .groupby(coluna, dropna=False)[principal]
                .agg(agregacao)
                .sort_values(ascending=False)
                .head(10)
            )
            resumo["agrupamentos"][coluna] = {
                str(chave): round(float(valor), 2) for chave, valor in serie.items()
            }
    return resumo


def _detalhe_erro(resposta: requests.Response) -> str:
    """Extrai a mensagem de erro do corpo da resposta, sem expor a chave."""
    try:
        dados = resposta.json()
        erro = dados.get("error") or {}
        return str(erro.get("message") or dados.get("message") or "")[:300]
    except ValueError:
        return ""


def explicar_erro_http(
    status: int, detalhe: str, base_url: str, modelo: str = ""
) -> str:
    """Mensagem amigável para um erro HTTP, sem incluir credenciais."""
    sufixo = f" Detalhe do provedor: {detalhe}." if detalhe else ""
    if status in (401, 403):
        return (
            "Chave de API inválida ou sem permissão. Confira a chave e a Base URL "
            f"selecionadas (Servidor: {base_url}).{sufixo}"
        )
    if status == 404:
        alvo = f"Modelo ou endpoint não encontrado em {base_url}"
        if modelo:
            alvo += f" (modelo: {modelo})"
        return f"{alvo}.{sufixo}"
    if status == 429:
        return (
            "Limite de requisições do provedor atingido. "
            f"Tente novamente em instantes.{sufixo}"
        )
    return f"Erro {status} ao consultar {base_url}.{sufixo}"


def listar_modelos(base_url: str, api_key: str, timeout: int = 20) -> list[str]:
    """Lista os modelos do provedor via ``GET {base_url}/models``.

    Serve para validar Base URL e chave. A chave é usada apenas no cabeçalho
    da requisição; nada é gravado em disco ou em cache.
    """
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise ErroProvedor("Informe a Base URL para testar a conexão.")
    if not (api_key or "").strip():
        raise ErroProvedor("Informe a chave de API para testar a conexão.")

    try:
        resposta = requests.get(
            f"{base}/models",
            headers={"Authorization": f"Bearer {api_key.strip()}"},
            timeout=timeout,
        )
        resposta.raise_for_status()
    except requests.HTTPError as erro:
        raise ErroProvedor(
            explicar_erro_http(
                erro.response.status_code,
                _detalhe_erro(erro.response),
                base,
            )
        ) from erro
    except requests.RequestException as erro:
        raise ErroProvedor(f"Falha de conexão com {base}: {erro}") from erro

    try:
        dados = resposta.json()
    except ValueError as erro:
        raise ErroProvedor("O provedor não devolveu JSON em /models.") from erro

    itens = dados.get("data") if isinstance(dados, dict) else dados
    if not isinstance(itens, list):
        raise ErroProvedor("Resposta inesperada de /models (sem lista de modelos).")
    return [
        str(item["id"])
        for item in itens
        if isinstance(item, dict) and item.get("id")
    ]


@dataclass
class Contexto:
    pergunta: str
    df: object = None
    web_results: list[dict] | None = None
    fonte: str = "Fonte testes"
    filtros: list[str] | None = None


class Provedor(Protocol):
    nome: str

    def responder(self, contexto: Contexto) -> dict:
        ...


class ProvedorTeste:
    """Analisa a pergunta com regras locais; não precisa de chave de API."""

    nome = "Teste (sem API)"

    def responder(self, contexto: Contexto) -> dict:
        return analisar(
            contexto.pergunta,
            contexto.df,
            contexto.web_results or [],
            contexto.fonte,
            contexto.filtros,
        )


class ProvedorOpenAI:
    """Qualquer endpoint compatível com a API de chat completions da OpenAI."""

    nome = "OpenAI"

    def __init__(
        self,
        api_key: str,
        modelo: str,
        base_url: str,
    ) -> None:
        if not api_key:
            raise ValueError("É necessário informar a chave de API.")
        if not (modelo or "").strip():
            raise ValueError("É necessário informar o modelo.")
        if not (base_url or "").strip():
            raise ValueError("É necessário informar a Base URL.")
        self.api_key = api_key
        self.modelo = modelo.strip()
        self.base_url = base_url.strip().rstrip("/")
        self.e_groq = "groq" in self.base_url.lower()

    def responder(self, contexto: Contexto) -> dict:
        mensagens = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": self._montar_contexto(contexto)},
        ]
        # Nem todo endpoint compatível aceita os mesmos parâmetros da OpenAI.
        # Se o modo JSON for recusado, tentamos uma chamada mais simples e o
        # próprio prompt já pede o JSON (o interpretador remove cercas/![...]).
        variantes = (
            {"response_format": {"type": "json_object"}, "temperature": 0.2},
            {},
        )

        for variante in variantes:
            corpo = {"model": self.modelo, "messages": mensagens, **variante}
            if self.e_groq:
                # Plano gratuito da Groq: teto de ~8 mil tokens/minuto.
                corpo["max_completion_tokens"] = 2500
            try:
                resposta = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=corpo,
                    timeout=90,
                )
                resposta.raise_for_status()
                conteudo = resposta.json()["choices"][0]["message"].get("content") or ""
                return interpretar_resposta(conteudo)
            except requests.HTTPError as erro:
                status = erro.response.status_code
                detalhe = _detalhe_erro(erro.response)
                if status in (400, 422):
                    continue  # tenta a variante sem parâmetros extras
                raise ErroProvedor(self._explicar_erro(status, detalhe)) from erro
            except (KeyError, IndexError, TypeError) as erro:
                raise ErroProvedor(
                    "O provedor devolveu uma resposta inesperada (sem conteúdo de texto)."
                ) from erro
            except requests.RequestException as erro:
                raise ErroProvedor(f"Falha de conexão com {self.base_url}: {erro}") from erro

        raise ErroProvedor(
            f"O provedor recusou a requisição ao modelo {self.modelo}. "
            "Verifique se o modelo existe neste provedor e se a chave está correta."
        )

    def _explicar_erro(self, status: int, detalhe: str) -> str:
        return explicar_erro_http(status, detalhe, self.base_url, self.modelo)

    def _montar_contexto(self, contexto: Contexto) -> str:
        partes = [
            f"Fonte de dados selecionada: {contexto.fonte}",
            f"Pergunta do usuário: {contexto.pergunta}",
        ]
        if contexto.filtros:
            partes.append(
                "Filtros já interpretados e aplicados pelo aplicativo (não aplique novamente; "
                "mencione-os na resposta): "
                + "; ".join(contexto.filtros)
            )

        if contexto.df is not None and not contexto.df.empty:
            partes.append("Esquema dos dados:\n" + descrever_schema(contexto.df))
            partes.append(
                "Resumo calculado sobre TODOS os registros (JSON) — use estes números "
                "para KPIs e gráficos:\n"
                + json.dumps(_resumo_contexto(contexto.df), ensure_ascii=False)
            )
            linhas = 8 if self.e_groq else 30
            partes.append(
                f"Amostra ilustrativa de {linhas} linhas (JSON; não use para totais):\n"
                + contexto.df.head(linhas).to_json(
                    orient="records", force_ascii=False, date_format="iso"
                )
            )
        else:
            partes.append("Não há dados tabulares carregados para esta pergunta.")

        if contexto.web_results:
            partes.append(
                "Resultados da busca na web:\n"
                + "\n".join(
                    f"- {item.get('titulo', '')}: {item.get('resumo', '')} ({item.get('url', '')})"
                    for item in contexto.web_results
                )
            )
        return "\n\n".join(partes)


def interpretar_resposta(conteudo: str | None) -> dict:
    """Extrai o JSON da resposta do modelo, com fallback para texto simples."""
    texto = (conteudo or "").strip()
    # Modelos de raciocínio (Groq/gpt-oss, Qwen) podem encapsular o pensamento.
    texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.DOTALL).strip()
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto)
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        inicio, fim = texto.find("{"), texto.rfind("}")
        try:
            dados = json.loads(texto[inicio : fim + 1]) if inicio >= 0 and fim > inicio else None
        except json.JSONDecodeError:
            dados = None

    if not isinstance(dados, dict):
        return {"answer": texto, "blocks": []}

    tipos_validos = {"table", "chart", "insight", "dashboard"}
    blocos = [
        bloco
        for bloco in dados.get("blocks", [])
        if isinstance(bloco, dict) and bloco.get("type") in tipos_validos
    ]
    return {"answer": str(dados.get("answer", "")), "blocks": blocos}
