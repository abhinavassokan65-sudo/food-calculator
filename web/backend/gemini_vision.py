"""Server-side Gemini Vision nutrition analysis using the Google GenAI Interactions API."""

from __future__ import annotations

import json
from typing import Any, Literal

from google import genai
from pydantic import BaseModel, Field

GEMINI_MODEL = "gemini-4-hydrogen"


class FoodItem(BaseModel):
    name: str = Field(description="Food name, e.g. Steamed White Rice or Grilled Chicken.")
    primary_category: Literal["Carbohydrate", "Protein", "Fat", "Vitamins & Fiber", "Mixed"] = Field(
        description="Main macronutrient/nutrition classification (e.g. rice -> Carbohydrate, chicken -> Protein)."
    )
    estimated_portion: str = Field(description="Estimated serving size, e.g. 1 cup (~160g).")
    calories_kcal: float
    carbs_g: float
    protein_g: float
    fat_g: float
    key_vitamins: list[str] = Field(description="Notable vitamins or minerals in this item.")


class MacroTotals(BaseModel):
    calories_kcal: float
    carbs_g: float
    protein_g: float
    fat_g: float
    carbs_pct: float = Field(description="Percentage of total calories from carbohydrates (0-100).")
    protein_pct: float = Field(description="Percentage of total calories from protein (0-100).")
    fat_pct: float = Field(description="Percentage of total calories from fat (0-100).")
    vitamin_richness_pct: float = Field(description="Overall micronutrient density score 0-100.")


class VitaminEstimate(BaseModel):
    name: str = Field(description="e.g. Vitamin C, Vitamin B6, Iron, Vitamin A")
    amount_estimate: str = Field(description="e.g. 28 mg")
    daily_value_pct: float = Field(description="Estimated % of daily value (0-100+).")
    source_food: str = Field(description="Which food in the photo provides it.")


class FoodAnalysis(BaseModel):
    is_food: bool = Field(description="True if the photo contains food, meal, drink, or edible ingredients.")
    meal_title: str = Field(description="Short descriptive name of the meal.")
    summary_note: str = Field(description="Brief 1-2 sentence nutritional summary of this meal.")
    items: list[FoodItem] = Field(description="Each distinct food item visible on the plate or in the photo.")
    totals: MacroTotals
    vitamins: list[VitaminEstimate] = Field(
        description="Key vitamins and minerals present in the meal with % of adult daily value."
    )


ANALYSIS_PROMPT = (
    "Analyze this uploaded food photo carefully. "
    "Identify every visible food item and classify each item by its primary nutrient role: "
    '- Grains, rice, bread, pasta, potatoes -> "Carbohydrate" '
    '- Meat, chicken, fish, eggs, tofu, paneer, lentils -> "Protein" '
    '- Oils, butter, avocado, nuts -> "Fat" '
    '- Vegetables, leafy greens, fruits -> "Vitamins & Fiber" '
    "Estimate portion sizes, calories, carbohydrates (g), protein (g), fat (g), "
    "macro calorie percentages (carbs_pct + protein_pct + fat_pct = 100), "
    "vitamin richness score (0-100), and key vitamins/minerals with % daily value. "
    "If the image does not show food or drinks, set is_food=false and explain in summary_note."
)


def _extract_output_text(interaction: Any) -> str:
    output_text = getattr(interaction, "output_text", None)
    if output_text:
        return str(output_text).strip()

    texts: list[str] = []
    for step in getattr(interaction, "steps", None) or []:
        if getattr(step, "type", None) == "model_output":
            for content_item in getattr(step, "content", None) or []:
                if getattr(content_item, "type", None) == "text" and getattr(content_item, "text", None):
                    texts.append(str(content_item.text))
    return "\n".join(texts).strip()


def analyze_food_image(
    image_b64: str,
    mime_type: str,
    api_key: str,
    model: str = GEMINI_MODEL,
) -> dict[str, Any]:
    """Send a base64 meal image to Gemini Vision and return validated nutrition JSON."""
    clean_key = api_key.strip()
    if not clean_key:
        raise ValueError("A Gemini API key is required to analyze uploaded meal photos.")

    client = genai.Client(api_key=clean_key)
    interaction = client.interactions.create(
        model=model,
        store=False,
        input=[
            {"type": "text", "text": ANALYSIS_PROMPT},
            {"type": "image", "data": image_b64, "mime_type": mime_type},
        ],
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": FoodAnalysis.model_json_schema(),
        },
    )

    raw_text = _extract_output_text(interaction)
    if not raw_text:
        raise RuntimeError("Empty response received from Gemini Vision API.")

    parsed = FoodAnalysis.model_validate_json(raw_text)
    return json.loads(parsed.model_dump_json())
