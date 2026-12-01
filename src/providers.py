"""Catálogo de provedores compatíveis com OpenAI e detecção de chave.

A detecção por prefixo é apenas uma heurística: o prefixo ``sk-`` é usado por
vários provedores e chaves personalizadas podem ter qualquer formato. Nenhuma
credencial é lida ou gravada por este módulo.
"""

from __future__ import annotations

SELECAO_VAZIA = "Selecione..."

# nome -> (base_url, modelo sugerido)
PROVEDORES: dict[str, tuple[str, str]] = {
    "Big Pickle (OpenCode)": (
        "https://opencode.ai/inference/openai/v1",
        "big-pickle",
    ),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "Google Gemini (grátis)": (
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "gemini-3.8-flash",
    ),
    "Groq (grátis)": (
        "https://api.groq.com/openai/v1",
        "openai/gpt-oss-20b",
    ),
    "OpenRouter (modelos :free)": (
        "https://openrouter.ai/api/v1",
        "openrouter/free",
    ),
    "Cerebras (grátis)": (
        "https://api.cerebras.ai/v1",
        "gpt-oss-120b",
    ),
    "Ollama (local, grátis)": (
        "http://localhost:11434/v1",
        "llama3.2",
    ),
    "Personalizado": ("", ""),
}

ALTA = "alta"
BAIXA = "baixa"

# Prefixos conhecidos, do mais específico para o mais genérico.
# ``sk-or-`` precisa vir antes de ``sk-``; ``AIza`` é comparado em minúsculas.
PADROES_CHAVE: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("Big Pickle (OpenCode)", ("oc_sk_",), ALTA),
    ("OpenRouter (modelos :free)", ("sk-or-",), ALTA),
    ("Groq (grátis)", ("gsk_",), ALTA),
    ("Cerebras (grátis)", ("csk-", "csk_"), ALTA),
    ("Google Gemini (grátis)", ("aiza",), ALTA),
    ("OpenAI", ("sk-",), BAIXA),
)


def config_do_provedor(nome: str) -> tuple[str, str]:
    """Devolve ``(base_url, modelo)`` do provedor; vazio se for desconhecido."""
    return PROVEDORES.get(nome, ("", ""))


def detectar_provedor(chave: str) -> tuple[str | None, str]:
    """Infere o provedor pelo prefixo da chave.

    Retorna ``(nome, confiança)``:

    - ``alta``: prefixo exclusivo de um provedor;
    - ``baixa``: formato compartilhado por vários provedores (ex.: ``sk-``);
    - ``""``: chave vazia ou sem padrão conhecido.
    """
    valor = (chave or "").strip().casefold()
    if not valor:
        return None, ""
    for nome, prefixos, confianca in PADROES_CHAVE:
        if any(valor.startswith(prefixo) for prefixo in prefixos):
            return nome, confianca
    return None, ""
