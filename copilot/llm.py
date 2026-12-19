import json
import os
import re
import time
from datetime import date
from pathlib import Path

from django.conf import settings
from google import genai

from .schemas import Proposal

PROMPT_VERSION = "v2_extract"
PROMPT_PATH = Path(settings.BASE_DIR) / "prompts" / f"{PROMPT_VERSION}.txt"


def build_prompt(shop: dict, user_text: str) -> str:
    """Fill the placeholders. We use replace(), not format(),
    because the prompt contains JSON braces { } that format() would break."""
    prompt = PROMPT_PATH.read_text(encoding="utf-8")
    values = {
        "{shop_name}": shop["name"],
        "{shop_category}": shop["category"],
        "{shop_city}": shop["city"],
        "{today}": date.today().isoformat(),
        "{user_text}": user_text,
    }
    for placeholder, value in values.items():
        prompt = prompt.replace(placeholder, value)
    return prompt


def _clean_json(text: str) -> str:
    """Remove ```json fences if the model adds them anyway."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text


def _generate_once(shop: dict, user_text: str) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    prompt = build_prompt(shop, user_text)

    start = time.perf_counter()
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0.2},
    )
    latency = time.perf_counter() - start

    raw = response.text
    proposal = Proposal.model_validate(json.loads(_clean_json(raw)))

    usage = response.usage_metadata
    return {
        "proposal": proposal,
        "raw": raw,
        "latency_s": round(latency, 2),
        "input_tokens": getattr(usage, "prompt_token_count", None),
        "output_tokens": getattr(usage, "candidates_token_count", None),
        "model": model,
        "prompt_version": PROMPT_VERSION,
    }
def generate_proposal(shop: dict, user_text: str, attempts: int = 3) -> dict:
    last_error = None
    for i in range(attempts):
        try:
            return _generate_once(shop, user_text)
        except Exception as e:
            last_error = e
            time.sleep(2 * (i + 1))
    raise last_error