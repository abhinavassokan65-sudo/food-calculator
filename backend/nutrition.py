"""Nutrition math, image normalization, and built-in sample meal presets."""

from __future__ import annotations

import base64
import io
from typing import Any

from PIL import Image, ImageOps

SAMPLE_MEALS: dict[str, dict[str, Any]] = {
    "chicken-rice": {
        "is_food": True,
        "meal_title": "Grilled Chicken, Steamed Rice & Broccoli Bowl",
        "summary_note": "Balanced high-protein and carbohydrate meal with vitamin-rich green vegetables.",
        "items": [
            {
                "name": "Steamed White Rice",
                "primary_category": "Carbohydrate",
                "estimated_portion": "1 cup (~160g)",
                "calories_kcal": 205,
                "carbs_g": 45,
                "protein_g": 4.3,
                "fat_g": 0.4,
                "key_vitamins": ["Vitamin B1 (Thiamin)", "Folate", "Selenium"],
            },
            {
                "name": "Grilled Chicken Breast",
                "primary_category": "Protein",
                "estimated_portion": "150g fillet",
                "calories_kcal": 248,
                "carbs_g": 0,
                "protein_g": 46,
                "fat_g": 5.4,
                "key_vitamins": ["Vitamin B6", "Niacin (B3)", "Phosphorus"],
            },
            {
                "name": "Steamed Broccoli Florets",
                "primary_category": "Vitamins & Fiber",
                "estimated_portion": "1 cup (~90g)",
                "calories_kcal": 31,
                "carbs_g": 6,
                "protein_g": 2.5,
                "fat_g": 0.3,
                "key_vitamins": ["Vitamin C", "Vitamin K", "Vitamin A"],
            },
        ],
        "totals": {
            "calories_kcal": 484,
            "carbs_g": 51,
            "protein_g": 52.8,
            "fat_g": 6.1,
            "carbs_pct": 43,
            "protein_pct": 45,
            "fat_pct": 12,
            "vitamin_richness_pct": 78,
        },
        "vitamins": [
            {"name": "Vitamin C", "amount_estimate": "81 mg", "daily_value_pct": 90, "source_food": "Steamed Broccoli"},
            {"name": "Vitamin B6", "amount_estimate": "1.0 mg", "daily_value_pct": 59, "source_food": "Grilled Chicken"},
            {"name": "Niacin (B3)", "amount_estimate": "16 mg", "daily_value_pct": 100, "source_food": "Grilled Chicken"},
            {"name": "Vitamin K", "amount_estimate": "92 mcg", "daily_value_pct": 77, "source_food": "Steamed Broccoli"},
            {"name": "Vitamin A", "amount_estimate": "120 mcg", "daily_value_pct": 13, "source_food": "Steamed Broccoli"},
        ],
    },
    "salmon-salad": {
        "is_food": True,
        "meal_title": "Grilled Salmon, Avocado & Mixed Greens",
        "summary_note": "Rich in lean protein, heart-healthy omega-3 fats, and fat-soluble vitamins.",
        "items": [
            {
                "name": "Grilled Salmon Fillet",
                "primary_category": "Protein",
                "estimated_portion": "140g fillet",
                "calories_kcal": 290,
                "carbs_g": 0,
                "protein_g": 31,
                "fat_g": 18,
                "key_vitamins": ["Vitamin D", "Vitamin B12", "Omega-3"],
            },
            {
                "name": "Sliced Avocado",
                "primary_category": "Fat",
                "estimated_portion": "1/2 medium (~75g)",
                "calories_kcal": 120,
                "carbs_g": 6,
                "protein_g": 1.5,
                "fat_g": 11,
                "key_vitamins": ["Vitamin E", "Potassium", "Folate"],
            },
            {
                "name": "Spinach & Cherry Tomatoes",
                "primary_category": "Vitamins & Fiber",
                "estimated_portion": "2 cups (~100g)",
                "calories_kcal": 30,
                "carbs_g": 5.5,
                "protein_g": 2.2,
                "fat_g": 0.4,
                "key_vitamins": ["Vitamin A", "Vitamin C", "Iron"],
            },
        ],
        "totals": {
            "calories_kcal": 440,
            "carbs_g": 11.5,
            "protein_g": 34.7,
            "fat_g": 29.4,
            "carbs_pct": 10,
            "protein_pct": 31,
            "fat_pct": 59,
            "vitamin_richness_pct": 86,
        },
        "vitamins": [
            {"name": "Vitamin D", "amount_estimate": "14 mcg", "daily_value_pct": 70, "source_food": "Grilled Salmon"},
            {"name": "Vitamin B12", "amount_estimate": "4.5 mcg", "daily_value_pct": 100, "source_food": "Grilled Salmon"},
            {"name": "Vitamin E", "amount_estimate": "2.1 mg", "daily_value_pct": 14, "source_food": "Avocado"},
            {"name": "Vitamin C", "amount_estimate": "24 mg", "daily_value_pct": 27, "source_food": "Spinach & Tomatoes"},
            {"name": "Iron", "amount_estimate": "2.8 mg", "daily_value_pct": 16, "source_food": "Spinach"},
        ],
    },
    "veggie-dal": {
        "is_food": True,
        "meal_title": "Lentil Dal, Basmati Rice & Sautéed Spinach",
        "summary_note": "Plant-based meal pairing complex carbohydrates with lentil protein and iron-rich greens.",
        "items": [
            {
                "name": "Basmati Rice",
                "primary_category": "Carbohydrate",
                "estimated_portion": "1 cup (~155g)",
                "calories_kcal": 200,
                "carbs_g": 44,
                "protein_g": 4.1,
                "fat_g": 0.5,
                "key_vitamins": ["Vitamin B1", "Vitamin B6"],
            },
            {
                "name": "Yellow Lentil Dal",
                "primary_category": "Protein",
                "estimated_portion": "1 bowl (~200g)",
                "calories_kcal": 220,
                "carbs_g": 32,
                "protein_g": 14,
                "fat_g": 4,
                "key_vitamins": ["Folate (B9)", "Iron", "Potassium"],
            },
            {
                "name": "Sautéed Spinach & Spices",
                "primary_category": "Vitamins & Fiber",
                "estimated_portion": "1 cup (~90g)",
                "calories_kcal": 55,
                "carbs_g": 4,
                "protein_g": 2.8,
                "fat_g": 3,
                "key_vitamins": ["Vitamin A", "Vitamin K", "Vitamin C"],
            },
        ],
        "totals": {
            "calories_kcal": 475,
            "carbs_g": 80,
            "protein_g": 20.9,
            "fat_g": 7.5,
            "carbs_pct": 68,
            "protein_pct": 18,
            "fat_pct": 14,
            "vitamin_richness_pct": 82,
        },
        "vitamins": [
            {"name": "Folate (B9)", "amount_estimate": "180 mcg", "daily_value_pct": 45, "source_food": "Yellow Lentil Dal"},
            {"name": "Vitamin A", "amount_estimate": "420 mcg", "daily_value_pct": 47, "source_food": "Spinach"},
            {"name": "Iron", "amount_estimate": "4.6 mg", "daily_value_pct": 26, "source_food": "Dal & Spinach"},
            {"name": "Vitamin C", "amount_estimate": "18 mg", "daily_value_pct": 20, "source_food": "Spinach & Tomatoes"},
        ],
    },
}

SAMPLE_MEAL_LABELS: dict[str, str] = {
    "chicken-rice": "Chicken & Rice Bowl",
    "salmon-salad": "Salmon & Avocado Salad",
    "veggie-dal": "Dal, Rice & Greens",
}


def calculate_daily_targets(
    height_cm: float,
    weight_kg: float,
    age: int = 28,
    sex: str = "neutral",
    activity: float = 1.55,
) -> dict[str, Any]:
    """Compute BMI, daily calorie budget, macro targets, hydration, and vitamin needs."""
    height_m = height_cm / 100.0
    bmi = round(weight_kg / (height_m * height_m), 1)

    if bmi < 18.5:
        bmi_category = "Underweight"
    elif bmi < 25:
        bmi_category = "Healthy Weight"
    elif bmi < 30:
        bmi_category = "Overweight"
    else:
        bmi_category = "Obese"

    sex_offset = 5 if sex == "male" else -161 if sex == "female" else -78
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + sex_offset
    daily_calories = max(1200, round(bmr * activity))

    protein_grams = round(max(weight_kg * 1.1, (daily_calories * 0.22) / 4))
    fat_grams = round((daily_calories * 0.28) / 9)
    remaining_cal = max(400, daily_calories - protein_grams * 4 - fat_grams * 9)
    carbs_grams = round(remaining_cal / 4)
    water_ml = max(1500, round((weight_kg * 35) / 100) * 100)

    vitamins = [
        {"name": "Vitamin C", "target": "90 mg" if sex == "male" else "75–85 mg"},
        {"name": "Vitamin D", "target": "15 mcg (600 IU)"},
        {"name": "Vitamin A", "target": "900 mcg" if sex == "male" else "700–800 mcg"},
        {"name": "Vitamin B6", "target": "1.3 mg"},
        {"name": "Vitamin B12", "target": "2.4 mcg"},
        {"name": "Folate (B9)", "target": "400 mcg"},
        {"name": "Iron", "target": "18 mg" if sex == "female" else "8–12 mg"},
        {"name": "Calcium", "target": "1,000 mg"},
    ]

    return {
        "bmi": bmi,
        "bmi_category": bmi_category,
        "daily_calories": daily_calories,
        "carbs_grams": carbs_grams,
        "protein_grams": protein_grams,
        "fat_grams": fat_grams,
        "water_ml": water_ml,
        "vitamins": vitamins,
    }


def compute_personal_comparison(totals: dict[str, Any], targets: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare a meal's macros against a user's daily nutrition targets."""
    cal = float(totals.get("calories_kcal", 0))
    carbs = float(totals.get("carbs_g", 0))
    protein = float(totals.get("protein_g", 0))
    fat = float(totals.get("fat_g", 0))

    return [
        {
            "label": "Calories Covered",
            "pct": round((cal / targets["daily_calories"]) * 100) if targets["daily_calories"] else 0,
            "sub": f"{round(cal)} / {targets['daily_calories']} kcal",
        },
        {
            "label": "Carbs Covered",
            "pct": round((carbs / targets["carbs_grams"]) * 100) if targets["carbs_grams"] else 0,
            "sub": f"{carbs:.1f}g / {targets['carbs_grams']}g",
        },
        {
            "label": "Protein Covered",
            "pct": round((protein / targets["protein_grams"]) * 100) if targets["protein_grams"] else 0,
            "sub": f"{protein:.1f}g / {targets['protein_grams']}g",
        },
        {
            "label": "Fat Covered",
            "pct": round((fat / targets["fat_grams"]) * 100) if targets["fat_grams"] else 0,
            "sub": f"{fat:.1f}g / {targets['fat_grams']}g",
        },
    ]


def normalize_image_bytes(raw_bytes: bytes, max_dim: int = 1280) -> tuple[bytes, str, str]:
    """Decode, auto-orient, resize, and re-encode an uploaded food photo as JPEG."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        oriented = ImageOps.exif_transpose(img)
        if oriented.mode not in ("RGB", "L"):
            rgb_img = oriented.convert("RGB")
        elif oriented.mode == "L":
            rgb_img = oriented.convert("RGB")
        else:
            rgb_img = oriented

        width, height = rgb_img.size
        if width > max_dim or height > max_dim:
            scale = max_dim / max(width, height)
            rgb_img = rgb_img.resize(
                (max(1, round(width * scale)), max(1, round(height * scale))),
                Image.Resampling.LANCZOS,
            )

        out = io.BytesIO()
        rgb_img.save(out, format="JPEG", quality=86, optimize=True)
        jpeg_bytes = out.getvalue()

    b64_data = base64.b64encode(jpeg_bytes).decode("utf-8")
    return jpeg_bytes, b64_data, "image/jpeg"
