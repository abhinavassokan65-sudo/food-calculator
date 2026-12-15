"""Integration tests for HealthLens standalone web server and REST API."""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from starlette.testclient import TestClient

from backend.nutrition import SAMPLE_MEALS
from backend.server import create_app


class WebApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "web_test.db"
        self.old_db_env = os.environ.get("HEALTHLENS_DB_PATH")
        os.environ["HEALTHLENS_DB_PATH"] = str(self.db_path)
        self.app = create_app()
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        if self.old_db_env is None:
            os.environ.pop("HEALTHLENS_DB_PATH", None)
        else:
            os.environ["HEALTHLENS_DB_PATH"] = self.old_db_env
        self.tmp.cleanup()

    def test_frontend_static_and_health(self) -> None:
        res_html = self.client.get("/")
        self.assertEqual(res_html.status_code, 200)
        self.assertIn("HealthLens", res_html.text)

        res_css = self.client.get("/styles.css")
        self.assertEqual(res_css.status_code, 200)

        res_js = self.client.get("/app.js")
        self.assertEqual(res_js.status_code, 200)

        res_health = self.client.get("/api/health")
        self.assertEqual(res_health.status_code, 200)
        self.assertEqual(res_health.json()["status"], "ok")

    def test_profile_meals_checkin_history_and_backup_flow(self) -> None:
        # Upsert profile
        res_prof = self.client.put(
            "/api/profile",
            json={
                "user": "Abhinav",
                "display_name": "Abhinav",
                "height_cm": 175,
                "weight_kg": 70,
                "age": 28,
                "sex": "male",
                "activity": 1.55,
            },
        )
        self.assertEqual(res_prof.status_code, 200)
        self.assertEqual(res_prof.json()["targets"]["bmi"], 22.9)

        # Log a meal
        res_meal = self.client.post(
            "/api/meals",
            json={
                "user": "Abhinav",
                "log_date": "2026-12-15",
                "logged_time": "13:00",
                "meal_type": "Lunch",
                "title": "Chicken & Rice Bowl",
                "calories_kcal": 484,
                "carbs_g": 51,
                "protein_g": 52.8,
                "fat_g": 6.1,
            },
        )
        self.assertEqual(res_meal.status_code, 201)
        meal_id = res_meal.json()["id"]

        res_meals = self.client.get("/api/meals?user=Abhinav&date=2026-12-15")
        self.assertEqual(res_meals.status_code, 200)
        self.assertEqual(len(res_meals.json()["meals"]), 1)
        self.assertEqual(res_meals.json()["totals"]["calories_kcal"], 484.0)

        # Upsert daily check-in
        res_ci = self.client.put(
            "/api/checkins",
            json={
                "user": "Abhinav",
                "log_date": "2026-12-15",
                "weight_kg": 69.8,
                "water_ml": 1500,
                "steps": 7500,
                "mood": "Energized",
                "notes": "Felt strong",
            },
        )
        self.assertEqual(res_ci.status_code, 200)
        self.assertEqual(res_ci.json()["checkin"]["water_ml"], 1500)

        # Check history
        res_hist = self.client.get("/api/history?user=Abhinav&days=30")
        self.assertEqual(res_hist.status_code, 200)
        self.assertEqual(len(res_hist.json()["history"]), 1)

        # Backup & restore
        res_bak = self.client.get("/api/backup?user=Abhinav")
        self.assertEqual(res_bak.status_code, 200)
        backup_json = res_bak.json()
        self.assertEqual(len(backup_json["meal_logs"]), 1)

        res_imp = self.client.post("/api/backup/import?user=Abhinav2", json=backup_json)
        self.assertEqual(res_imp.status_code, 200)
        self.assertEqual(res_imp.json()["imported"]["meals_imported"], 1)

        # Delete meal
        res_del = self.client.delete(f"/api/meals/{meal_id}?user=Abhinav")
        self.assertEqual(res_del.status_code, 200)

    def test_analyze_endpoint_with_mocked_gemini(self) -> None:
        img = Image.new("RGB", (400, 300), color=(16, 185, 129))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")

        sample_json = json.dumps(SAMPLE_MEALS["chicken-rice"])
        dummy_client = SimpleNamespace(
            interactions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(output_text=sample_json, steps=[])
            )
        )

        with patch("backend.gemini_vision.genai.Client", return_value=dummy_client):
            res = self.client.post(
                "/api/analyze",
                headers={"x-gemini-key": "test-key"},
                json={"image_base64": b64_img},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["analysis"]["meal_title"], SAMPLE_MEALS["chicken-rice"]["meal_title"])


if __name__ == "__main__":
    unittest.main()
