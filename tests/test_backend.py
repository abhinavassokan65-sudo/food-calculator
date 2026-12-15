"""Unit tests for HealthLens backend modules."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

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
    upsert_daily_checkin,
    upsert_profile,
)
from backend.gemini_vision import analyze_food_image
from backend.nutrition import (
    SAMPLE_MEALS,
    calculate_daily_targets,
    compute_personal_comparison,
    normalize_image_bytes,
)


class NutritionTests(unittest.TestCase):
    def test_calculate_daily_targets_and_comparison(self) -> None:
        targets = calculate_daily_targets(height_cm=175, weight_kg=70, age=30, sex="male", activity=1.55)
        self.assertEqual(targets["bmi"], 22.9)
        self.assertEqual(targets["bmi_category"], "Healthy Weight")
        self.assertGreaterEqual(targets["daily_calories"], 2000)
        self.assertEqual(len(targets["vitamins"]), 8)

        comparison = compute_personal_comparison(SAMPLE_MEALS["chicken-rice"]["totals"], targets)
        self.assertEqual(len(comparison), 4)
        self.assertGreater(comparison[0]["pct"], 0)

    def test_normalize_image_bytes_resizes_large_image(self) -> None:
        img = Image.new("RGBA", (2400, 1200), color=(16, 185, 129, 255))
        buf = io.BytesIO()
        img.save(buf, format="PNG")

        jpeg_bytes, b64_data, mime_type = normalize_image_bytes(buf.getvalue(), max_dim=1280)
        self.assertEqual(mime_type, "image/jpeg")
        self.assertTrue(len(b64_data) > 0)

        with Image.open(io.BytesIO(jpeg_bytes)) as resized:
            self.assertEqual(resized.size, (1280, 640))
            self.assertEqual(resized.mode, "RGB")


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_healthlens.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_profile_meal_checkin_history_and_backup(self) -> None:
        profile = upsert_profile(
            user_key="Alice Smith",
            display_name="Alice Smith",
            height_cm=168,
            weight_kg=62,
            age=29,
            sex="female",
            activity=1.375,
            db_path=self.db_path,
        )
        self.assertEqual(profile["user_key"], "alice-smith")
        self.assertEqual(len(list_profiles(self.db_path)), 1)
        self.assertIsNotNone(get_profile("Alice Smith", db_path=self.db_path))

        meal_id = add_meal_log(
            user_key="alice-smith",
            log_date="2026-12-14",
            logged_time="12:30",
            title="Chicken & Rice Bowl",
            calories_kcal=484,
            carbs_g=51,
            protein_g=52.8,
            fat_g=6.1,
            meal_type="Lunch",
            vitamin_richness_pct=78,
            items=SAMPLE_MEALS["chicken-rice"]["items"],
            vitamins=SAMPLE_MEALS["chicken-rice"]["vitamins"],
            db_path=self.db_path,
        )
        add_meal_log(
            user_key="alice-smith",
            log_date="2026-12-15",
            logged_time="08:15",
            title="Oats & Berries",
            calories_kcal=340,
            carbs_g=54,
            protein_g=12,
            fat_g=7,
            meal_type="Breakfast",
            db_path=self.db_path,
        )
        upsert_daily_checkin(
            user_key="alice-smith",
            log_date="2026-12-15",
            weight_kg=61.6,
            water_ml=1750,
            steps=8400,
            mood="Energized",
            notes="Morning walk",
            db_path=self.db_path,
        )

        meals_today = get_meals_for_date("alice-smith", "2026-12-15", db_path=self.db_path)
        self.assertEqual(len(meals_today), 1)
        self.assertEqual(meals_today[0]["title"], "Oats & Berries")

        checkin = get_daily_checkin("alice-smith", "2026-12-15", db_path=self.db_path)
        self.assertEqual(checkin["water_ml"], 1750)
        self.assertEqual(checkin["weight_kg"], 61.6)

        history = get_daily_progress_history(
            "alice-smith", days=7, reference_date="2026-12-15", db_path=self.db_path
        )
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["log_date"], "2026-12-14")
        self.assertEqual(history[1]["calories_kcal"], 340.0)

        self.assertEqual(get_streak_days("alice-smith", today_iso="2026-12-15", db_path=self.db_path), 2)

        backup = export_user_data("alice-smith", db_path=self.db_path)
        self.assertEqual(len(backup["meal_logs"]), 2)

        # Delete & clear
        self.assertTrue(delete_meal_log(meal_id, "alice-smith", db_path=self.db_path))
        self.assertEqual(clear_meals_for_date("alice-smith", "2026-12-15", db_path=self.db_path), 1)

        # Restore into fresh profile
        stats = import_user_data("alice-restored", backup, db_path=self.db_path)
        self.assertEqual(stats["profile_restored"], 1)
        self.assertEqual(stats["meals_imported"], 2)
        self.assertEqual(stats["checkins_imported"], 1)


class GeminiVisionTests(unittest.TestCase):
    def test_analyze_food_image_parses_structured_output(self) -> None:
        sample_json = json.dumps(SAMPLE_MEALS["chicken-rice"])

        class DummyInteractions:
            def create(self, **kwargs):
                self.kwargs = kwargs
                return SimpleNamespace(output_text=sample_json, steps=[])

        dummy_interactions = DummyInteractions()
        dummy_client = SimpleNamespace(interactions=dummy_interactions)

        with patch("backend.gemini_vision.genai.Client", return_value=dummy_client) as mock_client:
            result = analyze_food_image("ZmFrZQ==", "image/jpeg", api_key="test-key")

        mock_client.assert_called_once_with(api_key="test-key")
        self.assertEqual(dummy_interactions.kwargs["model"], "gemini-4-hydrogen")
        self.assertEqual(result["meal_title"], SAMPLE_MEALS["chicken-rice"]["meal_title"])
        self.assertEqual(len(result["items"]), 3)


class StreamlitUiTests(unittest.TestCase):
    def test_end_to_end_profile_sample_meal_and_daily_progress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "ui_smoke.db"
            old_env = os.environ.get("HEALTHLENS_DB_PATH")
            os.environ["HEALTHLENS_DB_PATH"] = str(db_file)
            try:
                app_path = str(Path(__file__).resolve().parent.parent / "app.py")
                at = AppTest.from_file(app_path, default_timeout=20)
                at.run()
                self.assertFalse(at.exception, f"Initial render failed: {at.exception}")

                # Save Body Profile
                save_profile_btn = [b for b in at.button if b.label == "Save Height & Weight Targets"][0]
                save_profile_btn.click().run()
                self.assertFalse(at.exception, f"Profile save failed: {at.exception}")
                self.assertIsNotNone(get_profile("me", db_path=db_file))

                # Preview a Sample Meal
                sample_btn = [b for b in at.button if b.key == "sample_chicken-rice"][0]
                sample_btn.click().run()
                self.assertFalse(at.exception, f"Sample meal preview failed: {at.exception}")

                # Log Sample Meal to today's progress
                log_btn = [b for b in at.button if b.label == "+ Save to Log"][0]
                log_btn.click().run()
                self.assertFalse(at.exception, f"Logging meal failed: {at.exception}")

                today_meals = get_meals_for_date("me", date.today().isoformat(), db_path=db_file)
                self.assertEqual(len(today_meals), 1)
                self.assertEqual(today_meals[0]["title"], SAMPLE_MEALS["chicken-rice"]["meal_title"])

                # Add +250 ml water in Today's Progress tab
                water_btn = [b for b in at.button if "250 ml Water Glass" in b.label][0]
                water_btn.click().run()
                self.assertFalse(at.exception, f"Water check-in failed: {at.exception}")

                checkin = get_daily_checkin("me", date.today().isoformat(), db_path=db_file)
                self.assertIsNotNone(checkin)
                self.assertEqual(checkin["water_ml"], 250)
            finally:
                if old_env is None:
                    os.environ.pop("HEALTHLENS_DB_PATH", None)
                else:
                    os.environ["HEALTHLENS_DB_PATH"] = old_env


if __name__ == "__main__":
    unittest.main()
