import math
import pandas as pd     
import os
import streamlit as st 
from enum import Enum 
from statistics import median

class Goal(Enum):
    LOSE = 1
    GAIN = 2
    MAINTAIN = 3

class DietType(Enum):
    VEGETARIAN = 1
    NON_VEGETARIAN = 2

# Food Database
@st.cache_data
def load_food_df(filepath="food_db.csv"):
    if not os.path.exists(filepath):
        raise FileNotFoundError(filepath)
    return pd.read_csv(filepath)

class FoodDatabase:
    def __init__(self, filepath="food_db.csv"):
        try:
            self.df = load_food_df(filepath)
        except FileNotFoundError:
            st.error(f"Food database file '{filepath}' not found! Place it in the same folder as this app.")
            st.stop()
        if 'Item' not in self.df.columns:
            st.error("food_db.csv must contain an 'Item' column.")
            st.stop()
        self.df['Item'] = self.df['Item'].astype(str)
        self.db = self.df.set_index('Item').to_dict('index')

    def get_item_data(self, item_name):
        return self.db.get(item_name)

# Calorie Calculation
def calculate_item_calories(item_name, amount, _food_db):
    item_data = _food_db.get_item_data(item_name)
    if not item_data:
        return 0, 'units'

    unit_raw = str(item_data.get('Unit', '')).lower().replace(' ', '')
    try:
        calories_value = float(item_data.get('Calories', 0))
    except Exception:
        calories_value = 0

    if '100g' in unit_raw:
        factor = amount / 100.0
        display_unit = 'g'
    elif '100ml' in unit_raw:
        factor = amount / 100.0
        display_unit = 'ml'
    elif '25g' in unit_raw:
        factor = amount / 25.0
        display_unit = 'g'
    else:
        factor = amount
        if 'ml' in unit_raw:
            display_unit = 'ml'
        elif 'g' in unit_raw or 'gram' in unit_raw:
            display_unit = 'g'
        elif unit_raw in ('unit','units','piece','pieces','pc','pcs','serving'):
            display_unit = 'units'
        elif 'tbsp' in unit_raw:
            display_unit = 'tbsp'
        else:
            display_unit = unit_raw or 'units'

    cal = round(calories_value * factor)
    return cal, display_unit

# User Profile
class UserProfile:
    def __init__(self, weight_kg, height_cm, age_years, gender, goal_value, is_nonveg: bool):
        self.weight_kg = float(weight_kg)
        self.height_cm = float(height_cm)
        self.age_years = int(age_years)
        self.gender = gender.lower()
        try:
            self.goal = Goal(goal_value)
        except Exception:
            self.goal = Goal.MAINTAIN
        self.is_nonveg = bool(is_nonveg)

    def calculate_bmi(self):
        return round(self.weight_kg / ((self.height_cm / 100) ** 2), 2)

    def get_bmi_category(self):
        bmi = self.calculate_bmi()
        if bmi < 18.5:
            return "Underweight", "Consider gaining weight"
        elif bmi >= 18.5 and bmi < 25:
            return "Healthy", "Great!"
        elif bmi >= 25 and bmi < 30:
            return "Overweight", "Weight loss recommended"
        else:
            return "Obese", "Consult a professional"

    def calculate_bmr_tdc(self):
        if self.gender == "male":
            bmr = 10 * self.weight_kg + 6.25 * self.height_cm - 5 * self.age_years + 5
        else:
            bmr = 10 * self.weight_kg + 6.25 * self.height_cm - 5 * self.age_years - 161

        tdee = bmr * 1.55  # moderately active PAL
        if self.goal == Goal.LOSE:
            tdc = tdee - 500
        elif self.goal == Goal.GAIN:
            tdc = tdee + 500
        else:
            tdc = tdee
        return math.ceil(bmr), math.ceil(tdc)

def round_amount_by_unit(scaled_amount, unit_hint):
    u = (unit_hint or '').lower()
    if '100g' in u or 'g' in u or 'gram' in u:
        val = max(1, int(round(scaled_amount / 5.0) * 5))
        return val
    if 'ml' in u:
        val = max(1, int(round(scaled_amount / 10.0) * 10))
        return val
    if any(k in u for k in ['unit', 'piece', 'serving', 'pc', 'pcs']):
        return max(1, int(round(scaled_amount)))
    if 'tbsp' in u:
        v = round(scaled_amount, 1)
        return v if v >= 0.1 else 1.0
    if scaled_amount < 1:
        return round(scaled_amount, 1)
    return int(round(scaled_amount))

def adjust_food_amount(food, base_amt, scale, food_db: FoodDatabase):
    item_data = food_db.get_item_data(food)
    unit_hint = ''
    if item_data:
        unit_hint = str(item_data.get('Unit', '')).lower()
    scaled = float(base_amt) * float(scale)
    scaled_amt = round_amount_by_unit(scaled, unit_hint)
    return scaled_amt, unit_hint

# Meal Plan Generator
def generate_one_day_options(user: UserProfile, _food_db: FoodDatabase, per_meal_tolerance=0.12):
    ALL_MEAL_OPTIONS = {
        'Breakfast': {
            'NV': [('Egg (Large)', 3), ('Whole Wheat Bread', 2)],
            'V1': [('Oats (Dry)', 60), ('Milk (Skim)', 250), ('Banana', 1)],
            'V2': [('Yogurt (Plain)', 200), ('Apple', 1), ('Almonds', 25)],
            'V3': [('Whole Wheat Bread', 2), ('Peanut Butter', 2)],
        },
        'Lunch': {
            'NV': [('Chicken Breast (Cooked)', 150), ('Brown Rice (Cooked)', 150), ('Cucumber', 100)],
            'V1': [('Paneer (Cottage Cheese)', 100), ('Chapati (Whole Wheat)', 3), ('Vegetable Curry', 100)],
            'V2': [('Lentils (Cooked Dal)', 200), ('Brown Rice (Cooked)', 150), ('Cucumber', 100)],
            'V3': [('Tofu (Firm)', 150), ('Brown Rice (Cooked)', 100), ('Vegetable Curry', 100)],
        },
        'Snack': {
            'A1': [('Apple', 1), ('Almonds', 25)],
            'A2': [('Yogurt (Plain)', 150), ('Banana', 1)],
            'A3': [('Whole Wheat Bread', 1), ('Peanut Butter', 2)],
            'A4': [('Cucumber', 100), ('Lentils (Cooked Dal)', 100)],
        },
        'Dinner': {
            'NV': [('Salmon (Cooked)', 150), ('Brown Rice (Cooked)', 100), ('Vegetable Curry', 150)],
            'V1': [('Soya Chunks', 50), ('Brown Rice (Cooked)', 200), ('Vegetable Curry', 100)],
            'V2': [('Chickpeas (Cooked)', 200), ('Chapati (Whole Wheat)', 2), ('Cucumber', 100)],
            'V3': [('Paneer (Cottage Cheese)', 150), ('Vegetable Curry', 150)],
        }
    }

    bmr, tdc = user.calculate_bmr_tdc()
    bmi = user.calculate_bmi()
    nonveg = user.is_nonveg

    # Basic Daily Calories
    base_daily_cal = 0
    default_per_meal = {}
    for meal_name, options in ALL_MEAL_OPTIONS.items():
        if nonveg:
            keys_order = []
            if 'NV' in options:
                keys_order.append('NV')
            keys_order += [k for k in options.keys() if k not in keys_order]
        else:
            keys_order = [k for k in options.keys() if k.startswith('V')] + [k for k in options.keys() if k.startswith('A')]

        default_key = None
        for k in keys_order:
            if not nonveg and k == 'NV':
                continue
            default_key = k
            break
        if not default_key:
            default_key = list(options.keys())[0]
        default_per_meal[meal_name] = default_key

        total_cal = 0
        for food, amt in options[default_key]:
            cal, _ = calculate_item_calories(food, amt, _food_db)
            total_cal += cal
        base_daily_cal += total_cal

    global_scale = 1.0 if base_daily_cal <= 0 else float(tdc) / float(base_daily_cal)

    # BMI Bias
    if bmi < 18.5:
        bmi_bias = 1.15
    elif bmi >= 30:
        bmi_bias = 0.85
    elif bmi >= 25:
        bmi_bias = 0.92
    else:
        bmi_bias = 1.0

    final_scale = global_scale * bmi_bias
    final_scale = max(0.5, min(final_scale, 1.6))

    result = {}
    for meal_name, options in ALL_MEAL_OPTIONS.items():
        candidates = []
        for key, foods in options.items():
            if not nonveg and key == 'NV':
                continue
            base_foods = [(f, a) for f, a in foods]
            
            preview_lines = []
            preview_cal = 0
            for food, amt in base_foods:
                new_amt, unit_hint = adjust_food_amount(food, amt, final_scale, _food_db)
                cal, display_unit = calculate_item_calories(food, new_amt, _food_db)
                preview_cal += cal
                amt_display = f"{new_amt}{display_unit}" if isinstance(new_amt, (int, float)) else f"{new_amt} {display_unit}"
                preview_lines.append(f"• {food} — {amt_display} → {cal} Cal")
            candidates.append({
                'key': key,
                'base_foods': base_foods,
                'preview_calories': preview_cal,
                'preview_lines': preview_lines
            })

        if len(candidates) == 0:
            result[meal_name] = []
            continue
        if len(candidates) == 1:
            e = candidates[0]
            result[meal_name] = [{
                'key': e['key'],
                'items_html': "<br>".join(e['preview_lines']),
                'calories': e['preview_calories']
            }]
            continue

        cal_list = [c['preview_calories'] for c in candidates if c['preview_calories'] > 0]
        if not cal_list:
            result[meal_name] = [{
                'key': c['key'],
                'items_html': "<br>".join(c['preview_lines']),
                'calories': c['preview_calories']
            } for c in candidates][:3]
            continue

        meal_med = median(cal_list)
        upper_bound = meal_med * (1.0 + per_meal_tolerance)

        MIN_PER_OPTION_SCALE = 0.5  

        normalized_entries = []
        for c in candidates:
            cur_cal = c['preview_calories']
            if cur_cal > upper_bound and cur_cal > 0:
                per_option_scale = upper_bound / float(cur_cal)
                per_option_scale = max(per_option_scale, MIN_PER_OPTION_SCALE)
            else:
                per_option_scale = 1.0

            combined_scale = final_scale * per_option_scale

            final_lines = []
            final_cal = 0
            for food, base_amt in c['base_foods']:
                new_amt, unit_hint = adjust_food_amount(food, base_amt, combined_scale, _food_db)
                cal, display_unit = calculate_item_calories(food, new_amt, _food_db)
                final_cal += cal
                amt_display = f"{new_amt}{display_unit}" if isinstance(new_amt, (int, float)) else f"{new_amt} {display_unit}"
                final_lines.append(f"• {food} — {amt_display} → {cal} Cal")

            normalized_entries.append({
                'key': c['key'],
                'items_html': "<br>".join(final_lines),
                'calories': final_cal
            })

        if bmi < 18.5:
            normalized_entries.sort(key=lambda x: x['calories'], reverse=True)
        elif bmi >= 25:
            normalized_entries.sort(key=lambda x: x['calories'])
        else:
            normalized_entries.sort(key=lambda x: abs(x['calories'] - meal_med))

        result[meal_name] = normalized_entries[:3]

    return {
        'tdc': tdc,
        'bmr': bmr,
        'bmi': bmi,
        'final_scale': round(final_scale, 3),
        'plan': result
    }

# Streamlit App
st.set_page_config(page_title="Personalized Diet Planner — Reduced Outliers", layout="centered")

st.markdown("""
<style>
    .big-font {font-size: 44px !important; font-weight: bold; text-align: center; color: brown;}
    .card {background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
           padding: 18px; border-radius: 14px; box-shadow: 0 8px 18px rgba(0,0,0,0.08); margin: 14px 0;}
    .header-bg {background: #A52A2A; color: white; padding: 10px; border-radius: 10px; text-align:center; margin:14px 0;}
    .header-bg h2 { font-size: 20px !important; margin:0 !important; color:white !important; }
</style>
""", unsafe_allow_html=True)

# Page state
if 'page' not in st.session_state:
    st.session_state.page = 'input'

# Input Page
if st.session_state.page == 'input':
    st.markdown("<div class='big-font'>LAGOM - Decoding The Plate</div>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; font-size:16px; color:#555;'>Your Perfect meal plan in seconds!</p>", unsafe_allow_html=True)

    with st.container():
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            weight = st.number_input("Weight (kg)", 30.0, 200.0, 70.0, 0.5)
            height = st.number_input("Height (cm)", 100.0, 220.0, 170.0, 0.1)
            age = st.number_input("Age", 10, 100, 30)
        with c2:
            gender = st.radio("Gender", ["Male", "Female"], horizontal=True)
            goal = st.selectbox("Goal", ["Lose Weight", "Gain Muscle", "Maintain Weight"])
            diet = st.radio("Diet", ["Vegetarian", "Non-Vegetarian"], horizontal=True)
        st.markdown("</div>", unsafe_allow_html=True)

        if st.button("Generate My Plan", type="primary", use_container_width=True):
            goal_map = {"Lose Weight": 1, "Gain Muscle": 2, "Maintain Weight": 3}
            diet_map = {"Vegetarian": 1, "Non-Vegetarian": 2}

            is_nonveg_bool = True if diet_map[diet] == DietType.NON_VEGETARIAN.value else False

            st.session_state.user = UserProfile(
                weight_kg=weight,
                height_cm=height,
                age_years=age,
                gender=gender,
                goal_value=goal_map[goal],
                is_nonveg=is_nonveg_bool
            )
            st.session_state.food_db = FoodDatabase()
            st.session_state.page = 'result'
            st.rerun()

# Result Page
else:
    user: UserProfile = st.session_state.user
    food_db: FoodDatabase = st.session_state.food_db

    bmi = user.calculate_bmi()
    category, advice = user.get_bmi_category()
    bmr, tdc = user.calculate_bmr_tdc()

    plan_data = generate_one_day_options(user, food_db, per_meal_tolerance=0.12)

    st.markdown("<div class='big-font'>Your Personalized Plan</div>", unsafe_allow_html=True)
    st.markdown(f"<p style='text-align:center; font-size:16px;'><b>Target: {plan_data['tdc']:,} Calories/day </b>", unsafe_allow_html=True)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("BMI", bmi, category)
    with col2:
        st.metric("BMR", f"{bmr:,}")
    with col3:
        st.metric("Goal", user.goal.name.replace("_", " ").title())
    with col4:
        st.metric("Diet", "Non-Vegetarian" if user.is_nonveg else "Vegetarian")

    st.markdown("---")

    for meal, options in plan_data['plan'].items():
        st.markdown(f"<div class='header-bg'><h2>{meal}</h2></div>", unsafe_allow_html=True)
        with st.container():
            cols = st.columns(len(options) if len(options) > 0 else 1)
            for i, opt in enumerate(options):
                with cols[i]:
                    st.markdown(f"### Option {i+1} — {opt['calories']} Cal")
                    st.markdown(f"<div style='font-size: 18px; background-color:#F7DFC2; padding:8px; line-height:1.4'>{opt['items_html']}</div>", unsafe_allow_html=True)

    if st.button("Start Over"):
        st.session_state.page = 'input'
        if 'user' in st.session_state:
            del st.session_state['user']
        st.rerun()