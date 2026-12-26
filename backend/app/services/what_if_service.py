"""
What-if simulator service – estimates nutrition delta for a food swap using LLM.
"""
import json

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings
from app.schemas.meal_plan import WhatIfSimulatorRequest, WhatIfSimulatorResponse

SYSTEM_PROMPT = """You are a nutritional data assistant.
When asked about a food swap, return a JSON object with the following structure:
{
  "original_nutrition": {"calories": N, "protein_g": N, "carbs_g": N, "fat_g": N},
  "substitute_nutrition": {"calories": N, "protein_g": N, "carbs_g": N, "fat_g": N},
  "delta": {"calories": N, "protein_g": N, "carbs_g": N, "fat_g": N},
  "ai_commentary": "Plain-language explanation of the nutritional trade-offs"
}
Base nutrition on standard USDA data. Positive delta = more in substitute."""


def run_what_if_simulation(body: WhatIfSimulatorRequest) -> WhatIfSimulatorResponse:
    llm_kwargs = {
        "model": settings.effective_ai_model,
        "temperature": 0,
        "api_key": settings.effective_ai_api_key,
        "model_kwargs": {"response_format": {"type": "json_object"}},
    }
    if settings.effective_ai_base_url:
        llm_kwargs["base_url"] = settings.effective_ai_base_url
    if settings.effective_ai_headers:
        llm_kwargs["default_headers"] = settings.effective_ai_headers

    llm = ChatOpenAI(**llm_kwargs)

    user_msg = (
        f"Compare these two foods for {body.quantity} {body.unit}:\n"
        f"Original: {body.original_food}\n"
        f"Substitute: {body.substitute_food}\n"
        f"Return JSON with nutritional comparison and commentary."
    )

    response = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_msg),
    ])
    
    raw_content = response.content if isinstance(response.content, str) else str(response.content)
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    data = json.loads(cleaned)

    return WhatIfSimulatorResponse(**data)
