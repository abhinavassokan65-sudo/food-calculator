"""HealthLens — Streamlit Health & Meal Nutrition Scanner with SQLite Backend."""

from __future__ import annotations

import html
import json
import os
from datetime import date, datetime
from typing import Any

import altair as alt
import pandas as pd
import streamlit as st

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
    compute_personal_comparison,
    normalize_image_bytes,
)

st.set_page_config(
    page_title="HealthLens — Daily Nutrition & Progress Tracker",
    page_icon="🥗",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize SQLite schema on startup
init_db()


def _inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        .hl-hero {
            background: linear-gradient(135deg, #0c6e53 0%, #0369a1 100%);
            color: #ffffff;
            border-radius: 16px;
            padding: 1.35rem 1.6rem;
            margin-bottom: 1rem;
            box-shadow: 0 8px 24px rgba(17, 36, 32, 0.08);
        }
        .hl-badge {
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
            background: rgba(255, 255, 255, 0.18);
            color: #ffffff;
            margin-bottom: 0.45rem;
        }
        .hl-hero h1 {
            margin: 0 0 0.35rem 0;
            font-size: 1.65rem;
            line-height: 1.25;
            color: #ffffff;
        }
        .hl-hero p {
            margin: 0;
            color: rgba(255, 255, 255, 0.92);
            font-size: 0.94rem;
        }
        .hl-card {
            background: #ffffff;
            border: 1px solid #d7e4e0;
            border-radius: 14px;
            padding: 1rem 1.1rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 4px 14px rgba(17, 36, 32, 0.04);
        }
        .hl-item-card {
            background: #ffffff;
            border: 1px solid #d7e4e0;
            border-radius: 12px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.65rem;
        }
        .hl-item-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            margin-bottom: 0.25rem;
        }
        .hl-item-name {
            font-weight: 700;
            font-size: 0.95rem;
            color: #112420;
        }
        .hl-cat-badge {
            font-size: 0.72rem;
            font-weight: 700;
            padding: 0.16rem 0.52rem;
            border-radius: 999px;
            white-space: nowrap;
        }
        .cat-Carbohydrate { background: #fef3c7; color: #92400e; }
        .cat-Protein { background: #d1fae5; color: #065f46; }
        .cat-Fat { background: #e0e7ff; color: #3730a3; }
        .cat-Vitamins { background: #e0f2fe; color: #075985; }
        .cat-Mixed { background: #f3f4f6; color: #374151; }
        .hl-muted {
            color: #4b635d;
            font-size: 0.82rem;
        }
        .hl-macros-line {
            font-size: 0.82rem;
            font-weight: 600;
            color: #112420;
            margin: 0.2rem 0;
        }
        .hl-vit-chip {
            display: inline-block;
            font-size: 0.76rem;
            padding: 0.24rem 0.6rem;
            border-radius: 999px;
            background: #eef5f3;
            border: 1px solid #d7e4e0;
            color: #112420;
            margin: 0.18rem 0.25rem 0.18rem 0;
        }
        .hl-target-tile {
            background: #eef5f3;
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            border-left: 4px solid #0f9f74;
            margin-bottom: 0.5rem;
        }
        .hl-target-cal { border-left-color: #0284c7; }
        .hl-target-carb { border-left-color: #f59e0b; }
        .hl-target-prot { border-left-color: #10b981; }
        .hl-target-fat { border-left-color: #6366f1; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _category_css_class(category: str) -> str:
    if category.startswith("Carbohydrate"):
        return "cat-Carbohydrate"
    if category.startswith("Protein"):
        return "cat-Protein"
    if category.startswith("Fat"):
        return "cat-Fat"
    if category.startswith("Vitamins"):
        return "cat-Vitamins"
    return "cat-Mixed"


def _resolve_server_api_key() -> str:
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if secret_key:
            return str(secret_key).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


def _get_active_api_key() -> tuple[str, str]:
    session_key = st.session_state.get("custom_gemini_api_key", "").strip()
    if session_key:
        return session_key, "session"
    server_key = _resolve_server_api_key()
    if server_key:
        return server_key, "server"
    return "", "none"


def _render_sidebar(user_key: str) -> str:
    st.sidebar.markdown("## 🥗 HealthLens")
    st.sidebar.caption("Meal Scanner & Daily Progress Backend")

    existing_profiles = list_profiles()
    known_names = [p["display_name"] for p in existing_profiles]

    if "active_profile_name" not in st.session_state:
        st.session_state["active_profile_name"] = known_names[0] if known_names else "Me"

    with st.sidebar.expander("👤 Profile Workspace", expanded=True):
        if known_names:
            options = known_names + ["+ Create / Switch Profile"]
            current_choice = (
                st.session_state["active_profile_name"]
                if st.session_state["active_profile_name"] in known_names
                else "+ Create / Switch Profile"
            )
            picked = st.selectbox("Saved Profiles", options=options, index=options.index(current_choice))
            if picked == "+ Create / Switch Profile":
                new_name = st.text_input("Profile Name", value="Me", key="new_profile_name_input")
                if new_name.strip():
                    st.session_state["active_profile_name"] = new_name.strip()
            else:
                st.session_state["active_profile_name"] = picked
        else:
            typed_name = st.text_input(
                "Your Profile Name",
                value=st.session_state["active_profile_name"],
                help="Separates your saved targets and daily logs in the backend database.",
            )
            if typed_name.strip():
                st.session_state["active_profile_name"] = typed_name.strip()

    active_name = st.session_state["active_profile_name"]
    active_key = normalize_user_key(active_name)

    today_iso = date.today().isoformat()
    streak = get_streak_days(active_key, today_iso=today_iso)
    today_meals = get_meals_for_date(active_key, today_iso)
    today_cal = sum(float(m["calories_kcal"]) for m in today_meals)

    col_a, col_b = st.sidebar.columns(2)
    col_a.metric("Streak", f"{streak}d")
    col_b.metric("Today", f"{round(today_cal)} kcal")

    st.sidebar.divider()
    st.sidebar.markdown("### 🔑 Gemini Vision API")
    api_key, source = _get_active_api_key()
    if source == "server":
        st.sidebar.success("Server API key configured")
    elif source == "session":
        st.sidebar.success("Session API key active")
    else:
        st.sidebar.info("No API key set — Sample Meals work right away!")

    custom_key = st.sidebar.text_input(
        "Gemini API Key (optional override)",
        value=st.session_state.get("custom_gemini_api_key", ""),
        type="password",
        placeholder="AIza...",
        help="Get a free key from Google AI Studio or set GEMINI_API_KEY in Streamlit Secrets.",
    )
    st.session_state["custom_gemini_api_key"] = custom_key

    st.sidebar.divider()
    with st.sidebar.expander("💾 Backup & Restore"):
        st.caption(
            "Download your profile, meals, and daily check-ins as JSON. "
            "Useful when redeploying on Streamlit Community Cloud."
        )
        backup_payload = export_user_data(active_key)
        st.download_button(
            "Download JSON Backup",
            data=json.dumps(backup_payload, indent=2),
            file_name=f"healthlens-{active_key}-{today_iso}.json",
            mime="application/json",
            width="stretch",
        )
        uploaded_backup = st.file_uploader("Restore JSON Backup", type=["json"], key="restore_json_uploader")
        if uploaded_backup is not None and st.button("Import Backup", width="stretch"):
            try:
                parsed_backup = json.loads(uploaded_backup.getvalue().decode("utf-8"))
                stats = import_user_data(active_key, parsed_backup)
                st.success(
                    f"Restored {stats['meals_imported']} meals and {stats['checkins_imported']} check-ins."
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Invalid backup file: {exc}")

    return active_key


def _render_body_profile_section(user_key: str, display_name: str) -> dict[str, Any] | None:
    profile = get_profile(user_key)
    editing_key = f"editing_profile_{user_key}"
    if editing_key not in st.session_state:
        st.session_state[editing_key] = profile is None

    st.subheader("1. Your Body Profile")
    if profile and not st.session_state[editing_key]:
        targets = calculate_daily_targets(
            height_cm=profile["height_cm"],
            weight_kg=profile["weight_kg"],
            age=profile["age"],
            sex=profile["sex"],
            activity=profile["activity"],
        )
        top_left, top_right = st.columns([3, 1])
        with top_left:
            st.markdown(
                f"**{html.escape(profile['display_name'])}** · "
                f"{round(profile['height_cm'])} cm · {profile['weight_kg']:.1f} kg  \n"
                f"BMI **{targets['bmi']}** ({targets['bmi_category']})"
            )
        with top_right:
            if st.button("Edit", key="edit_profile_btn", width="stretch"):
                st.session_state[editing_key] = True
                st.rerun()

        c1, c2 = st.columns(2)
        c1.markdown(
            f"<div class='hl-target-tile hl-target-cal'><div class='hl-muted'>Daily Calories</div>"
            f"<strong>{targets['daily_calories']:,}</strong> <span class='hl-muted'>kcal</span></div>",
            unsafe_allow_html=True,
        )
        c2.markdown(
            f"<div class='hl-target-tile hl-target-carb'><div class='hl-muted'>Carbohydrates</div>"
            f"<strong>{targets['carbs_grams']}g</strong> <span class='hl-muted'>/ day</span></div>",
            unsafe_allow_html=True,
        )
        c3, c4 = st.columns(2)
        c3.markdown(
            f"<div class='hl-target-tile hl-target-prot'><div class='hl-muted'>Protein</div>"
            f"<strong>{targets['protein_grams']}g</strong> <span class='hl-muted'>/ day</span></div>",
            unsafe_allow_html=True,
        )
        c4.markdown(
            f"<div class='hl-target-tile hl-target-fat'><div class='hl-muted'>Healthy Fat</div>"
            f"<strong>{targets['fat_grams']}g</strong> <span class='hl-muted'>/ day</span></div>",
            unsafe_allow_html=True,
        )

        with st.expander("Daily Vitamin & Hydration Targets"):
            st.caption(f"Daily Water Target: **{targets['water_ml']:,} ml**")
            chips_html = "".join(
                f"<span class='hl-vit-chip'><strong>{html.escape(v['name'])}:</strong> {html.escape(v['target'])}</span>"
                for v in targets["vitamins"]
            )
            st.markdown(chips_html, unsafe_allow_html=True)

        return targets

    st.caption("Saved in the backend database — enter once, update anytime.")
    default_unit = "Imperial (ft-in / lbs)" if (profile and profile.get("unit_system") == "imperial") else "Metric (cm / kg)"
    unit_choice = st.radio(
        "Measurement Units",
        options=["Metric (cm / kg)", "Imperial (ft-in / lbs)"],
        index=0 if default_unit.startswith("Metric") else 1,
        horizontal=True,
    )

    with st.form("profile_form"):
        if unit_choice.startswith("Metric"):
            col1, col2 = st.columns(2)
            height_cm = col1.number_input(
                "Height (cm)",
                min_value=80.0,
                max_value=260.0,
                value=float(profile["height_cm"]) if profile else 172.0,
                step=0.5,
            )
            weight_kg = col2.number_input(
                "Weight (kg)",
                min_value=25.0,
                max_value=300.0,
                value=float(profile["weight_kg"]) if profile else 68.0,
                step=0.5,
            )
            unit_system = "metric"
        else:
            default_total_in = round((profile["height_cm"] if profile else 172.0) / 2.54)
            default_ft = int(default_total_in // 12)
            default_in = int(default_total_in % 12)
            default_lbs = round((profile["weight_kg"] if profile else 68.0) / 0.45359237, 1)

            c1, c2, c3 = st.columns(3)
            ft = c1.number_input("Height (ft)", min_value=2, max_value=8, value=default_ft, step=1)
            inches = c2.number_input("Inches", min_value=0, max_value=11, value=default_in, step=1)
            lbs = c3.number_input("Weight (lbs)", min_value=55.0, max_value=660.0, value=float(default_lbs), step=1.0)
            height_cm = (ft * 12 + inches) * 2.54
            weight_kg = lbs * 0.45359237
            unit_system = "imperial"

        c_age, c_sex, c_act = st.columns(3)
        age = c_age.number_input("Age", min_value=10, max_value=110, value=int(profile["age"]) if profile else 28, step=1)
        sex_options = ["neutral", "male", "female"]
        sex_labels = {"neutral": "Average", "male": "Male", "female": "Female"}
        default_sex = profile["sex"] if profile and profile["sex"] in sex_options else "neutral"
        sex = c_sex.selectbox("Sex", options=sex_options, index=sex_options.index(default_sex), format_func=lambda s: sex_labels[s])

        act_options = [1.2, 1.375, 1.55, 1.725]
        act_labels = {1.2: "Sedentary", 1.375: "Light", 1.55: "Moderate", 1.725: "Active"}
        default_act = float(profile["activity"]) if profile and float(profile["activity"]) in act_options else 1.55
        activity = c_act.selectbox(
            "Activity",
            options=act_options,
            index=act_options.index(default_act),
            format_func=lambda a: act_labels[a],
        )

        submitted = st.form_submit_button("Save Height & Weight Targets", type="primary", width="stretch")
        if submitted:
            if not (80 <= height_cm <= 260) or not (25 <= weight_kg <= 300):
                st.error("Please enter a valid height (80–260 cm) and weight (25–300 kg).")
            else:
                saved = upsert_profile(
                    user_key=user_key,
                    display_name=display_name,
                    height_cm=height_cm,
                    weight_kg=weight_kg,
                    age=int(age),
                    sex=sex,
                    activity=float(activity),
                    unit_system=unit_system,
                )
                st.session_state[editing_key] = False
                st.success("Profile targets saved to backend!")
                st.rerun()

    if profile:
        return calculate_daily_targets(
            height_cm=profile["height_cm"],
            weight_kg=profile["weight_kg"],
            age=profile["age"],
            sex=profile["sex"],
            activity=profile["activity"],
        )
    return None


def _render_analysis_panel(user_key: str, targets: dict[str, Any] | None) -> None:
    analysis = st.session_state.get("current_analysis")
    mode = st.session_state.get("current_analysis_mode", "ai_scan")

    if not analysis:
        st.markdown(
            """
            <div class="hl-card" style="text-align:center; padding: 2.2rem 1.4rem;">
                <div style="font-size:2.6rem;">🥗</div>
                <h3 style="margin:0.4rem 0;">Ready to scan your food</h3>
                <p class="hl-muted">
                    Upload a meal photo, snap one from your phone camera, or click a <strong>Sample Meal</strong>
                    on the left to inspect macros, vitamins, and log it to your daily progress.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    if not analysis.get("is_food", True):
        st.warning(analysis.get("summary_note") or "No food detected in this photo. Please try a clearer meal photo.")
        return

    totals = analysis["totals"]
    badge_text = "Sample Meal Preview" if mode == "sample" else "AI Vision Analysis"

    st.markdown(
        f"""
        <div class="hl-card">
            <span class="hl-cat-badge cat-Protein">{html.escape(badge_text)}</span>
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:1rem; margin-top:0.45rem;">
                <div>
                    <h3 style="margin:0;">{html.escape(analysis['meal_title'])}</h3>
                    <p class="hl-muted" style="margin:0.2rem 0 0 0;">{html.escape(analysis['summary_note'])}</p>
                </div>
                <div style="text-align:center; background:#eef5f3; border:1px solid #d7e4e0; border-radius:10px; padding:0.45rem 0.85rem;">
                    <div style="font-size:1.35rem; font-weight:800; color:#0a7a58;">{round(totals['calories_kcal'])}</div>
                    <div class="hl-muted" style="font-size:0.72rem;">kcal</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    chart_col, bars_col = st.columns([1, 1.35])
    with chart_col:
        macro_df = pd.DataFrame(
            [
                {"Macro": "Carbs", "Pct": max(0.0, float(totals["carbs_pct"]))},
                {"Macro": "Protein", "Pct": max(0.0, float(totals["protein_pct"]))},
                {"Macro": "Fat", "Pct": max(0.0, float(totals["fat_pct"]))},
            ]
        )
        donut = (
            alt.Chart(macro_df)
            .mark_arc(innerRadius=44, outerRadius=72)
            .encode(
                theta=alt.Theta(field="Pct", type="quantitative"),
                color=alt.Color(
                    field="Macro",
                    type="nominal",
                    scale=alt.Scale(
                        domain=["Carbs", "Protein", "Fat"],
                        range=["#f59e0b", "#10b981", "#6366f1"],
                    ),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                tooltip=["Macro", alt.Tooltip("Pct:Q", format=".0f", title="Calories %")],
            )
            .properties(height=210)
        )
        st.altair_chart(donut, width="stretch")

    with bars_col:
        st.markdown(f"**Carbohydrates:** {totals['carbs_g']:.1f}g ({round(totals['carbs_pct'])}%)")
        st.progress(min(100, max(0, round(totals["carbs_pct"]))) / 100)

        st.markdown(f"**Protein:** {totals['protein_g']:.1f}g ({round(totals['protein_pct'])}%)")
        st.progress(min(100, max(0, round(totals["protein_pct"]))) / 100)

        st.markdown(f"**Fat:** {totals['fat_g']:.1f}g ({round(totals['fat_pct'])}%)")
        st.progress(min(100, max(0, round(totals["fat_pct"]))) / 100)

        st.markdown(f"**Vitamin Richness:** {round(totals['vitamin_richness_pct'])}%")
        st.progress(min(100, max(0, round(totals["vitamin_richness_pct"]))) / 100)

    # Save to Daily Progress Controls
    with st.container(border=True):
        st.markdown("#### Record to Daily Progress")
        log_c1, log_c2, log_c3 = st.columns([1.2, 1.1, 1.2])
        log_date_val = log_c1.date_input("Date", value=date.today(), key="scan_log_date")
        meal_type = log_c2.selectbox("Meal", options=["Breakfast", "Lunch", "Dinner", "Snack"], index=1, key="scan_meal_type")
        log_c3.markdown("<div style='height:1.7rem'></div>", unsafe_allow_html=True)
        if log_c3.button("+ Save to Log", type="primary", width="stretch"):
            add_meal_log(
                user_key=user_key,
                log_date=log_date_val.isoformat(),
                logged_time=datetime.now().strftime("%H:%M"),
                title=analysis["meal_title"],
                calories_kcal=totals["calories_kcal"],
                carbs_g=totals["carbs_g"],
                protein_g=totals["protein_g"],
                fat_g=totals["fat_g"],
                meal_type=meal_type,
                summary_note=analysis["summary_note"],
                vitamin_richness_pct=totals["vitamin_richness_pct"],
                items=analysis.get("items", []),
                vitamins=analysis.get("vitamins", []),
                source=mode,
            )
            st.success(f"Saved '{analysis['meal_title']}' to {log_date_val.isoformat()}!")
            st.rerun()

    st.markdown("#### Detected Foods & Nutrient Classification")
    items = analysis.get("items", [])
    item_cols = st.columns(2)
    for idx, item in enumerate(items):
        cat = item.get("primary_category", "Mixed")
        cat_cls = _category_css_class(cat)
        vits_text = ", ".join(item.get("key_vitamins") or []) or "Trace micronutrients"
        with item_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="hl-item-card">
                    <div class="hl-item-top">
                        <span class="hl-item-name">{html.escape(item['name'])}</span>
                        <span class="hl-cat-badge {cat_cls}">{html.escape(cat)}</span>
                    </div>
                    <div class="hl-muted">{html.escape(item['estimated_portion'])} · {round(item['calories_kcal'])} kcal</div>
                    <div class="hl-macros-line">
                        Carbs {item['carbs_g']}g · Protein {item['protein_g']}g · Fat {item['fat_g']}g
                    </div>
                    <div class="hl-muted">Vitamins: {html.escape(vits_text)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    vitamins = analysis.get("vitamins", [])
    if vitamins:
        st.markdown("#### Vitamins & Minerals (% Daily Value)")
        vit_cols = st.columns(2)
        for idx, vit in enumerate(vitamins):
            dv = min(100, max(0, round(float(vit.get("daily_value_pct", 0)))))
            with vit_cols[idx % 2]:
                st.markdown(
                    f"**{html.escape(vit['name'])}** — {html.escape(vit['amount_estimate'])} "
                    f"({round(float(vit['daily_value_pct']))}% DV)"
                )
                st.progress(dv / 100)
                st.caption(f"From {vit['source_food']}")

    st.markdown("#### Compared to Your Daily Needs")
    if not targets:
        st.info("Save your Height & Weight in Step 1 to unlock personalized remaining daily targets.")
    else:
        rows = compute_personal_comparison(totals, targets)
        m_cols = st.columns(4)
        for col, row in zip(m_cols, rows):
            col.metric(row["label"], f"{row['pct']}%", row["sub"])


def _render_scan_tab(user_key: str) -> None:
    display_name = st.session_state.get("active_profile_name", "Me")
    left_col, right_col = st.columns([1, 1.35], gap="large")

    with left_col:
        with st.container(border=True):
            targets = _render_body_profile_section(user_key, display_name)

        with st.container(border=True):
            st.subheader("2. Scan Food Photo")
            st.caption("Upload a meal photo, use your phone camera, or test a built-in sample meal.")

            capture_mode = st.radio(
                "Image Source",
                options=["Upload Photo", "Phone Camera"],
                horizontal=True,
                label_visibility="collapsed",
            )

            raw_bytes: bytes | None = None
            if capture_mode == "Upload Photo":
                uploaded = st.file_uploader(
                    "Choose a meal photo",
                    type=["jpg", "jpeg", "png", "webp"],
                    help="Supports JPEG, PNG, and WebP photos.",
                )
                if uploaded is not None:
                    raw_bytes = uploaded.getvalue()
            else:
                camera_photo = st.camera_input("Click a meal photo")
                if camera_photo is not None:
                    raw_bytes = camera_photo.getvalue()

            if raw_bytes is not None:
                try:
                    jpeg_bytes, b64_str, mime_type = normalize_image_bytes(raw_bytes)
                    st.image(jpeg_bytes, caption="Meal preview (resized for fast analysis)", width="stretch")
                    if st.button("Analyze Food & Vitamins", type="primary", width="stretch"):
                        api_key, _ = _get_active_api_key()
                        if not api_key:
                            st.warning(
                                "Add your Gemini API key in the sidebar (or Streamlit Secrets) to analyze custom photos, "
                                "or click a Sample Meal below."
                            )
                        else:
                            with st.spinner("Analyzing meal photo with Gemini Vision..."):
                                try:
                                    result = analyze_food_image(b64_str, mime_type, api_key)
                                    st.session_state["current_analysis"] = result
                                    st.session_state["current_analysis_mode"] = "ai_scan"
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Analysis failed: {exc}")
                except Exception as exc:
                    st.error(f"Could not read image: {exc}")

            st.divider()
            st.caption("No photo handy? Try a sample meal:")
            sample_cols = st.columns(3)
            for idx, (sample_key, label) in enumerate(SAMPLE_MEAL_LABELS.items()):
                if sample_cols[idx].button(label, key=f"sample_{sample_key}", width="stretch"):
                    st.session_state["current_analysis"] = SAMPLE_MEALS[sample_key]
                    st.session_state["current_analysis_mode"] = "sample"
                    st.rerun()

        with st.expander("✍️ Quick Manual Meal Entry"):
            with st.form("manual_meal_form"):
                m_title = st.text_input("Meal Name", placeholder="e.g. Oats with Banana & Almonds")
                mc1, mc2 = st.columns(2)
                m_date = mc1.date_input("Date", value=date.today(), key="manual_log_date")
                m_type = mc2.selectbox("Meal Type", options=["Breakfast", "Lunch", "Dinner", "Snack"], key="manual_meal_type")

                n1, n2, n3, n4 = st.columns(4)
                m_cal = n1.number_input("Calories", min_value=0.0, max_value=5000.0, value=350.0, step=10.0)
                m_carbs = n2.number_input("Carbs (g)", min_value=0.0, max_value=500.0, value=45.0, step=1.0)
                m_prot = n3.number_input("Protein (g)", min_value=0.0, max_value=500.0, value=18.0, step=1.0)
                m_fat = n4.number_input("Fat (g)", min_value=0.0, max_value=500.0, value=10.0, step=1.0)
                m_note = st.text_input("Notes (optional)", placeholder="Home-cooked")

                if st.form_submit_button("Add Manual Meal", width="stretch"):
                    if not m_title.strip():
                        st.error("Please enter a meal name.")
                    else:
                        add_meal_log(
                            user_key=user_key,
                            log_date=m_date.isoformat(),
                            logged_time=datetime.now().strftime("%H:%M"),
                            title=m_title.strip(),
                            calories_kcal=m_cal,
                            carbs_g=m_carbs,
                            protein_g=m_prot,
                            fat_g=m_fat,
                            meal_type=m_type,
                            summary_note=m_note,
                            source="manual",
                        )
                        st.success(f"Added '{m_title.strip()}' to {m_date.isoformat()}!")
                        st.rerun()

    with right_col:
        _render_analysis_panel(user_key, targets)


def _render_daily_tracker_tab(user_key: str) -> None:
    profile = get_profile(user_key)
    targets = (
        calculate_daily_targets(
            height_cm=profile["height_cm"],
            weight_kg=profile["weight_kg"],
            age=profile["age"],
            sex=profile["sex"],
            activity=profile["activity"],
        )
        if profile
        else None
    )

    head_left, head_right = st.columns([2, 1])
    with head_left:
        st.subheader("Daily Nutrition & Wellness Tracker")
        st.caption("All meals and daily check-ins are stored in the SQLite backend.")
    with head_right:
        selected_date = st.date_input("Viewing Date", value=date.today(), key="tracker_date_picker")

    selected_iso = selected_date.isoformat()
    meals = get_meals_for_date(user_key, selected_iso)
    checkin = get_daily_checkin(user_key, selected_iso)

    total_cal = sum(float(m["calories_kcal"]) for m in meals)
    total_carbs = sum(float(m["carbs_g"]) for m in meals)
    total_prot = sum(float(m["protein_g"]) for m in meals)
    total_fat = sum(float(m["fat_g"]) for m in meals)
    water_ml = int(checkin["water_ml"]) if checkin else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(
        "Calories",
        f"{round(total_cal)} kcal",
        f"of {targets['daily_calories']} kcal" if targets else None,
    )
    k2.metric(
        "Carbs",
        f"{total_carbs:.1f}g",
        f"of {targets['carbs_grams']}g" if targets else None,
    )
    k3.metric(
        "Protein",
        f"{total_prot:.1f}g",
        f"of {targets['protein_grams']}g" if targets else None,
    )
    k4.metric(
        "Fat",
        f"{total_fat:.1f}g",
        f"of {targets['fat_grams']}g" if targets else None,
    )
    k5.metric(
        "Water",
        f"{water_ml} ml",
        f"of {targets['water_ml']} ml" if targets else None,
    )

    if targets:
        p1, p2, p3, p4 = st.columns(4)
        p1.progress(min(1.0, total_cal / targets["daily_calories"]))
        p2.progress(min(1.0, total_carbs / targets["carbs_grams"]))
        p3.progress(min(1.0, total_prot / targets["protein_grams"]))
        p4.progress(min(1.0, total_fat / targets["fat_grams"]))

    st.divider()
    col_meals, col_checkin = st.columns([1.35, 1], gap="large")

    with col_meals:
        m_head_l, m_head_r = st.columns([3, 1])
        m_head_l.markdown(f"#### Meals Logged ({len(meals)})")
        if meals and m_head_r.button("Reset Day", key="clear_day_meals_btn", width="stretch"):
            clear_meals_for_date(user_key, selected_iso)
            st.success(f"Cleared meals for {selected_iso}.")
            st.rerun()

        if not meals:
            st.info("No meals logged for this date yet. Scan a photo or use Quick Manual Entry in Tab 1.")
        else:
            for meal in meals:
                with st.container(border=True):
                    r_left, r_right = st.columns([4, 1])
                    with r_left:
                        st.markdown(
                            f"**{html.escape(meal['title'])}** · `{html.escape(meal['meal_type'])}` ({html.escape(meal['logged_time'])})"
                        )
                        st.caption(
                            f"{round(meal['calories_kcal'])} kcal · "
                            f"C {meal['carbs_g']:.1f}g · P {meal['protein_g']:.1f}g · F {meal['fat_g']:.1f}g"
                        )
                        if meal.get("items"):
                            with st.expander("Ingredients & Vitamins"):
                                for it in meal["items"]:
                                    st.write(
                                        f"- **{it['name']}** ({it['primary_category']}, {it['estimated_portion']}): "
                                        f"{round(it['calories_kcal'])} kcal"
                                    )
                    with r_right:
                        if st.button("Delete", key=f"del_meal_{meal['id']}", width="stretch"):
                            delete_meal_log(meal["id"], user_key)
                            st.rerun()

    with col_checkin:
        st.markdown("#### Daily Body & Wellness Check-in")
        default_weight = (
            float(checkin["weight_kg"])
            if checkin and checkin.get("weight_kg") is not None
            else (float(profile["weight_kg"]) if profile else 68.0)
        )
        default_steps = int(checkin["steps"]) if checkin else 0
        default_mood = checkin["mood"] if checkin and checkin.get("mood") else "Balanced"
        default_notes = checkin["notes"] if checkin else ""

        if st.button("💧 +250 ml Water Glass", width="stretch"):
            upsert_daily_checkin(
                user_key=user_key,
                log_date=selected_iso,
                weight_kg=checkin["weight_kg"] if checkin else default_weight,
                water_ml=water_ml + 250,
                steps=default_steps,
                mood=default_mood,
                notes=default_notes,
            )
            st.rerun()

        with st.form("daily_checkin_form"):
            w_col, wat_col = st.columns(2)
            weight_in = w_col.number_input("Weight (kg)", min_value=25.0, max_value=300.0, value=default_weight, step=0.1)
            water_in = wat_col.number_input("Water (ml)", min_value=0, max_value=10000, value=water_ml, step=100)

            s_col, mood_col = st.columns(2)
            steps_in = s_col.number_input("Steps", min_value=0, max_value=100000, value=default_steps, step=500)
            mood_options = ["Energized", "Balanced", "Great", "Tired", "Hungry"]
            mood_idx = mood_options.index(default_mood) if default_mood in mood_options else 1
            mood_in = mood_col.selectbox("Feeling", options=mood_options, index=mood_idx)

            notes_in = st.text_area("Daily Notes", value=default_notes, placeholder="How did you feel today? Workout, cravings, sleep...")
            if st.form_submit_button("Save Daily Check-in", type="primary", width="stretch"):
                upsert_daily_checkin(
                    user_key=user_key,
                    log_date=selected_iso,
                    weight_kg=float(weight_in),
                    water_ml=int(water_in),
                    steps=int(steps_in),
                    mood=mood_in,
                    notes=notes_in,
                )
                st.success(f"Saved check-in for {selected_iso}!")
                st.rerun()


def _render_history_tab(user_key: str) -> None:
    profile = get_profile(user_key)
    targets = (
        calculate_daily_targets(
            height_cm=profile["height_cm"],
            weight_kg=profile["weight_kg"],
            age=profile["age"],
            sex=profile["sex"],
            activity=profile["activity"],
        )
        if profile
        else None
    )

    h_left, h_right = st.columns([2.2, 1])
    h_left.subheader("Progress History & Trends")
    range_label = h_right.selectbox("Window", options=["Last 7 Days", "Last 14 Days", "Last 30 Days", "All Time"], index=2)
    days_map = {"Last 7 Days": 7, "Last 14 Days": 14, "Last 30 Days": 30, "All Time": None}
    history = get_daily_progress_history(user_key, days=days_map[range_label])

    if not history:
        st.info("No daily progress recorded yet. Log your first meal or daily check-in to unlock trends and charts.")
        return

    df = pd.DataFrame(history)
    active_meal_days = df[df["meal_count"] > 0]
    avg_cal = active_meal_days["calories_kcal"].mean() if not active_meal_days.empty else 0.0
    avg_prot = active_meal_days["protein_g"].mean() if not active_meal_days.empty else 0.0
    streak = get_streak_days(user_key, today_iso=date.today().isoformat())

    weight_series = df.dropna(subset=["weight_kg"])
    if not weight_series.empty:
        latest_weight = float(weight_series.iloc[-1]["weight_kg"])
        weight_delta = latest_weight - float(weight_series.iloc[0]["weight_kg"])
        weight_label = f"{latest_weight:.1f} kg"
        weight_delta_label = f"{weight_delta:+.1f} kg"
    else:
        weight_label = f"{profile['weight_kg']:.1f} kg" if profile else "—"
        weight_delta_label = None

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Days Recorded", str(len(df)))
    m2.metric("Current Streak", f"{streak} days")
    m3.metric("Avg Daily Calories", f"{round(avg_cal)} kcal", f"Avg Protein {avg_prot:.0f}g")
    m4.metric("Latest Weight", weight_label, weight_delta_label)

    # Chart 1: Daily Calories vs Target
    cal_chart = (
        alt.Chart(df)
        .mark_bar(color="#0f9f74", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
        .encode(
            x=alt.X("log_date:T", title="Date"),
            y=alt.Y("calories_kcal:Q", title="Calories (kcal)"),
            tooltip=[
                alt.Tooltip("log_date:T", title="Date"),
                alt.Tooltip("calories_kcal:Q", title="Calories", format=".0f"),
                alt.Tooltip("meal_count:Q", title="Meals"),
            ],
        )
        .properties(height=280, title="Daily Calorie Intake")
    )
    if targets:
        target_df = pd.DataFrame([{"target": targets["daily_calories"]}])
        rule = alt.Chart(target_df).mark_rule(color="#0284c7", strokeDash=[6, 4], strokeWidth=2).encode(y="target:Q")
        cal_chart = cal_chart + rule

    st.altair_chart(cal_chart, width="stretch")

    c_macro, c_weight = st.columns(2)
    with c_macro:
        macro_long = df.melt(
            id_vars=["log_date"],
            value_vars=["carbs_g", "protein_g", "fat_g"],
            var_name="Macro",
            value_name="Grams",
        )
        macro_long["Macro"] = macro_long["Macro"].map({"carbs_g": "Carbs", "protein_g": "Protein", "fat_g": "Fat"})
        macro_chart = (
            alt.Chart(macro_long)
            .mark_bar()
            .encode(
                x=alt.X("log_date:T", title="Date"),
                y=alt.Y("Grams:Q", title="Grams"),
                color=alt.Color(
                    "Macro:N",
                    scale=alt.Scale(domain=["Carbs", "Protein", "Fat"], range=["#f59e0b", "#10b981", "#6366f1"]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                tooltip=["log_date:T", "Macro:N", alt.Tooltip("Grams:Q", format=".1f")],
            )
            .properties(height=260, title="Daily Macros (g)")
        )
        st.altair_chart(macro_chart, width="stretch")

    with c_weight:
        if not weight_series.empty:
            weight_chart = (
                alt.Chart(weight_series)
                .mark_line(point=True, color="#0284c7", strokeWidth=2.5)
                .encode(
                    x=alt.X("log_date:T", title="Date"),
                    y=alt.Y("weight_kg:Q", title="Weight (kg)", scale=alt.Scale(zero=False)),
                    tooltip=[alt.Tooltip("log_date:T", title="Date"), alt.Tooltip("weight_kg:Q", format=".1f", title="Weight (kg)")],
                )
                .properties(height=260, title="Weight Trend")
            )
            st.altair_chart(weight_chart, width="stretch")
        else:
            water_chart = (
                alt.Chart(df)
                .mark_bar(color="#0ea5e9", cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("log_date:T", title="Date"),
                    y=alt.Y("water_ml:Q", title="Water (ml)"),
                    tooltip=[alt.Tooltip("log_date:T", title="Date"), alt.Tooltip("water_ml:Q", title="Water (ml)")],
                )
                .properties(height=260, title="Hydration (ml)")
            )
            st.altair_chart(water_chart, width="stretch")

    st.markdown("#### Daily Progress Log")
    display_df = df.sort_values("log_date", ascending=False).rename(
        columns={
            "log_date": "Date",
            "meal_count": "Meals",
            "calories_kcal": "Calories (kcal)",
            "carbs_g": "Carbs (g)",
            "protein_g": "Protein (g)",
            "fat_g": "Fat (g)",
            "avg_vitamin_richness_pct": "Avg Vitamin %",
            "weight_kg": "Weight (kg)",
            "water_ml": "Water (ml)",
            "steps": "Steps",
            "mood": "Mood",
            "notes": "Notes",
        }
    )
    st.dataframe(display_df, width="stretch", hide_index=True)

    st.download_button(
        "Download Progress CSV",
        data=display_df.to_csv(index=False),
        file_name=f"healthlens-progress-{user_key}.csv",
        mime="text/csv",
    )


def main() -> None:
    _inject_custom_css()
    active_user_key = _render_sidebar("default")

    st.markdown(
        """
        <div class="hl-hero">
            <span class="hl-badge">HealthLens · Streamlit + SQLite Backend</span>
            <h1>Snap your meal. Track daily nutrition &amp; progress.</h1>
            <p>
                Identify ingredients (e.g. <strong>rice → carbohydrate</strong>, <strong>chicken → protein</strong>),
                break down macro &amp; vitamin percentages, and record daily meals, weight, hydration, and trends.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_scan, tab_today, tab_history = st.tabs(
        ["📸 Scan & Log Meal", "📅 Today's Progress & Check-in", "📈 Progress History & Trends"]
    )

    with tab_scan:
        _render_scan_tab(active_user_key)
    with tab_today:
        _render_daily_tracker_tab(active_user_key)
    with tab_history:
        _render_history_tab(active_user_key)


if __name__ == "__main__":
    main()
