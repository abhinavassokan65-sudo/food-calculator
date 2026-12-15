"""Starlette REST API and static website server for HealthLens."""

from __future__ import annotations

import base64
import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from backend.database import (
    add_meal_log,
    clear_meals_for_date,
    delete_meal_log,
    export_user_data,
    get_daily_checkin,
    get_daily_progress_history,
    get_meals_for_date,
    get_profile,
    get_streak_days,
    import_user_data,
    init_db,
    list_profiles,
    normalize_user_key,
    upsert_daily_checkin,
    upsert_profile,
)
from backend.gemini_vision import analyze_food_image
from backend.nutrition import (
    SAMPLE_MEAL_LABELS,
    SAMPLE_MEALS,
    calculate_daily_targets,
    normalize_image_bytes,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def _error(message: str, status_code: int = 400) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status_code)


def _user_from_request(request: Request, body: dict[str, Any] | None = None) -> str:
    raw = (
        (body.get("user") if body else None)
        or request.query_params.get("user")
        or "me"
    )
    return normalize_user_key(str(raw))


def _targets_for_profile(profile: dict[str, Any] | None) -> dict[str, Any] | None:
    if not profile:
        return None
    return calculate_daily_targets(
        height_cm=float(profile["height_cm"]),
        weight_kg=float(profile["weight_kg"]),
        age=int(profile["age"]),
        sex=str(profile["sex"]),
        activity=float(profile["activity"]),
    )


async def health(request: Request) -> JSONResponse:
    has_server_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    return JSONResponse({"status": "ok", "has_server_api_key": has_server_key})


async def api_list_profiles(request: Request) -> JSONResponse:
    return JSONResponse({"profiles": list_profiles()})


async def api_get_profile(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    profile = get_profile(user_key)
    return JSONResponse({"user_key": user_key, "profile": profile, "targets": _targets_for_profile(profile)})


async def api_upsert_profile(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return _error("Invalid JSON payload.")

    user_key = _user_from_request(request, body)
    display_name = str(body.get("display_name") or body.get("user") or "Me").strip() or "Me"

    try:
        height_cm = float(body["height_cm"])
        weight_kg = float(body["weight_kg"])
    except (KeyError, TypeError, ValueError):
        return _error("height_cm and weight_kg are required numbers.")

    if not (80 <= height_cm <= 260):
        return _error("Please enter a valid height (80–260 cm).")
    if not (25 <= weight_kg <= 300):
        return _error("Please enter a valid weight (25–300 kg).")

    age = int(body.get("age", 28))
    sex = str(body.get("sex", "neutral"))
    if sex not in ("male", "female", "neutral"):
        sex = "neutral"
    activity = float(body.get("activity", 1.55))
    unit_system = str(body.get("unit_system", "metric"))

    profile = upsert_profile(
        user_key=user_key,
        display_name=display_name,
        height_cm=height_cm,
        weight_kg=weight_kg,
        age=age,
        sex=sex,
        activity=activity,
        unit_system=unit_system,
    )
    return JSONResponse({"profile": profile, "targets": _targets_for_profile(profile)})


async def api_samples(request: Request) -> JSONResponse:
    return JSONResponse({"labels": SAMPLE_MEAL_LABELS, "samples": SAMPLE_MEALS})


async def api_analyze(request: Request) -> JSONResponse:
    header_key = request.headers.get("x-gemini-key", "").strip()
    server_key = os.environ.get("GEMINI_API_KEY", "").strip()
    api_key = header_key or server_key
    if not api_key:
        return _error("Gemini API key is required. Add one in API Key Setup or set GEMINI_API_KEY on the server.", 401)

    content_type = request.headers.get("content-type", "")
    raw_bytes: bytes | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("image")
        if upload is None:
            return _error("Missing 'image' file in form data.")
        raw_bytes = await upload.read()
    else:
        try:
            body = await request.json()
        except Exception:
            return _error("Invalid JSON payload.")
        b64_input = str(body.get("image_base64") or "").strip()
        if not b64_input:
            return _error("image_base64 is required.")
        if "," in b64_input and b64_input.startswith("data:"):
            b64_input = b64_input.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(b64_input)
        except Exception:
            return _error("Invalid base64 image data.")

    try:
        _, norm_b64, mime_type = normalize_image_bytes(raw_bytes)
    except Exception as exc:
        return _error(f"Could not decode uploaded image: {exc}")

    try:
        analysis = analyze_food_image(norm_b64, mime_type, api_key)
    except Exception as exc:
        return _error(f"Gemini Vision analysis failed: {exc}", 502)

    return JSONResponse({"analysis": analysis})


async def api_get_meals(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    log_date = request.query_params.get("date") or date.today().isoformat()
    meals = get_meals_for_date(user_key, log_date)
    profile = get_profile(user_key)
    totals = {
        "calories_kcal": round(sum(float(m["calories_kcal"]) for m in meals), 1),
        "carbs_g": round(sum(float(m["carbs_g"]) for m in meals), 1),
        "protein_g": round(sum(float(m["protein_g"]) for m in meals), 1),
        "fat_g": round(sum(float(m["fat_g"]) for m in meals), 1),
    }
    return JSONResponse(
        {
            "date": log_date,
            "meals": meals,
            "totals": totals,
            "targets": _targets_for_profile(profile),
        }
    )


async def api_add_meal(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return _error("Invalid JSON payload.")

    user_key = _user_from_request(request, body)
    title = str(body.get("title") or "").strip()
    if not title:
        return _error("Meal title is required.")

    log_date = str(body.get("log_date") or date.today().isoformat())
    logged_time = str(body.get("logged_time") or datetime.now().strftime("%H:%M"))

    try:
        calories_kcal = float(body.get("calories_kcal", 0))
        carbs_g = float(body.get("carbs_g", 0))
        protein_g = float(body.get("protein_g", 0))
        fat_g = float(body.get("fat_g", 0))
        vitamin_richness_pct = float(body.get("vitamin_richness_pct", 0))
    except (TypeError, ValueError):
        return _error("Nutrition values must be numeric.")

    meal_id = add_meal_log(
        user_key=user_key,
        log_date=log_date,
        logged_time=logged_time,
        title=title,
        calories_kcal=calories_kcal,
        carbs_g=carbs_g,
        protein_g=protein_g,
        fat_g=fat_g,
        meal_type=str(body.get("meal_type") or "Meal"),
        summary_note=str(body.get("summary_note") or ""),
        vitamin_richness_pct=vitamin_richness_pct,
        items=body.get("items") or [],
        vitamins=body.get("vitamins") or [],
        source=str(body.get("source") or "ai_scan"),
    )
    return JSONResponse({"id": meal_id, "log_date": log_date}, status_code=201)


async def api_delete_meal(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    meal_id = int(request.path_params["meal_id"])
    deleted = delete_meal_log(meal_id, user_key)
    if not deleted:
        return _error("Meal not found.", 404)
    return JSONResponse({"deleted": True, "id": meal_id})


async def api_clear_meals(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    log_date = request.query_params.get("date") or date.today().isoformat()
    count = clear_meals_for_date(user_key, log_date)
    return JSONResponse({"cleared": count, "date": log_date})


async def api_get_checkin(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    log_date = request.query_params.get("date") or date.today().isoformat()
    checkin = get_daily_checkin(user_key, log_date)
    return JSONResponse({"date": log_date, "checkin": checkin})


async def api_upsert_checkin(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return _error("Invalid JSON payload.")

    user_key = _user_from_request(request, body)
    log_date = str(body.get("log_date") or date.today().isoformat())

    weight_raw = body.get("weight_kg")
    weight_kg = float(weight_raw) if weight_raw not in (None, "") else None
    water_ml = int(body.get("water_ml", 0) or 0)
    steps = int(body.get("steps", 0) or 0)

    checkin = upsert_daily_checkin(
        user_key=user_key,
        log_date=log_date,
        weight_kg=weight_kg,
        water_ml=max(0, water_ml),
        steps=max(0, steps),
        mood=str(body.get("mood") or ""),
        notes=str(body.get("notes") or ""),
    )
    return JSONResponse({"checkin": checkin})


async def api_history(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    days_param = request.query_params.get("days", "30")
    days = None if days_param in ("all", "null", "") else int(days_param)
    history = get_daily_progress_history(user_key, days=days)
    streak = get_streak_days(user_key, today_iso=date.today().isoformat())
    profile = get_profile(user_key)
    return JSONResponse(
        {
            "history": history,
            "streak": streak,
            "targets": _targets_for_profile(profile),
        }
    )


async def api_export_backup(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    payload = export_user_data(user_key)
    return JSONResponse(
        payload,
        headers={
            "Content-Disposition": f'attachment; filename="healthlens-{user_key}-{date.today().isoformat()}.json"'
        },
    )


async def api_import_backup(request: Request) -> JSONResponse:
    user_key = _user_from_request(request)
    try:
        payload = await request.json()
    except Exception:
        return _error("Invalid backup JSON.")
    stats = import_user_data(user_key, payload)
    return JSONResponse({"imported": stats})


def create_app() -> Starlette:
    """Create and configure the Starlette application."""
    init_db()
    routes = [
        Route("/api/health", health, methods=["GET"]),
        Route("/api/profiles", api_list_profiles, methods=["GET"]),
        Route("/api/profile", api_get_profile, methods=["GET"]),
        Route("/api/profile", api_upsert_profile, methods=["PUT"]),
        Route("/api/samples", api_samples, methods=["GET"]),
        Route("/api/analyze", api_analyze, methods=["POST"]),
        Route("/api/meals", api_get_meals, methods=["GET"]),
        Route("/api/meals", api_add_meal, methods=["POST"]),
        Route("/api/meals", api_clear_meals, methods=["DELETE"]),
        Route("/api/meals/{meal_id:int}", api_delete_meal, methods=["DELETE"]),
        Route("/api/checkins", api_get_checkin, methods=["GET"]),
        Route("/api/checkins", api_upsert_checkin, methods=["PUT"]),
        Route("/api/history", api_history, methods=["GET"]),
        Route("/api/backup", api_export_backup, methods=["GET"]),
        Route("/api/backup/import", api_import_backup, methods=["POST"]),
    ]

    if FRONTEND_DIR.exists():
        routes.append(Mount("/", app=StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend"))

    app = Starlette(routes=routes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()
