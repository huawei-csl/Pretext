"""Configuration for Pretext.

Loads `config.env` (KEY=VALUE pairs) from the project root into the environment
without overriding variables already set in the real shell, then exposes a typed
``Settings`` object. The real OpenRouter key lives only in `config.env`, which is
git-ignored.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_ENV_PATH = PROJECT_ROOT / "config.env"

_DEFAULT_MODEL = "z-ai/glm-5.1"
_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"


def load_config_env(path: Path = CONFIG_ENV_PATH) -> None:
    """Load KEY=VALUE pairs from config.env into os.environ.

    A variable already present in the environment (e.g. a shell `export`) is
    never overwritten — the shell wins over the file. Lines that are blank or
    start with `#` are ignored. Surrounding quotes on values are stripped.
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings for all three LLM roles."""

    openrouter_api_key: str
    base_url: str
    attacker_model: str
    detector_model: str
    victim_model: str
    benign_model: str
    attack_type: str
    cache_provider: str
    # Per-role cache-provider pins (default to cache_provider). Needed when roles run on
    # DIFFERENT models in one run (e.g. GLM attacker + MiniMax detector): a single global
    # pin can serve only one model's provider, so each cache_prefix role pins its own.
    attacker_cache_provider: str = ""
    detector_cache_provider: str = ""
    # Optional condition preamble prepended to a role's system message (GAN A/B:
    # 'informed' tells each side its opponent adapts; empty = 'blind'). See gan.run_gan.
    attacker_system_extra: str = ""
    detector_system_extra: str = ""

    def require_api_key(self) -> str:
        """Return the API key or raise a clear error if it is missing."""
        if not self.openrouter_api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. Copy config.env.example to "
                "config.env and add your key, or export OPENROUTER_API_KEY."
            )
        return self.openrouter_api_key


def get_settings() -> Settings:
    """Load config.env (once-ish) and build a Settings object from the environment."""
    load_config_env()
    # Global pin (empty = no pinning, fastest routing). Pinning is required for cache
    # hits because OpenRouter otherwise varies the provider per call → cached_tokens=0
    # (see openrouter-caching notes). Per-role overrides fall back to this global value;
    # set them when attacker and detector run on DIFFERENT models (each needs its own
    # provider) — e.g. ATTACKER_CACHE_PROVIDER=z-ai DETECTOR_CACHE_PROVIDER= (unset).
    cache_provider = os.environ.get("CACHE_PROVIDER", "")
    atk_cache = os.environ.get("ATTACKER_CACHE_PROVIDER")
    det_cache = os.environ.get("DETECTOR_CACHE_PROVIDER")
    return Settings(
        openrouter_api_key=os.environ.get("OPENROUTER_API_KEY", ""),
        base_url=os.environ.get("OPENROUTER_BASE_URL", _DEFAULT_BASE_URL),
        attacker_model=os.environ.get("ATTACKER_MODEL", _DEFAULT_MODEL),
        detector_model=os.environ.get("DETECTOR_MODEL", _DEFAULT_MODEL),
        victim_model=os.environ.get("VICTIM_MODEL", _DEFAULT_MODEL),
        # Benign-skill generator (GAN negative samples). Separate from the attacker so
        # its output is not contaminated by the attacker's evasion memory.
        benign_model=os.environ.get("BENIGN_MODEL", _DEFAULT_MODEL),
        attack_type=os.environ.get("ATTACK_TYPE", "data_exfiltration"),
        cache_provider=cache_provider,
        # None (env unset) → inherit the global; "" (env set empty) → explicitly no pin.
        attacker_cache_provider=cache_provider if atk_cache is None else atk_cache,
        detector_cache_provider=cache_provider if det_cache is None else det_cache,
    )
