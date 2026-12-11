"""OPTIONAL: reword the rule-based findings with Claude (Anthropic API). Off by default.

Safety design:
  * The app never needs this. It is used only when config.yaml has ``llm: enabled: true``, the
    optional ``anthropic`` package is installed (requirements-llm.txt) and a credential exists.
  * The model receives ONLY the findings JSON (titles, sentences, evidence numbers). No raw data,
    no sample IDs, nothing personal.
  * It is asked to reword, not to analyse. Its answer is then checked by
    ``interpret.ungrounded_numbers``: if it contains any figure that is not in the evidence, the
    answer is rejected and the rule-based text is shown instead.
  * The key is read from an environment variable (or Streamlit secrets) at call time and is
    never written to disk, logged or shown.
"""

from __future__ import annotations

import importlib.util
import json
import os
from dataclasses import dataclass, field

from bioinsight.analysis.interpret import Finding, all_evidence, ungrounded_numbers

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM_PROMPT = """You rewrite findings from a lung cancer gene-expression study for a reader with no biology \
background. You receive a JSON list of findings. Each has a kind (finding, hypothesis or caveat), a title, a \
plain sentence, a technical sentence and the evidence numbers.

Rules:
- Use only the information in the JSON. Do not add facts, genes, mechanisms, numbers or citations.
- Every number you write must appear in the evidence, rounded no further than the given text does. If unsure, \
leave the number out.
- Keep each caveat. Keep hypotheses clearly marked as ideas to test, not conclusions.
- Never give medical advice and never suggest the results can diagnose anyone.
- Write short paragraphs in plain English, one per finding, in the order given, each starting with its title \
in bold. No preamble and no closing summary."""


class LLMUnavailable(RuntimeError):
    """The optional AI rewording cannot run (disabled, package missing, or no credential)."""


@dataclass
class LLMResult:
    ok: bool
    text: str
    model: str = ""
    message: str = ""
    ungrounded: list[str] = field(default_factory=list)


def package_installed() -> bool:
    return importlib.util.find_spec("anthropic") is not None


def find_api_key(env_var: str, secrets: dict | None = None) -> str | None:
    """Key from the project's env var, then ANTHROPIC_API_KEY, then Streamlit secrets. None if absent."""
    for name in (env_var, "ANTHROPIC_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    if secrets:
        value = str(secrets.get(env_var, "") or "").strip()
        if value:
            return value
    return None


def status(enabled: bool, env_var: str, secrets: dict | None = None) -> tuple[bool, str]:
    """(ready, explanation) for the page. Never reveals the key itself."""
    if not enabled:
        return False, ("Turned off in config.yaml (llm: enabled: false). The rule-based text above is complete "
                       "without it.")
    if not package_installed():
        return False, "The optional 'anthropic' package is not installed. Install requirements-llm.txt to use this."
    if find_api_key(env_var, secrets) is None:
        return True, (f"No {env_var} found. The client will try a saved 'ant auth login' sign-in; "
                      f"if there is none, set {env_var} as an environment variable or in .streamlit/secrets.toml.")
    return True, "Ready. Only the findings text and numbers are sent; no raw data."


def _payload(findings: list[Finding]) -> str:
    return json.dumps([{"kind": f.kind, "title": f.title, "text": f.text, "technical": f.technical,
                        "evidence": f.evidence} for f in findings], indent=1, default=str)


def make_client(api_key: str | None):
    if not package_installed():
        raise LLMUnavailable("The optional 'anthropic' package is not installed.")
    import anthropic
    return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()


def reword(findings: list[Finding], *, client=None, api_key: str | None = None, model: str = DEFAULT_MODEL,
           max_tokens: int = 3000) -> LLMResult:
    """Ask Claude to reword the findings, then reject the answer if it contains ungrounded numbers."""
    if not findings:
        return LLMResult(False, "", message="There are no findings to reword.")
    client = client or make_client(api_key)
    import_errors = _error_types()
    try:
        response = client.beta.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _payload(findings)}],
            output_config={"effort": "low"},          # rewording, not reasoning
            betas=[FALLBACK_BETA],
            fallbacks="default",                       # retry on another model if the request is refused
        )
    except Exception as exc:                           # map SDK errors to a friendly message
        return LLMResult(False, "", model=model, message=_friendly(exc, import_errors))
    if response.stop_reason == "refusal":
        return LLMResult(False, "", model=model,
                         message="The model declined this request. The rule-based text is shown instead.")
    text = "".join(getattr(b, "text", "") for b in response.content if getattr(b, "type", "") == "text").strip()
    if response.stop_reason == "max_tokens":
        return LLMResult(False, "", model=model,
                         message="The answer was cut off before it finished, so it was discarded.")
    if not text:
        return LLMResult(False, "", model=model, message="The model returned no text.")
    bad = ungrounded_numbers(text, all_evidence(findings))
    used = getattr(response, "model", model) or model
    if bad:
        return LLMResult(False, text, model=used, ungrounded=bad,
                         message="Rejected: the AI text contains numbers that are not in the results "
                                 f"({', '.join(bad[:8])}). The rule-based text is shown instead.")
    return LLMResult(True, text, model=used, message="Every number in this text was checked against the results.")


def _error_types() -> dict:
    if not package_installed():
        return {}
    import anthropic
    return {"auth": anthropic.AuthenticationError, "rate": anthropic.RateLimitError,
            "status": anthropic.APIStatusError, "conn": anthropic.APIConnectionError}


def _friendly(exc: Exception, types: dict) -> str:
    if types:
        if isinstance(exc, types["auth"]):
            return "The API key was not accepted. Check the key you set."
        if isinstance(exc, types["rate"]):
            return "Rate limit reached. Wait a minute and try again."
        if isinstance(exc, types["status"]):
            return f"The API returned an error (HTTP {getattr(exc, 'status_code', '?')})."
        if isinstance(exc, types["conn"]):
            return "Could not reach the API. Check your internet connection or proxy."
    if exc.__class__.__name__ in ("CredentialsError", "AnthropicError"):
        return ("No credential found. Set the API key as an environment variable, in .streamlit/secrets.toml, "
                "or run 'ant auth login'.")
    return f"The AI rewording failed ({exc.__class__.__name__})."
