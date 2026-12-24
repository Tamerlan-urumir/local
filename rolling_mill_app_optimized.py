# -*- coding: utf-8 -*-
"""Оконная программа для оформления заказов прокатного цеха и выбора подката.

Запуск: python rolling_mill_app.py
Требуется: Python 3.10+ (Tkinter входит в стандартную поставку Python для Windows).
Рядом с файлом должен находиться CCCCCTM_catalogs.json.
"""
from __future__ import annotations

import json
import math
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from typing import Any

# PyInstaller extracts bundled resources to sys._MEIPASS in one-file mode.
# In a normal Python run, the catalog is expected next to this source file.
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    APP_DIR = Path(sys._MEIPASS)
else:
    APP_DIR = Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "CCCCCTM_catalogs.json"
STEEL_DENSITY_T_M3 = 7.85
CHEMICAL_ELEMENTS = ["C", "Si", "Mn", "S", "P", "Cr", "Ni", "Cu", "N2", "Al", "Ti", "B", "As", "Mo", "V", "Nb", "Sn"]
# The attached methodology example explicitly uses 353 MPa for 08Ю СВ.
# This is a convenience default; the value remains visible/editable for confirmation against the NTD.
SIGMA_LIMIT_DEFAULTS = {("ГОСТ 9045", "08Ю СВ"): 353.0}

# Политика покрытия определяется ГОСТ готовой продукции, а не только маркой стали.
# В методике выбора подката есть отдельные коэффициенты только для горячего цинкования.
ZINC_COATING_STANDARDS = {"GOST52246", "GOST14918"}
TINPLATE_STANDARDS = {"GOST13345", "GOST52204"}
STANDARDS_WITHOUT_COATING_FIELD = {"GOST9045", "GOST16523"}

STANDARD_TITLES = {
    "GOST9045": "ГОСТ 9045",
    "GOST16523": "ГОСТ 16523",
    "GOST13345": "ГОСТ 13345",
    "GOST52204": "ГОСТ Р 52204",
    "GOST52246": "ГОСТ 52246",
    "GOST14918": "ГОСТ 14918",
}

# Коэффициенты из таблицы 1 методики (PDF, стр. 2).
# Для DP/CP/TRIP применяется полиномиальная формула, для остальных типов - exp().
STEEL_COEFFICIENTS = {
    "Mild": {
        "uncoated": (4.8617, -0.0012, -0.1331),
        "galvanized": (4.4918, 0.0, -0.1455),
    },
    "IF": {
        "uncoated": (4.8617, -0.0012, -0.1331),
        "galvanized": (4.4588, -0.0002, -0.1233),
    },
    "HS IF": {
        "uncoated": (4.5516, -0.0004, -0.1710),
        "galvanized": (4.4918, 0.0, -0.1456),
    },
    "BH IF": {
        "uncoated": (4.5013, -0.0004, -0.1451),
        "galvanized": (4.5987, -0.0003, -0.2093),
    },
    "HSLA": {
        "uncoated": (4.4104, -0.0002, -0.1321),
        "galvanized": (4.5361, -0.0005, -0.1294),
    },
    "DP": {
        "uncoated": (143.900, -0.2444, 0.0002, -0.0092),
        "galvanized": (-66.216, 0.4737, -0.0004, -0.0161),
    },
    "CP": {
        "uncoated": (143.900, -0.2444, 0.0002, -0.0092),
        "galvanized": (-66.216, 0.4737, -0.0004, -0.0161),
    },
    "TRIP": {
        "uncoated": (143.900, -0.2444, 0.0002, -0.0092),
        "galvanized": (-66.216, 0.4737, -0.0004, -0.0161),
    },
}

GROUP_LIMITS = {
    "I":   {"c_min": 0.05, "c_max": 0.12, "r_min": 8.3, "r_max": 18.1, "tft": (860, 890), "tct": (500, 670)},
    "II":  {"c_min": 0.13, "c_max": 0.60, "r_min": 1.5, "r_max": 7.5, "tft": (830, 890), "tct": (600, 680)},
    "III": {"c_min": 0.50, "c_max": 0.70, "r_min": 1.2, "r_max": 1.9, "tft": (840, 880), "tct": (600, 680)},
    "IV":  {"c_min": 0.20, "c_max": 0.50, "r_min": 1.5, "r_max": 4.1, "tft": (770, 860), "tct": (560, 650)},
}

ROLLING_MILLS = {
    "2500 (4 клети)": {"passes": 4, "contact_length": 2500.0},
    "2000 (5 клетей)": {"passes": 5, "contact_length": 1950.0},
}

EXAMPLES = {
    "Пример 1 - Mild, стан 2500": {
        "h_xk": 0.6, "b_xk": 1270, "width_multiple": 1, "edge_trim": 20, "trim_count": 2,
        "steel_type": "Mild", "coating": "Без покрытия", "sigma_limit": 353,
        "group": "II", "tft": 860, "tct": 640, "mill": "2500 (4 клети)",
        "chemistry": {"C": 0.07, "Mn": 0.28, "Si": 0.05, "Al": 0.05, "Ti": 0.001, "Mo": 0.0, "V": 0.003, "Nb": 0.002},
    },
    "Пример 2 - HSLA, стан 2000": {
        "h_xk": 0.8, "b_xk": 1250, "width_multiple": 1, "edge_trim": 20, "trim_count": 2,
        "steel_type": "HSLA", "coating": "Без покрытия", "sigma_limit": 300,
        "group": "II", "tft": 860, "tct": 640, "mill": "2000 (5 клетей)",
        "chemistry": {"C": 0.080, "Mn": 1.000, "Si": 0.500, "Al": 0.015, "Ti": 0.150, "Mo": 0.0, "V": 0.004, "Nb": 0.090},
    },
    "Пример 3 - DP, горячее цинкование": {
        "h_xk": 1.5, "b_xk": 1200, "width_multiple": 1, "edge_trim": 20, "trim_count": 2,
        "steel_type": "DP", "coating": "Горячее цинкование", "sigma_limit": 780,
        "group": "III", "tft": 840, "tct": 620, "mill": "2000 (5 клетей)",
        "chemistry": {"C": 0.14, "Mn": 1.70, "Si": 0.24, "Al": 0.04, "Ti": 0.01, "Mo": 0.0, "V": 0.001, "Nb": 0.04},
    },
}


def parse_number(value: Any, field_name: str) -> float:
    """Читает число, в том числе с десятичной запятой."""
    if value is None:
        raise ValueError(f"Не заполнено поле «{field_name}».")
    text = str(value).strip().replace(" ", "").replace(",", ".")
    if not text:
        raise ValueError(f"Не заполнено поле «{field_name}».")
    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(f"В поле «{field_name}» должно быть число.") from exc
    if not math.isfinite(number):
        raise ValueError(f"Поле «{field_name}» должно содержать конечное число.")
    return number


def round_half_up(value: float, digits: int = 1) -> float:
    quantum = Decimal("1").scaleb(-digits)
    return float(Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP))


def fmt(value: float, digits: int = 3) -> str:
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text.rstrip("0").rstrip(",") if "," in text else text


def load_catalogs() -> dict[str, Any]:
    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Не найден файл справочника:\n{DATA_FILE}\n\n"
            "Распакуйте комплект программы и оставьте CCCCCTM_catalogs.json рядом с rolling_mill_app.py."
        )
    with DATA_FILE.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    required_top_level = {"standards", "stan_limits", "steel_compositions", "technology_options", "podkat_shop_limits"}
    missing = required_top_level.difference(data)
    if missing:
        raise ValueError("В справочнике отсутствуют разделы: " + ", ".join(sorted(missing)))
    missing_standards = set(STANDARD_TITLES).difference(data["standards"])
    if missing_standards:
        raise ValueError("В справочнике отсутствуют ГОСТ: " + ", ".join(sorted(missing_standards)))
    for key, standard in data["standards"].items():
        for field in ("thickness", "width", "inner_diameters", "grades", "extras"):
            if field not in standard or not isinstance(standard[field], list):
                raise ValueError(f"В разделе {key} отсутствует корректный список «{field}».")
    return data


def calculate_coil_geometry(thickness_mm: float, width_mm: float, mass_t: float, inner_diameter_mm: float) -> dict[str, float]:
    """Расчет длины полосы и наружного диаметра рулона по формуле из VBA."""
    if thickness_mm <= 0 or width_mm <= 0 or mass_t <= 0 or inner_diameter_mm <= 0:
        raise ValueError("Толщина, ширина, масса и внутренний диаметр должны быть больше нуля.")
    length_m = mass_t / ((thickness_mm / 1000.0) * (width_mm / 1000.0) * STEEL_DENSITY_T_M3)
    outer_diameter = 2.0 * math.sqrt((1000.0 * length_m * thickness_mm / math.pi) + (inner_diameter_mm / 2.0) ** 2)
    ratio = outer_diameter / width_mm
    return {"strip_length_m": length_m, "outer_diameter_mm": outer_diameter, "diameter_to_width": ratio}


def validate_order(
    thickness_mm: float,
    width_mm: float,
    mass_t: float,
    inner_diameter_mm: float,
    outer_diameter_mm: float,
    diameter_to_width: float,
    max_diameter_mm: float,
    limits: dict[str, float],
) -> list[str]:
    errors: list[str] = []
    if not (limits["thickness_min"] <= thickness_mm <= limits["thickness_max"]):
        errors.append(
            f"Толщина {fmt(thickness_mm, 3)} мм вне диапазона стана "
            f"{fmt(limits['thickness_min'], 3)}-{fmt(limits['thickness_max'], 3)} мм."
        )
    if not (limits["width_min"] <= width_mm <= limits["width_max"]):
        errors.append(
            f"Ширина {fmt(width_mm, 1)} мм вне диапазона стана "
            f"{fmt(limits['width_min'], 1)}-{fmt(limits['width_max'], 1)} мм."
        )
    if mass_t > limits.get("max_coil_mass", float("inf")):
        errors.append(f"Масса рулона {fmt(mass_t, 2)} т превышает ограничение стана {fmt(limits['max_coil_mass'], 1)} т.")
    max_inner_diameter = limits.get("inner_diameter_max")
    if max_inner_diameter is not None and inner_diameter_mm > max_inner_diameter:
        errors.append(
            f"Внутренний диаметр {fmt(inner_diameter_mm, 1)} мм превышает максимум стана "
            f"{fmt(max_inner_diameter, 1)} мм."
        )
    if diameter_to_width > limits.get("coil_ratio_max", 2.0):
        errors.append(
            f"Отношение наружного диаметра к ширине ({fmt(diameter_to_width, 3)}) "
            f"больше допустимого {fmt(limits.get('coil_ratio_max', 2.0), 2)}."
        )
    if outer_diameter_mm < limits["outer_diameter_min"]:
        errors.append(
            f"Наружный диаметр {fmt(outer_diameter_mm, 1)} мм меньше минимального "
            f"{fmt(limits['outer_diameter_min'], 1)} мм."
        )
    if outer_diameter_mm > max_diameter_mm:
        errors.append(
            f"Наружный диаметр {fmt(outer_diameter_mm, 1)} мм больше заданного максимума "
            f"{fmt(max_diameter_mm, 1)} мм."
        )
    return errors


def get_matching_groups(c_star: float, r_star: float) -> list[str]:
    matches = []
    for name, limits in GROUP_LIMITS.items():
        if (limits["c_min"] <= c_star <= limits["c_max"] and
                limits["r_min"] <= r_star <= limits["r_max"]):
            matches.append(name)
    return matches


def calculate_subcoil(params: dict[str, Any]) -> dict[str, Any]:
    """Расчет H0 и B0 по формулам (1), (3)-(11) из PDF «Выбор размеров подката»."""
    h_xk = float(params["h_xk"])
    b_xk = float(params["b_xk"])
    width_multiple_raw = float(params["width_multiple"])
    trim_count_raw = float(params["trim_count"])
    if not width_multiple_raw.is_integer() or not trim_count_raw.is_integer():
        raise ValueError("Кратность ширины m и кратность обрезки nкр должны быть целыми числами.")
    width_multiple = int(width_multiple_raw)
    edge_trim = float(params["edge_trim"])
    trim_count = int(trim_count_raw)
    sigma_limit = float(params["sigma_limit"])
    tft = float(params["tft"])
    tct = float(params["tct"])
    chemistry = params["chemistry"]
    steel_type = str(params["steel_type"])
    coating = str(params["coating"])
    group = str(params["group"])
    mill_name = str(params["mill"])

    if h_xk <= 0 or b_xk <= 0 or sigma_limit <= 0:
        raise ValueError("Толщина готовой полосы, ширина и нормативная характеристика [σ] должны быть больше нуля.")
    if width_multiple < 1 or trim_count not in (1, 2):
        raise ValueError("Кратность ширины должна быть не менее 1, кратность обрезки - 1 или 2.")
    if not (10 <= edge_trim <= 40) or abs(edge_trim / 5 - round(edge_trim / 5)) > 1e-9:
        raise ValueError("Обрезь одной кромки δкр должна соответствовать значениям справочника Excel: 10, 15, 20, 25, 30, 35 или 40 мм. В методическом PDF типичный диапазон указан 20-30 мм.")
    if mill_name not in ROLLING_MILLS:
        raise ValueError("Не выбран тип стана холодной прокатки.")

    c = float(chemistry["C"])
    mn = float(chemistry["Mn"])
    si = float(chemistry["Si"])
    al = float(chemistry["Al"])
    ti = float(chemistry["Ti"])
    mo = float(chemistry["Mo"])
    v = float(chemistry["V"])
    nb = float(chemistry["Nb"])
    if min(c, mn, si, al, ti, mo, v, nb) < 0:
        raise ValueError("Содержание химических элементов не может быть отрицательным.")
    if al >= 1.0:
        raise ValueError("Содержание Al должно быть меньше 1,0 %, чтобы использовать формулу α* из методики.")
    if steel_type not in STEEL_COEFFICIENTS:
        raise ValueError(f"Неизвестный тип стали для расчета εΣ[σ]: {steel_type}.")
    if coating not in ("Без покрытия", "Горячее цинкование"):
        raise ValueError("Выберите вариант покрытия: без покрытия или горячее цинкование.")

    # Формулы (8)-(11): химические характеристики подката.
    c_star = c + mn / 6.0 + si / 3.0
    la_star = ti + mo + v + nb
    if c_star <= 0:
        raise ValueError("Углеродный эквивалент C* равен нулю; проверьте химический состав.")
    alpha_star = (1.0 - al) / c_star
    r_star = (1.0 - la_star) / c_star
    matching_groups = get_matching_groups(c_star, r_star)
    if not matching_groups:
        raise ValueError(
            f"Для состава C*={fmt(c_star, 4)} и r*={fmt(r_star, 4)} не найдена группа I-IV по таблице 2. "
            "Проверьте химический состав или уточните группу марки стали."
        )
    if group not in GROUP_LIMITS:
        raise ValueError("Не выбрана группа марки стали I-IV.")

    group_cfg = GROUP_LIMITS[group]
    if not (group_cfg["tft"][0] <= tft <= group_cfg["tft"][1]):
        raise ValueError(f"Для группы {group} температура конца прокатки TFT должна быть {group_cfg['tft'][0]}-{group_cfg['tft'][1]} °C.")
    if not (group_cfg["tct"][0] <= tct <= group_cfg["tct"][1]):
        raise ValueError(f"Для группы {group} температура смотки TCT должна быть {group_cfg['tct'][0]}-{group_cfg['tct'][1]} °C.")

    # Уравнения предела текучести горячекатаного подката, (8)-(11).
    if group == "I":
        sigma_h = 338.1 - 460.5 * c_star - 4.88 * alpha_star + 0.182 * tft - 0.149 * tct
        sigma_formula = "σH = 338,1 − 460,5·C* − 4,88·α* + 0,182·TFT − 0,149·TCT"
    elif group == "II":
        sigma_h = 619.2 + 291.3 * c_star + 1.495 * r_star - 0.323 * tft - 0.124 * tct
        sigma_formula = "σH = 619,2 + 291,3·C* + 1,495·r* − 0,323·TFT − 0,124·TCT"
    elif group == "III":
        sigma_h = 93.38 + 967.58 * c_star + 43.34 * alpha_star - 14.35 * r_star - 0.151 * tft - 0.02 * tct
        sigma_formula = "σH = 93,38 + 967,58·C* + 43,34·α* − 14,35·r* − 0,151·TFT − 0,020·TCT"
    else:
        sigma_h = 658.0 + 343.3 * c_star - 254.04 * alpha_star + 216.27 * r_star + 0.59 * tft - 0.99 * tct
        sigma_formula = "σH = 658 + 343,3·C* − 254,04·α* + 216,27·r* + 0,59·TFT − 0,99·TCT"
    if sigma_h <= 0 or not math.isfinite(sigma_h):
        raise ValueError("Расчетный предел текучести подката получился неположительным. Проверьте группу и температуры.")

    # Формула (1): ширина горячекатаной заготовки и ширина после обрезки в НТА.
    hot_band_width = b_xk * width_multiple + edge_trim * trim_count
    b0 = hot_band_width - edge_trim
    mill = ROLLING_MILLS[mill_name]
    passes = mill["passes"]
    contact_length = mill["contact_length"]

    # Формулы (3)-(4): суммарное обжатие для обеспечения свойств готового проката.
    coefficient_key = "galvanized" if coating == "Горячее цинкование" else "uncoated"
    coeffs = STEEL_COEFFICIENTS[steel_type][coefficient_key]
    if steel_type in ("DP", "CP", "TRIP"):
        c0, c1, c2, c3 = coeffs
        eps_sigma = c0 + c1 * sigma_limit + c2 * sigma_limit ** 2 + c3 * sigma_limit * h_xk
        eps_formula = f"εΣ[σ] = {c0:g} + ({c1:g})·[σ] + ({c2:g})·[σ]² + ({c3:g})·[σ]·hхк"
    else:
        c0, c1, c2 = coeffs
        exponent = c0 + c1 * sigma_limit + c2 * h_xk
        if exponent > 700:
            raise ValueError("Показатель экспоненты слишком велик; проверьте тип стали и [σ].")
        eps_sigma = math.exp(exponent)
        eps_formula = f"εΣ[σ] = exp({c0:g} + ({c1:g})·[σ] + ({c2:g})·hхк)"

    if not (0.0 <= eps_sigma < 100.0):
        raise ValueError(
            f"Суммарное обжатие для свойств εΣ[σ]={fmt(eps_sigma, 3)}% вне допустимого интервала 0-100%. "
            "Проверьте тип стали и нормативную характеристику [σ]."
        )
    h0_sigma = h_xk / (1.0 - eps_sigma / 100.0)

    # Формула (5): средний коэффициент обжатия по энергосиловым ограничениям.
    eta_bar = (
        4.052
        * (sigma_h ** -0.095)
        * (h_xk ** -0.177)
        * ((b0 / contact_length) ** -0.017)
        * ((b0 / h_xk) ** -0.085)
    )
    if eta_bar <= 1.0 or not math.isfinite(eta_bar):
        raise ValueError(
            f"Средний коэффициент обжатия [η̅]PMW={fmt(eta_bar, 4)} не больше 1. "
            "По формуле методики невозможно получить положительное суммарное обжатие; проверьте входные данные."
        )

    # Формулы (6)-(7): предельное обжатие и рекомендованная толщина подката.
    eps_pmw = 100.0 * (1.0 - 1.0 / (eta_bar ** passes))
    if not (0.0 <= eps_pmw < 100.0):
        raise ValueError("Расчетное обжатие по энергосиловым параметрам получилось вне диапазона 0-100%.")
    h0_pmw = h_xk / (1.0 - eps_pmw / 100.0)
    h0_average = (h0_sigma + h0_pmw) / 2.0
    h0_recommended = round_half_up(h0_average, 1)

    return {
        "h_xk": h_xk,
        "b_xk": b_xk,
        "width_multiple": width_multiple,
        "edge_trim": edge_trim,
        "trim_count": trim_count,
        "hot_band_width": hot_band_width,
        "b0": b0,
        "c_star": c_star,
        "la_star": la_star,
        "alpha_star": alpha_star,
        "r_star": r_star,
        "matching_groups": matching_groups,
        "group": group,
        "tft": tft,
        "tct": tct,
        "sigma_h": sigma_h,
        "sigma_formula": sigma_formula,
        "steel_type": steel_type,
        "coating": coating,
        "sigma_limit": sigma_limit,
        "coefficients": coeffs,
        "eps_formula": eps_formula,
        "eps_sigma": eps_sigma,
        "h0_sigma": h0_sigma,
        "eta_bar": eta_bar,
        "passes": passes,
        "contact_length": contact_length,
        "eps_pmw": eps_pmw,
        "h0_pmw": h0_pmw,
        "h0_average": h0_average,
        "h0_recommended": h0_recommended,
        "hot_band_width_recommended": round_half_up(hot_band_width, 0),
    }


class RollingMillApp:
    def __init__(self, root: tk.Tk, catalogs: dict[str, Any]):
        self.root = root
        self.catalogs = catalogs
        self.open_windows: dict[str, tk.Toplevel] = {}
        self.limits = catalogs["stan_limits"]
        self._setup_style()
        self._build_main()

    def _setup_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"), foreground="#17365D")
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#5B6573")
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("Main.TButton", font=("Segoe UI", 11, "bold"), padding=(12, 14))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8))

    @staticmethod
    def _norm_catalog_key(value: Any) -> str:
        return "".join(str(value or "").casefold().replace("ё", "е").split())

    def _find_steel_record(self, grade: dict[str, Any]) -> dict[str, Any] | None:
        """Возвращает химический состав выбранной марки из Excel, с привязкой к НТД."""
        mark_key = self._norm_catalog_key(grade.get("mark"))
        standard_key = self._norm_catalog_key(grade.get("standard"))
        records = self.catalogs.get("steel_compositions", [])
        exact = [r for r in records
                 if self._norm_catalog_key(r.get("mark")) == mark_key
                 and self._norm_catalog_key(r.get("standard")) == standard_key]
        if exact:
            return exact[0]
        # A fallback is allowed only when a mark resolves to exactly one composition.
        by_mark = [r for r in records if self._norm_catalog_key(r.get("mark")) == mark_key]
        return by_mark[0] if len(by_mark) == 1 else None

    @staticmethod
    def _product_type_for_standard(standard_key: str) -> str:
        if standard_key in TINPLATE_STANDARDS:
            return "ЖЕСТЬ"
        if standard_key in ZINC_COATING_STANDARDS:
            return "ОЦИНКОВАННЫЙ ПРОКАТ"
        return "ХОЛОДНОКАТАНЫЙ ПРОКАТ"

    @staticmethod
    def _steel_family_from_record(record: dict[str, Any] | None) -> str:
        if not record:
            return ""
        raw = str(record.get("steel_type", "")).strip()
        normalized = raw.upper().replace("  ", " ")
        if normalized.startswith("MILD"):
            return "Mild"
        if normalized.startswith("HS IF"):
            return "HS IF"
        if normalized.startswith("BH"):
            return "BH IF"
        if normalized.startswith("HSLA"):
            return "HSLA"
        if normalized.startswith("IF"):
            return "IF"
        if normalized.startswith("TRIP"):
            return "TRIP"
        if normalized.startswith("DP"):
            return "DP"
        if normalized.startswith("CP"):
            return "CP"
        return raw

    @staticmethod
    def _groups_for_chemistry(chemistry: dict[str, Any] | None) -> list[str]:
        if not chemistry:
            return []
        try:
            c = float(chemistry.get("C") or 0)
            mn = float(chemistry.get("Mn") or 0)
            si = float(chemistry.get("Si") or 0)
            ti = float(chemistry.get("Ti") or 0)
            mo = float(chemistry.get("Mo") or 0)
            v = float(chemistry.get("V") or 0)
            nb = float(chemistry.get("Nb") or 0)
            c_star = c + mn / 6.0 + si / 3.0
            r_star = (1.0 - (ti + mo + v + nb)) / c_star if c_star > 0 else float("nan")
            return get_matching_groups(c_star, r_star)
        except (TypeError, ValueError, ZeroDivisionError):
            return []

    def _default_technology_for_order(self, order_data: dict[str, Any] | None) -> str:
        options = self.catalogs.get("technology_options", [])
        names = [str(item.get("name", "")) for item in options]
        if not names:
            return ""
        if not order_data:
            preferred = "ХОЛОДНОКАТАНЫЙ АНО"
        else:
            standard_key = order_data.get("standard_key")
            extras = order_data.get("extras", {})
            coating_value = next(
                (str(value).strip().upper() for name, value in extras.items()
                 if "тип покрытия" in str(name).casefold()),
                "",
            )
            if standard_key in ZINC_COATING_STANDARDS:
                preferred = "ГОРЯЧЕОЦИНКОВАННЫЙ"
            elif standard_key in TINPLATE_STANDARDS:
                # В ГОСТ на жесть ЭЖ — электролитическое лужение, а не цинкование.
                preferred = "ЖЕСТЬ ЭЖ Т" if coating_value.startswith("ЭЖ") else "ЖЕСТЬ ЧЖ Т"
            else:
                preferred = "ХОЛОДНОКАТАНЫЙ АНО"
        return preferred if preferred in names else names[0]

    def _build_main(self) -> None:
        self.root.title("Система заказа и выбора горячекатаного подката")
        self.root.geometry("900x610")
        self.root.minsize(820, 560)

        outer = ttk.Frame(self.root, padding=26)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Система заказа и выбора горячекатаного подката", style="Title.TLabel").pack(anchor="center", pady=(8, 4))
        ttk.Label(
            outer,
            text="Сначала сформируйте заказ по ГОСТ, затем выберите горячекатаный подкат для этого заказа.",
            style="Subtitle.TLabel",
        ).pack(anchor="center", pady=(0, 24))

        standards_frame = ttk.LabelFrame(outer, text="Оформление заказа по ГОСТ", style="Section.TLabelframe", padding=18)
        standards_frame.pack(fill="x", pady=(0, 18))
        for col in range(3):
            standards_frame.columnconfigure(col, weight=1)
        standard_keys = list(STANDARD_TITLES)
        for idx, key in enumerate(standard_keys):
            row, col = divmod(idx, 3)
            button = ttk.Button(
                standards_frame,
                text=STANDARD_TITLES[key],
                style="Main.TButton",
                command=lambda k=key: self.open_gost_form(k),
            )
            button.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")

        podkat_frame = ttk.LabelFrame(outer, text="Технологический расчет", style="Section.TLabelframe", padding=18)
        podkat_frame.pack(fill="x")
        ttk.Button(
            podkat_frame,
            text="Расчет подката отдельно (без оформленного заказа)",
            style="Primary.TButton",
            command=self.open_podkat_form,
        ).pack(fill="x", padx=8, pady=6)

        limits = self.limits
        footer = (
            f"Данные стана из книги CCCCCTM: толщина {fmt(limits['thickness_min'], 2)}-"
            f"{fmt(limits['thickness_max'], 2)} мм; ширина {fmt(limits['width_min'], 0)}-"
            f"{fmt(limits['width_max'], 0)} мм; минимальный наружный диаметр {fmt(limits['outer_diameter_min'], 0)} мм."
        )
        ttk.Label(outer, text=footer, style="Subtitle.TLabel", wraplength=820, justify="center").pack(side="bottom", pady=(18, 0))

    def _open_modal(self, key: str, title: str, geometry: str) -> tk.Toplevel | None:
        existing = self.open_windows.get(key)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            existing.focus_force()
            return None
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry(geometry)
        win.minsize(760, 600)
        win.transient(self.root)
        win.grab_set()
        self.open_windows[key] = win

        def cleanup() -> None:
            try:
                win.grab_release()
            except tk.TclError:
                pass
            self.open_windows.pop(key, None)
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", cleanup)
        return win

    @staticmethod
    def _scrollable_frame(parent: tk.Widget) -> ttk.Frame:
        container = ttk.Frame(parent)
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, highlightthickness=0, background="#F4F6F9")
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = ttk.Frame(canvas, padding=14)
        item = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        return inner

    def open_gost_form(self, standard_key: str) -> None:
        standard = self.catalogs["standards"].get(standard_key)
        if not standard:
            messagebox.showerror("Справочник", f"В справочнике нет данных для {STANDARD_TITLES[standard_key]}.", parent=self.root)
            return
        win = self._open_modal(f"gost:{standard_key}", STANDARD_TITLES[standard_key], "980x780")
        if win is None:
            return
        panel = self._scrollable_frame(win)
        ttk.Label(panel, text=STANDARD_TITLES[standard_key], style="Title.TLabel").pack(anchor="w", pady=(0, 12))

        # Размеры полосы
        dims = ttk.LabelFrame(panel, text="Размеры полосы", style="Section.TLabelframe", padding=12)
        dims.pack(fill="x", pady=6)
        for col in range(4):
            dims.columnconfigure(col, weight=1)

        thickness_values = standard["thickness"]
        width_values = standard["width"]
        inner_values = standard["inner_diameters"]
        max_inner_diameter = self.limits.get("inner_diameter_max")
        available_inner_values = [
            value for value in inner_values
            if max_inner_diameter is None or float(value) <= float(max_inner_diameter)
        ]
        # Строки без собственного НТД не являются марками данного ГОСТ.
        grade_rows = [
            g for g in standard["grades"]
            if g.get("quality") and g.get("mark") and g.get("standard")
        ]
        grade_labels = [
            f"{g['quality']} — {g['mark']} ({g['standard']})"
            for g in grade_rows
        ]
        grade_lookup = dict(zip(grade_labels, grade_rows))

        default_thickness = next((v for v in thickness_values if self.limits["thickness_min"] <= v <= self.limits["thickness_max"]), thickness_values[0] if thickness_values else "")
        default_width = next((v for v in width_values if self.limits["width_min"] <= v <= self.limits["width_max"]), width_values[0] if width_values else "")
        h_var = tk.StringVar(value=str(default_thickness))
        b_var = tk.StringVar(value=str(default_width))
        edge_options = standard.get("edge_options", ["О", "НО"])
        edge_var = tk.StringVar(value="О" if "О" in edge_options else str(edge_options[0]))
        spec_mass_var = tk.StringVar(value="20")
        mass_var = tk.StringVar(value="")
        inner_var = tk.StringVar(value=str(available_inner_values[0]) if available_inner_values else "")
        max_diameters = standard.get("max_diameters") or [standard.get("default_max_diameter", 1850)]
        max_d_var = tk.StringVar(value=str(standard.get("default_max_diameter", max_diameters[0])))
        grade_var = tk.StringVar(value=grade_labels[0] if grade_labels else "")
        outer_var = tk.StringVar(value="—")
        ratio_var = tk.StringVar(value="—")

        self._add_combo(dims, "Толщина, мм", h_var, [str(v) for v in thickness_values], 0, 0)
        self._add_combo(dims, "Ширина, мм", b_var, [str(v) for v in width_values], 0, 2)
        self._add_combo(dims, "Характер кромки", edge_var, edge_options, 1, 0)

        # Параметры рулона
        roll = ttk.LabelFrame(panel, text="Параметры рулона", style="Section.TLabelframe", padding=12)
        roll.pack(fill="x", pady=6)
        for col in range(4):
            roll.columnconfigure(col, weight=1)
        self._add_entry(roll, "Удельная масса рулона, т/м", spec_mass_var, 0, 0)
        self._add_entry(roll, "Масса рулона, т", mass_var, 0, 2)
        self._add_combo(roll, "Внутренний диаметр, мм", inner_var, [str(v) for v in available_inner_values], 1, 0)
        self._add_combo(roll, "Макс. наружный диаметр, мм", max_d_var, [str(v) for v in max_diameters], 1, 2)
        ttk.Label(roll, text="Расчетный наружный диаметр, мм:").grid(row=2, column=0, sticky="w", padx=5, pady=7)
        ttk.Label(roll, textvariable=outer_var, font=("Segoe UI", 10, "bold")).grid(row=2, column=1, sticky="w", padx=5, pady=7)
        ttk.Label(roll, text="Диаметр / ширина:").grid(row=2, column=2, sticky="w", padx=5, pady=7)
        ttk.Label(roll, textvariable=ratio_var, font=("Segoe UI", 10, "bold")).grid(row=2, column=3, sticky="w", padx=5, pady=7)

        # Марка стали и дополнительные свойства
        steel = ttk.LabelFrame(panel, text="Марка стали и свойства", style="Section.TLabelframe", padding=12)
        steel.pack(fill="x", pady=6)
        steel.columnconfigure(1, weight=1)
        self._add_combo(steel, "Качество / марка / НТД", grade_var, grade_labels, 0, 0, columnspan=3)
        extra_vars: list[tuple[str, tk.StringVar]] = []
        extra_row = 1
        for extra in standard["extras"]:
            options = extra.get("options", [])
            var = tk.StringVar(value=str(options[0]) if options else "")
            extra_vars.append((extra["name"], var))
            self._add_combo(steel, extra["name"], var, options, extra_row, 0, columnspan=3)
            extra_row += 1

            # Для каждого типа покрытия показываем только относящиеся к нему классы/отделку.
            dependents = extra.get("dependents")
            if dependents is None and extra.get("dependent"):
                dependents = [extra["dependent"]]
            for dependent in dependents or []:
                dependent_name = dependent["name"]
                options_by_value = dependent.get("options_by_value", {})
                dependent_options = options_by_value.get(var.get(), [])
                dependent_var = tk.StringVar(
                    value=str(dependent_options[0]) if dependent_options else ""
                )
                extra_vars.append((dependent_name, dependent_var))
                dependent_combo = self._add_combo(
                    steel, dependent_name, dependent_var, dependent_options,
                    extra_row, 0, columnspan=3,
                )
                if not dependent_options:
                    dependent_combo.configure(state="disabled")
                extra_row += 1

                def refresh_dependent(
                    parent_var=var, child_var=dependent_var, child_combo=dependent_combo,
                    option_map=options_by_value,
                ) -> None:
                    allowed = option_map.get(parent_var.get(), [])
                    child_combo.configure(values=[str(value) for value in allowed])
                    child_var.set(str(allowed[0]) if allowed else "")
                    child_combo.configure(state="readonly" if allowed else "disabled")

                self._bind_combo_change(var, refresh_dependent)
                refresh_dependent()

        # Химический состав привязывается к марке стали сразу на этапе заказа.
        chemistry_row = len(extra_vars) + 1
        chemistry_box = ttk.LabelFrame(
            steel, text="Химический состав выбранной марки (из Excel, лист «СТАЛЬ» / таблицы ГОСТ)",
            style="Section.TLabelframe", padding=8,
        )
        chemistry_box.grid(row=chemistry_row, column=0, columnspan=4, sticky="ew", padx=4, pady=(8, 4))
        for col in range(10):
            chemistry_box.columnconfigure(col, weight=1)
        chemistry_preview_vars = {element: tk.StringVar(value="—") for element in CHEMICAL_ELEMENTS}
        steel_type_preview = tk.StringVar(value="—")
        chemistry_source_preview = tk.StringVar(value="Состав появится после выбора марки стали.")
        selected_steel_record: dict[str, Any] = {"value": None}
        for idx, element in enumerate(CHEMICAL_ELEMENTS):
            row_i, col_pair = divmod(idx, 5)
            col_i = col_pair * 2
            ttk.Label(chemistry_box, text=element, font=("Segoe UI", 9, "bold")).grid(
                row=row_i, column=col_i, sticky="e", padx=(4, 2), pady=3
            )
            ttk.Label(chemistry_box, textvariable=chemistry_preview_vars[element], width=9).grid(
                row=row_i, column=col_i + 1, sticky="w", padx=(2, 5), pady=3
            )
        type_row = (len(CHEMICAL_ELEMENTS) + 4) // 5
        ttk.Label(chemistry_box, text="Тип стали для расчёта:", font=("Segoe UI", 9, "bold")).grid(
            row=type_row, column=0, columnspan=2, sticky="w", padx=4, pady=(5, 2)
        )
        ttk.Label(chemistry_box, textvariable=steel_type_preview, font=("Segoe UI", 9, "bold")).grid(
            row=type_row, column=2, sticky="w", padx=4, pady=(5, 2)
        )
        ttk.Label(chemistry_box, textvariable=chemistry_source_preview, foreground="#43546A", wraplength=850).grid(
            row=type_row + 1, column=0, columnspan=10, sticky="w", padx=4, pady=(2, 2)
        )

        def update_chemistry_preview(*_args: Any) -> None:
            grade_record = grade_lookup.get(grade_var.get(), {})
            chem_record = self._find_steel_record(grade_record) if grade_record else None
            selected_steel_record["value"] = chem_record
            chemistry = chem_record.get("chemistry", {}) if chem_record else {}
            for element in CHEMICAL_ELEMENTS:
                value = chemistry.get(element) if chemistry else None
                chemistry_preview_vars[element].set(fmt(float(value), 6) if isinstance(value, (int, float)) else "—")
            steel_type_preview.set(chem_record.get("steel_type") or "не указан" if chem_record else "—")
            if chem_record:
                chemistry_source_preview.set(
                    f"Источник: CCCCCTM.xlsx, лист «{chem_record.get('source_sheet', 'СТАЛЬ')}», "
                    f"НТД {chem_record.get('standard', '—')}; состав будет передан на этап выбора подката автоматически."
                )
            else:
                chemistry_source_preview.set(
                    "Для этой марки не найден химический состав в Excel. Заказ можно оформить, "
                    "но расчёт подката для него не будет доступен до добавления состава в справочник."
                )

        self._bind_combo_change(grade_var, update_chemistry_preview)
        update_chemistry_preview()

        status = tk.StringVar(value="Масса рулона рассчитывается как удельная масса × ширина рулона.")
        status_label = ttk.Label(panel, textvariable=status, foreground="#43546A", wraplength=900, justify="left")
        status_label.pack(fill="x", pady=(8, 4))

        def update_mass(_event: Any = None) -> None:
            try:
                w = parse_number(b_var.get(), "Ширина")
                spec = parse_number(spec_mass_var.get(), "Удельная масса")
                mass_var.set(f"{spec * w / 1000.0:.2f}".replace(".", ","))
            except ValueError:
                pass

        self._bind_combo_change(b_var, update_mass)
        self._bind_combo_change(spec_mass_var, update_mass)
        update_mass()

        def calculate_order() -> None:
            try:
                h = parse_number(h_var.get(), "Толщина")
                w = parse_number(b_var.get(), "Ширина")
                mass = parse_number(mass_var.get(), "Масса рулона")
                inner_d = parse_number(inner_var.get(), "Внутренний диаметр")
                max_d = parse_number(max_d_var.get(), "Максимальный наружный диаметр")
                geometry = calculate_coil_geometry(h, w, mass, inner_d)
                outer_d = geometry["outer_diameter_mm"]
                ratio = geometry["diameter_to_width"]
                outer_var.set(fmt(outer_d, 1))
                ratio_var.set(fmt(ratio, 3))
            except ValueError as exc:
                messagebox.showerror("Проверка ввода", str(exc), parent=win)
                return

            errors = validate_order(h, w, mass, inner_d, outer_d, ratio, max_d, self.limits)
            if errors:
                status.set("Обнаружены ограничения. Исправьте поля и выполните проверку повторно.")
                stay = messagebox.askyesno(
                    "Верификация заказа",
                    "Размеры или параметры рулона не соответствуют ограничениям стана:\n\n"
                    + "\n".join(f"• {e}" for e in errors)
                    + "\n\nВернуться к форме и исправить параметры?",
                    parent=win,
                )
                if not stay:
                    win.grab_release()
                    win.destroy()
                    self.open_windows.pop(f"gost:{standard_key}", None)
                return

            grade = grade_lookup.get(grade_var.get(), {})
            steel_record = selected_steel_record.get("value") or (self._find_steel_record(grade) if grade else None)
            chemistry = steel_record.get("chemistry", {}) if steel_record else None
            steel_type = self._steel_family_from_record(steel_record)
            group_suggestions = self._groups_for_chemistry(chemistry)
            chemistry_required = ("C", "Mn", "Si", "Al", "Ti", "Mo", "V", "Nb")
            chemistry_ready = bool(steel_record) and all(
                isinstance((chemistry or {}).get(element), (int, float))
                for element in chemistry_required
            )
            extra_lines = [f"{name}: {var.get()}" for name, var in extra_vars if var.get().strip()]
            result_lines = [
                f"Заказ по {STANDARD_TITLES[standard_key]} сформирован.",
                "",
                f"Толщина × ширина: {fmt(h, 3)} × {fmt(w, 1)} мм",
                f"Кромка: {edge_var.get()}",
                f"Марка стали: {grade.get('mark', 'не выбрана')}",
                f"Качество: {grade.get('quality', '—')}",
                f"Нормативный документ: {grade.get('standard', '—')}",
                *extra_lines,
                "",
                f"Тип стали по Excel: {steel_type or 'не определён'}",
                f"Источник химического состава: {steel_record.get('source_sheet', '—') if steel_record else 'не найден'}",
                f"Химический состав: " + (
                    "; ".join(f"{el}={fmt(float(chemistry[el]), 6)}%" for el in CHEMICAL_ELEMENTS if chemistry and isinstance(chemistry.get(el), (int, float)))
                    if chemistry else "отсутствует в справочнике Excel"
                ),
                f"Группа по C* и r*: {', '.join(group_suggestions) if group_suggestions else 'не определена'}",
                "",
                f"Масса рулона: {fmt(mass, 2)} т",
                f"Внутренний диаметр: {fmt(inner_d, 0)} мм",
                f"Расчетная длина полосы: {fmt(geometry['strip_length_m'], 1)} м",
                f"Наружный диаметр: {fmt(outer_d, 1)} мм",
                f"Диаметр / ширина: {fmt(ratio, 3)}",
                f"Максимальный диаметр по заказу: {fmt(max_d, 0)} мм",
                "",
                "Проверка: толщина, ширина, масса рулона, отношение Д/Ш и наружный диаметр соответствуют заданным ограничениям стана.",
            ]
            status.set("Проверка пройдена: параметры соответствуют ограничениям стана.")
            order_data = {
                "standard_key": standard_key,
                "standard_title": STANDARD_TITLES[standard_key],
                "product_type": self._product_type_for_standard(standard_key),
                "thickness_mm": h,
                "width_mm": w,
                "edge": edge_var.get(),
                "steel_mark": grade.get("mark", "не выбрана"),
                "quality": grade.get("quality", "—"),
                "grade_standard": grade.get("standard", "—"),
                "extras": {name: var.get() for name, var in extra_vars if var.get().strip()},
                "chemistry": chemistry,
                "steel_type": steel_type,
                "chemistry_source": steel_record.get("source_sheet") if steel_record else None,
                "chemistry_record": steel_record,
                "chemistry_ready": chemistry_ready,
                "group_suggestions": group_suggestions,
                "mass_t": mass,
                "inner_diameter_mm": inner_d,
                "outer_diameter_mm": outer_d,
                "max_diameter_mm": max_d,
            }
            result_lines.extend([
                "",
                "Следующий этап: выбор горячекатаного подката для этого заказа.",
                "Размеры готовой полосы и химический состав из Excel будут переданы автоматически." if chemistry_ready else
                "Для выбора подката нужен полный химический состав выбранной марки в Excel (C, Mn, Si, Al, Ti, Mo, V, Nb).",
            ])
            self._show_result(
                win,
                f"Заказ — {STANDARD_TITLES[standard_key]}",
                "\n".join(result_lines),
                next_action=(lambda data=order_data: self.open_podkat_form(data)) if chemistry_ready else None,
                next_action_label="Выбрать подкат для этого заказа",
            )

        buttons = ttk.Frame(panel)
        buttons.pack(fill="x", pady=(14, 8))
        ttk.Button(buttons, text="Сформировать и проверить заказ", style="Primary.TButton", command=calculate_order).pack(side="left", padx=(0, 10))
        ttk.Button(buttons, text="Закрыть", command=lambda: self._close_window(f"gost:{standard_key}", win)).pack(side="left")

    @staticmethod
    def _bind_combo_change(var: tk.StringVar, callback: Any) -> None:
        # The variable trace makes the derived value respond to both selection and keyboard input.
        var.trace_add("write", lambda *_args: callback())

    @staticmethod
    def _add_entry(
        parent: ttk.Frame,
        label: str,
        variable: tk.StringVar,
        row: int,
        col: int,
        columnspan: int = 1,
        width: int = 18,
        readonly: bool = False,
    ) -> ttk.Entry:
        ttk.Label(parent, text=label + ":").grid(row=row, column=col, sticky="w", padx=5, pady=6)
        entry = ttk.Entry(parent, textvariable=variable, width=width)
        entry.grid(row=row, column=col + 1, columnspan=columnspan, sticky="ew", padx=5, pady=6)
        if readonly:
            entry.state(["readonly"])
        return entry

    @staticmethod
    def _add_combo(
        parent: ttk.Frame, label: str, variable: tk.StringVar, values: list[Any],
        row: int, col: int, columnspan: int = 1,
    ) -> ttk.Combobox:
        ttk.Label(parent, text=label + ":").grid(row=row, column=col, sticky="w", padx=5, pady=6)
        combo = ttk.Combobox(parent, textvariable=variable, values=[str(v) for v in values], state="readonly", width=24)
        combo.grid(row=row, column=col + 1, columnspan=columnspan, sticky="ew", padx=5, pady=6)
        return combo

    def _close_window(self, key: str, win: tk.Toplevel) -> None:
        if self.open_windows.get(key) is win:
            self.open_windows.pop(key, None)
        try:
            win.grab_release()
        except tk.TclError:
            pass
        try:
            if win.winfo_exists():
                win.destroy()
        except tk.TclError:
            pass

    def _show_result(
        self,
        parent: tk.Widget,
        title: str,
        text: str,
        next_action: Any | None = None,
        next_action_label: str = "Перейти к следующему этапу",
    ) -> None:
        result = tk.Toplevel(parent)
        result.title(title)
        result.geometry("720x590")
        result.transient(parent)
        result.grab_set()
        area = ScrolledText(result, wrap="word", font=("Consolas", 10), padx=12, pady=12)
        area.pack(fill="both", expand=True, padx=12, pady=12)
        area.insert("1.0", text)
        area.configure(state="disabled")
        actions = ttk.Frame(result)
        actions.pack(fill="x", padx=12, pady=(0, 12))
        if next_action is not None:
            def continue_to_next_step() -> None:
                self._close_window("result", result)
                next_action()
            ttk.Button(
                actions,
                text=next_action_label,
                style="Primary.TButton",
                command=continue_to_next_step,
            ).pack(side="left")
        ttk.Button(
            actions,
            text="Закрыть",
            command=lambda: self._close_window("result", result),
        ).pack(side="right")

    @staticmethod
    def _suggest_podkat_coating(order_data: dict[str, Any]) -> str:
        """Возвращает режим коэффициентов методики, а не тип покрытия готового изделия."""
        standard_key = order_data.get("standard_key")
        if standard_key not in ZINC_COATING_STANDARDS:
            # У ГОСТ 9045/16523 нет поля покрытия; у ГОСТ на жесть ЧЖ/ЭЖ/ГЖ —
            # виды лужения, которые нельзя подменять коэффициентом горячего цинкования.
            return "Без покрытия"

        extras = order_data.get("extras", {})
        coating_value = next(
            (str(value).strip().upper() for name, value in extras.items()
             if "тип цинкового покрытия" in str(name).casefold()),
            "",
        )
        valid_zinc_types = {"ГЦ", "ГЖЦ", "Ц", "ЖЦ", "ЦА", "ЦАМ", "АЦ"}
        return "Горячее цинкование" if coating_value in valid_zinc_types else "Без покрытия"

    def open_podkat_form(self, order_data: dict[str, Any] | None = None) -> None:
        """Окно этапа 2. В связанном режиме химсостав загружается из Excel по марке заказа."""
        existing = self.open_windows.get("podkat")
        if order_data is not None and existing is not None and existing.winfo_exists():
            self._close_window("podkat", existing)
        win = self._open_modal("podkat", "Задание на подкат", "1180x900")
        if win is None:
            return

        panel = self._scrollable_frame(win)
        ttk.Label(panel, text="ЗАДАНИЕ НА ПОДКАТ", style="Title.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Label(
            panel,
            text="Этап 2. Формирование задания на горячекатаный подкат для выбранного заказа.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(0, 10))

        # Надёжно восстанавливаем запись состава по марке и НТД заказа.
        # Это также поддерживает данные заказа, созданные предыдущей сборкой программы.
        record = (order_data or {}).get("chemistry_record") or {}
        if order_data is not None and not record:
            record = self._find_steel_record({
                "mark": order_data.get("steel_mark", ""),
                "standard": order_data.get("grade_standard") or order_data.get("standard_title", ""),
                "quality": order_data.get("quality", ""),
            }) or {}
            if record:
                order_data["chemistry_record"] = record
                order_data["chemistry"] = record.get("chemistry", {})
                order_data["chemistry_source"] = record.get("source_sheet")
                required_for_calculation = ("C", "Mn", "Si", "Al", "Ti", "Mo", "V", "Nb")
                order_data["chemistry_ready"] = all(
                    isinstance(record.get("chemistry", {}).get(k), (int, float))
                    for k in required_for_calculation
                )
        chemistry_full = (
            (record.get("chemistry") if record else None)
            or ((order_data or {}).get("chemistry") if order_data else None)
            or {}
        )

        # ---- Параметры уже оформленного заказа (блок сверху как в образце преподавателя).
        if order_data is not None:
            order_box = ttk.LabelFrame(panel, text="ЗАКАЗАНО — данные из этапа 1", style="Section.TLabelframe", padding=10)
            order_box.pack(fill="x", pady=(0, 8))
            order_items = [
                ("Продукция", order_data.get("product_type", "ХОЛОДНОКАТАНЫЙ ПРОКАТ")),
                ("Нормативный документ", order_data.get("standard_title", "—")),
                ("Марка стали", order_data.get("steel_mark", "—")),
                ("Качество", order_data.get("quality", "—")),
                ("Толщина, мм", fmt(float(order_data.get("thickness_mm", 0)), 3)),
                ("Ширина, мм", fmt(float(order_data.get("width_mm", 0)), 1)),
                ("Кромка", order_data.get("edge", "—")),
                ("Масса рулона заказа, т", fmt(float(order_data.get("mass_t", 0)), 3)),
            ]
            for idx, (label, value) in enumerate(order_items):
                rr, cc = divmod(idx, 4)
                cell = ttk.Frame(order_box)
                cell.grid(row=rr, column=cc, sticky="ew", padx=5, pady=4)
                order_box.columnconfigure(cc, weight=1)
                ttk.Label(cell, text=label, foreground="#58677A").pack(anchor="w")
                ttk.Label(cell, text=str(value), font=("Segoe UI", 9, "bold")).pack(anchor="w")

            if record:
                chemistry_source = (
                    f"CCCCCTM.xlsx → лист «{record.get('source_sheet', 'СТАЛЬ')}» → "
                    f"{record.get('standard', order_data.get('grade_standard', 'НТД'))} → {record.get('mark', 'марка')}"
                )
                chemistry_note = "Химический состав автоматически передан из марки стали, выбранной при оформлении заказа."
            else:
                chemistry_source = "Запись состава не найдена в справочнике Excel."
                chemistry_note = "Для связанного расчёта необходимо проверить марку стали и НТД."
            ttk.Label(order_box, text=chemistry_note + " Источник: " + chemistry_source,
                      wraplength=1100, foreground="#235B35" if record else "#A0442A").grid(
                row=2, column=0, columnspan=4, sticky="w", padx=5, pady=(5, 0)
            )

            # Состав вынесен сразу под карточку заказа, чтобы он был виден на втором этапе
            # и не терялся ниже по длинной прокручиваемой форме.
            top_chemistry_box = ttk.LabelFrame(
                panel, text="ХИМИЧЕСКИЙ СОСТАВ ВЫБРАННОЙ МАРКИ, % (ИЗ EXCEL)",
                style="Section.TLabelframe", padding=9,
            )
            top_chemistry_box.pack(fill="x", pady=(0, 8))
            pairs_per_row = 6
            for pair_col in range(pairs_per_row):
                top_chemistry_box.columnconfigure(pair_col * 2 + 1, weight=1)
            for idx, element in enumerate(CHEMICAL_ELEMENTS):
                row_i, pair_col = divmod(idx, pairs_per_row)
                col_label = pair_col * 2
                raw_value = chemistry_full.get(element)
                value_text = fmt(float(raw_value), 6) if isinstance(raw_value, (int, float)) else "—"
                ttk.Label(top_chemistry_box, text=element, font=("Segoe UI", 9, "bold")).grid(
                    row=row_i, column=col_label, sticky="e", padx=(5, 2), pady=3
                )
                ttk.Label(top_chemistry_box, text=value_text, width=10).grid(
                    row=row_i, column=col_label + 1, sticky="w", padx=(2, 8), pady=3
                )
            type_row = (len(CHEMICAL_ELEMENTS) + pairs_per_row - 1) // pairs_per_row
            ttk.Label(top_chemistry_box, text="Тип стали:", font=("Segoe UI", 9, "bold")).grid(
                row=type_row, column=0, sticky="w", padx=5, pady=(5, 2)
            )
            ttk.Label(top_chemistry_box, text=(record.get("steel_type") or order_data.get("steel_type") or "не указан"),
                      font=("Segoe UI", 9, "bold")).grid(
                row=type_row, column=1, columnspan=2, sticky="w", padx=3, pady=(5, 2)
            )
            ttk.Label(
                top_chemistry_box,
                text="Все элементы показаны для справки; для расчёта используются C, Mn, Si, Al, Ti, Mo, V и Nb. Повторный ввод не требуется.",
                foreground="#235B35", wraplength=1080,
            ).grid(row=type_row + 1, column=0, columnspan=12, sticky="w", padx=5, pady=(2, 2))

        options = self.catalogs.get("technology_options", [])
        if not options:
            options = [{"name": "ХОЛОДНОКАТАНЫЙ АНО", "coefficient": 1.080866025}]
        technology_names = [str(x.get("name", "")) for x in options]
        technology_lookup = {str(x.get("name", "")): float(x.get("coefficient", 1.0)) for x in options}
        technology_default = self._default_technology_for_order(order_data)
        if technology_default not in technology_lookup:
            technology_default = technology_names[0]

        # ---- Дефолты, в том числе состав по выбранной в первом окне марке.
        chemistry_required = ("C", "Mn", "Si", "Al", "Ti", "Mo", "V", "Nb")
        if order_data is not None and (not order_data.get("chemistry_ready", True) or any(not isinstance(chemistry_full.get(k), (int, float)) for k in chemistry_required)):
            messagebox.showerror(
                "Нет данных химического состава",
                "Для выбранной марки стали в Excel отсутствует один или несколько элементов, необходимых для расчёта: "
                + ", ".join(k for k in chemistry_required if not isinstance(chemistry_full.get(k), (int, float)))
                + ". Проверьте лист «СТАЛЬ» и таблицу соответствующего ГОСТ.",
                parent=win,
            )
            self._close_window("podkat", win)
            return

        chemistry_for_calculation = {
            key: float(chemistry_full.get(key, 0.0) or 0.0) for key in CHEMICAL_ELEMENTS
        } if chemistry_full else {
            "C": 0.07, "Mn": 0.28, "Si": 0.05, "Al": 0.05,
            "Ti": 0.001, "Mo": 0.0, "V": 0.003, "Nb": 0.002,
        }
        matching_groups = self._groups_for_chemistry(chemistry_for_calculation)
        family_from_excel = self._steel_family_from_record(record)
        coating_default = self._suggest_podkat_coating(order_data) if order_data else "Без покрытия"
        if not coating_default:
            coating_default = "Без покрытия"

        if order_data is None:
            h_default, b_default = "0,6", "1270"
            edge = "О"
            n_default = "2"
            steel_default = "Mild"
            group_default = "II"
            sigma_default = "353"
            tft_default, tct_default = "860", "640"
            cold_mill_default = "2500 (4 клети)"
            mass_order = 20.0
            inner_default = str(self.catalogs.get("podkat_shop_limits", {}).get("inner_diameter_max_mm", 760))
        else:
            h_default = str(order_data["thickness_mm"]).replace(".", ",")
            b_default = str(order_data["width_mm"]).replace(".", ",")
            edge = str(order_data.get("edge", "")).strip().upper()
            n_default = "2" if edge == "О" else "1"
            steel_default = family_from_excel
            group_default = matching_groups[0] if len(matching_groups) == 1 else (matching_groups[0] if matching_groups else "")
            standard_key = order_data.get("standard_key")
            mark = order_data.get("steel_mark", "")
            sigma_value = SIGMA_LIMIT_DEFAULTS.get((order_data.get("standard_title", ""), mark))
            sigma_default = str(sigma_value).replace(".", ",") if sigma_value is not None else ""
            if group_default in GROUP_LIMITS:
                tft_low, tft_high = GROUP_LIMITS[group_default]["tft"]
                tct_low, tct_high = GROUP_LIMITS[group_default]["tct"]
                tft_default = str(min(max(870, tft_low), tft_high))
                tct_default = str(min(max(630, tct_low), tct_high))
            else:
                tft_default, tct_default = "", ""
            cold_mill_default = "2500 (4 клети)" if standard_key in {"GOST9045", "GOST14918"} else "2000 (5 клетей)"
            mass_order = float(order_data.get("mass_t", 0) or 0)
            inner_default = str(self.catalogs.get("podkat_shop_limits", {}).get("inner_diameter_max_mm", 760))

        hot_mills = self.catalogs.get("hot_rolling_mills", ["PLTCM 2000", "TCM 2500", "TCM 630", "CCRM 1700"])
        hot_mill_default = next((m for m in hot_mills if "2000" in str(m)), str(hot_mills[0]) if hot_mills else "")
        hot_thicknesses = [float(v) for v in self.catalogs.get("hot_band_thicknesses", []) if isinstance(v, (int, float))]
        if not hot_thicknesses:
            hot_thicknesses = [round(x / 10, 1) for x in range(12, 41)]

        # Все переменные формы.
        vars_ = {
            "h_xk": tk.StringVar(value=h_default),
            "b_xk": tk.StringVar(value=b_default),
            "width_multiple": tk.StringVar(value="1"),
            "edge_trim": tk.StringVar(value="20"),
            "trim_count": tk.StringVar(value=n_default),
            "steel_type": tk.StringVar(value=steel_default),
            "coating": tk.StringVar(value=coating_default),
            "sigma_limit": tk.StringVar(value=sigma_default),
            "group": tk.StringVar(value=group_default),
            "tft": tk.StringVar(value=tft_default),
            "tct": tk.StringVar(value=tct_default),
            "mill": tk.StringVar(value=cold_mill_default),
            "technology": tk.StringVar(value=technology_default),
            "hot_mill": tk.StringVar(value=hot_mill_default),
            "width_recommended": tk.StringVar(value="—"),
            "width_assigned": tk.StringVar(value=""),
            "thickness_recommended": tk.StringVar(value="—"),
            "thickness_assigned": tk.StringVar(value=""),
            "shop_mass": tk.StringVar(value=""),
            "inner_diameter": tk.StringVar(value=inner_default),
            "outer_diameter": tk.StringVar(value="—"),
            "diameter_width": tk.StringVar(value="—"),
            "strip_length": tk.StringVar(value="—"),
        }
        # Масса в цех: масса рулона заказа × сквозной расходный коэффициент.
        initial_coefficient = technology_lookup.get(technology_default, 1.0)
        if mass_order > 0:
            vars_["shop_mass"].set(f"{mass_order * initial_coefficient:.3f}".replace(".", ","))

        chemistry_vars: dict[str, tk.StringVar] = {}
        chem_fields = ["C", "Mn", "Si", "Al", "Ti", "Mo", "V", "Nb"]
        for key in chem_fields:
            raw = chemistry_for_calculation.get(key)
            chemistry_vars[key] = tk.StringVar(value=(str(raw).replace(".", ",") if chemistry_full or order_data is None else ""))

        # ---- Блок технологии производства и сквозного расходного коэффициента.
        technology_box = ttk.LabelFrame(panel, text="ТЕХНОЛОГИЯ ПРОИЗВОДСТВА И СУММАРНЫЙ РАСХОДНЫЙ КОЭФФИЦИЕНТ", style="Section.TLabelframe", padding=10)
        technology_box.pack(fill="x", pady=6)
        technology_box.columnconfigure(1, weight=2)
        technology_box.columnconfigure(3, weight=1)
        self._add_combo(technology_box, "Технология", vars_["technology"], technology_names, 0, 0, columnspan=1)
        coefficient_var = tk.StringVar(value=fmt(technology_lookup.get(technology_default, 1.0), 6))
        self._add_entry(technology_box, "Сквозной расходный коэффициент", coefficient_var, 0, 2, readonly=True, width=14)
        self._add_combo(technology_box, "Стан горячей прокатки (ШСГП)", vars_["hot_mill"], [str(x) for x in hot_mills], 1, 0)
        self._add_combo(technology_box, "Стан холодной прокатки", vars_["mill"], list(ROLLING_MILLS), 1, 2)
        ttk.Label(technology_box, text="Температура конца прокатки TFT, °C:").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        tft_entry = ttk.Entry(technology_box, textvariable=vars_["tft"], width=12)
        tft_entry.grid(row=2, column=1, sticky="w", padx=5, pady=5)
        ttk.Label(technology_box, text="Температура смотки TCT, °C:").grid(row=2, column=2, sticky="w", padx=5, pady=5)
        tct_entry = ttk.Entry(technology_box, textvariable=vars_["tct"], width=12)
        tct_entry.grid(row=2, column=3, sticky="w", padx=5, pady=5)
        ttk.Label(technology_box, text="TFT и TCT проверяются по диапазону выбранной группы стали согласно таблице 2 методики.",
                  foreground="#58677A", wraplength=1050).grid(row=3, column=0, columnspan=4, sticky="w", padx=5, pady=(2, 0))

        def update_technology(*_args: Any) -> None:
            value = technology_lookup.get(vars_["technology"].get())
            if value is not None:
                coefficient_var.set(fmt(value, 6))
                if mass_order > 0:
                    try:
                        vars_["shop_mass"].set(fmt(mass_order * value, 3))
                    except tk.TclError:
                        pass

        self._bind_combo_change(vars_["technology"], update_technology)

        # ---- Выбор размеров подката и рекомендуемых/назначаемых значений.
        dims_box = ttk.LabelFrame(panel, text="РАЗМЕРЫ ПОДКАТА В ЦЕХ", style="Section.TLabelframe", padding=10)
        dims_box.pack(fill="x", pady=6)
        width_box = ttk.LabelFrame(dims_box, text="ШИРИНА В ЦЕХ", padding=8)
        width_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=4)
        thickness_box = ttk.LabelFrame(dims_box, text="ТОЛЩИНА В ЦЕХ", padding=8)
        thickness_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=4)
        dims_box.columnconfigure(0, weight=3)
        dims_box.columnconfigure(1, weight=2)
        self._add_combo(width_box, "Кратность ширины m", vars_["width_multiple"], ["1", "2", "3", "4", "5"], 0, 0)
        self._add_combo(width_box, "Количество обрезок кромок nкр", vars_["trim_count"], ["1", "2"], 1, 0)
        self._add_combo(width_box, "Обрезь одной кромки δкр, мм", vars_["edge_trim"], ["10", "15", "20", "25", "30", "35", "40"], 2, 0)
        ttk.Label(width_box, text="В Excel доступны значения 10–40 мм с шагом 5 мм; в PDF типичный диапазон δкр — 20–30 мм.",
                  foreground="#58677A", wraplength=540).grid(row=3, column=0, columnspan=3, sticky="w", padx=5, pady=(0, 4))
        width_box.columnconfigure(1, weight=1)
        ttk.Label(width_box, text="Ширина рекомендованная, мм:").grid(row=4, column=0, sticky="w", padx=5, pady=6)
        ttk.Entry(width_box, textvariable=vars_["width_recommended"], width=12, state="readonly").grid(
            row=4, column=1, sticky="ew", padx=5, pady=6
        )
        ttk.Button(width_box, text="Принять →", command=lambda: accept_width()).grid(
            row=4, column=2, sticky="ew", padx=5, pady=6
        )
        self._add_entry(width_box, "Ширина назначенная, мм", vars_["width_assigned"], 5, 0)

        thickness_box.columnconfigure(1, weight=1)
        ttk.Label(thickness_box, text="Толщина рекомендованная, мм:").grid(row=0, column=0, sticky="w", padx=5, pady=6)
        ttk.Entry(thickness_box, textvariable=vars_["thickness_recommended"], width=10, state="readonly").grid(
            row=0, column=1, sticky="ew", padx=5, pady=6
        )
        ttk.Button(thickness_box, text="Принять →", command=lambda: accept_thickness()).grid(
            row=0, column=2, sticky="ew", padx=5, pady=6
        )
        self._add_combo(thickness_box, "Толщина назначенная, мм", vars_["thickness_assigned"], [fmt(x, 1) for x in hot_thicknesses], 1, 0)
        ttk.Label(thickness_box, text="Назначаемую толщину можно выбрать из сортамента горячекатаного проката в Excel.",
                  foreground="#58677A", wraplength=430).grid(row=2, column=0, columnspan=3, sticky="w", padx=5, pady=(2, 0))

        # ---- Расчетные параметры стали. Химсостав только для standalone editable; для связанного заказа readonly.
        calculation_box = ttk.LabelFrame(panel, text="ИСХОДНЫЕ ДАННЫЕ СТАЛИ ДЛЯ РАСЧЁТА", style="Section.TLabelframe", padding=10)
        calculation_box.pack(fill="x", pady=6)
        for col in range(4):
            calculation_box.columnconfigure(col, weight=1)
        self._add_entry(calculation_box, "Тип стали", vars_["steel_type"], 0, 0, readonly=order_data is not None)
        if order_data is None:
            self._add_combo(calculation_box, "Режим покрытия для коэффициентов", vars_["coating"], ["Без покрытия", "Горячее цинкование"], 0, 2)
        elif order_data.get("standard_key") in ZINC_COATING_STANDARDS:
            self._add_entry(calculation_box, "Режим коэффициентов по цинковому покрытию", vars_["coating"], 0, 2, readonly=True, width=25)
        else:
            standard_key = order_data.get("standard_key")
            if standard_key in TINPLATE_STANDARDS:
                tin_type = str(order_data.get("extras", {}).get("Тип покрытия жести", "")).strip().upper()
                if tin_type == "ГЖ":
                    note = (
                        "Для ГЖ отдельной технологии/строки расхода в листе «РАСХОД» нет; "
                        "по умолчанию подставлена «ЖЕСТЬ ЧЖ Т». Проверьте этот выбор с технологом."
                    )
                elif tin_type == "ЭЖ":
                    note = "Для ЭЖ применена технология «ЖЕСТЬ ЭЖ Т» из листа «РАСХОД»; это лужение, не цинкование."
                else:
                    note = "Для ЧЖ применена технология «ЖЕСТЬ ЧЖ Т» из листа «РАСХОД»; это не цинкование."
            else:
                note = "В выбранной форме ГОСТ нет поля покрытия. Используется базовый режим коэффициентов."
            ttk.Label(calculation_box, text=note, foreground="#58677A", wraplength=1050).grid(
                row=0, column=2, columnspan=2, sticky="w", padx=5, pady=6
            )
        self._add_entry(calculation_box, "Нормативная характеристика [σ], МПа", vars_["sigma_limit"], 1, 0, columnspan=1)
        ttk.Label(calculation_box, text="Mild/IF/DP: Rm max; HS IF/BH IF/HSLA: Rp0,2 min. Для 08Ю СВ пример методички использует 353 МПа; для остальных марок — значение по НТД.",
                  foreground="#58677A", wraplength=1050).grid(row=2, column=0, columnspan=4, sticky="w", padx=5, pady=(0, 3))
        group_values = matching_groups if order_data is not None and matching_groups else ["I", "II", "III", "IV"]
        group_combo = ttk.Combobox(calculation_box, textvariable=vars_["group"], values=group_values,
                                   state="readonly" if order_data is not None and len(matching_groups) == 1 else "normal", width=14)
        ttk.Label(calculation_box, text="Группа стали по C* и r*:").grid(row=3, column=0, sticky="w", padx=5, pady=6)
        group_combo.grid(row=3, column=1, sticky="ew", padx=5, pady=6)
        if order_data is None:
            manual_chem = ttk.LabelFrame(calculation_box, text="Химический состав для отдельного расчёта, %", padding=8)
            manual_chem.grid(row=4, column=0, columnspan=4, sticky="ew", padx=4, pady=5)
            for col in range(8):
                manual_chem.columnconfigure(col, weight=1)
            for idx, key in enumerate(chem_fields):
                rr, cc = divmod(idx, 4)
                ttk.Label(manual_chem, text=key).grid(row=rr * 2, column=cc * 2, sticky="w", padx=4, pady=(2, 0))
                ttk.Entry(manual_chem, textvariable=chemistry_vars[key], width=11).grid(row=rr * 2 + 1, column=cc * 2, sticky="ew", padx=4, pady=(0, 3))
        else:
            ttk.Label(calculation_box, text="Состав выбранной марки загружен из Excel; ручное редактирование в связанном заказе отключено.",
                      foreground="#235B35").grid(row=4, column=0, columnspan=4, sticky="w", padx=5, pady=6)

        # ---- Рулон в цехе: формула геометрии и лимиты листа НТА.
        shop_box = ttk.LabelFrame(panel, text="РУЛОН В ЦЕХЕ — МАССА И ГАБАРИТЫ ПО ЛИСТУ «НТА»", style="Section.TLabelframe", padding=10)
        shop_box.pack(fill="x", pady=6)
        for col in range(4):
            shop_box.columnconfigure(col, weight=1)
        self._add_entry(shop_box, "Масса рулона в цех, т", vars_["shop_mass"], 0, 0)
        self._add_entry(shop_box, "Внутренний диаметр, мм", vars_["inner_diameter"], 0, 2)
        self._add_entry(shop_box, "Расчётный наружный диаметр, мм", vars_["outer_diameter"], 1, 0, readonly=True)
        self._add_entry(shop_box, "Диаметр / ширина", vars_["diameter_width"], 1, 2, readonly=True)
        self._add_entry(shop_box, "Длина полосы в рулоне, м", vars_["strip_length"], 2, 0, readonly=True)
        shop_limits = self.catalogs.get("podkat_shop_limits", {})
        limits_text = (
            f"Ограничения цеха: масса ≤ {fmt(float(shop_limits.get('max_mass_t', 32)), 1)} т; "
            f"Dвн {fmt(float(shop_limits.get('inner_diameter_min_mm', 720)), 0)}–{fmt(float(shop_limits.get('inner_diameter_max_mm', 760)), 0)} мм; "
            f"Dнар {fmt(float(shop_limits.get('outer_diameter_min_mm', 1000)), 0)}–{fmt(float(shop_limits.get('outer_diameter_max_mm', 2200)), 0)} мм; "
            f"D/B ≤ {fmt(float(shop_limits.get('diameter_width_max', 2.2)), 1)}."
        )
        ttk.Label(shop_box, text=limits_text, foreground="#58677A", wraplength=1050).grid(row=3, column=0, columnspan=4, sticky="w", padx=5, pady=4)
        shop_status = tk.StringVar(value="После назначения толщины и ширины подката нажмите «Проверить рулон в цехе».")
        ttk.Label(shop_box, textvariable=shop_status, wraplength=1050, foreground="#43546A").grid(row=4, column=0, columnspan=4, sticky="w", padx=5, pady=4)

        suggestions = tk.StringVar(value="Подходящие группы по C* и r*: —")
        if record:
            c_star = float(chemistry_full["C"]) + float(chemistry_full["Mn"]) / 6 + float(chemistry_full["Si"]) / 3
            la_star = sum(float(chemistry_full.get(k) or 0) for k in ("Ti", "Mo", "V", "Nb"))
            r_star = (1 - la_star) / c_star if c_star else float("nan")
            suggestions.set(f"C* = {fmt(c_star, 5)}%; r* = {fmt(r_star, 5)}. Группа по таблице 2: {', '.join(matching_groups) if matching_groups else 'не определена'}.")
        else:
            self._update_group_suggestions(chemistry_vars, suggestions)
        ttk.Label(panel, textvariable=suggestions, foreground="#284B74", wraplength=1100).pack(anchor="w", pady=(4, 6))

        result_frame = ttk.LabelFrame(panel, text="РЕЗУЛЬТАТ И ХОД РАСЧЁТА", style="Section.TLabelframe", padding=8)
        result_frame.pack(fill="both", expand=True, pady=6)
        result_text = ScrolledText(result_frame, height=18, wrap="word", font=("Consolas", 9), padx=8, pady=8)
        result_text.pack(fill="both", expand=True)
        result_text.insert("1.0", "Выберите технологию и параметры. Нажмите «Рассчитать рекомендованные размеры».")
        result_text.configure(state="disabled")
        last_result: dict[str, Any] = {}
        last_params: dict[str, Any] = {}

        def set_result(text: str) -> None:
            result_text.configure(state="normal")
            result_text.delete("1.0", "end")
            result_text.insert("1.0", text)
            result_text.configure(state="disabled")

        def get_assigned_geometry(show_errors: bool = True) -> tuple[dict[str, float] | None, list[str]]:
            errors: list[str] = []
            try:
                h0 = parse_number(vars_["thickness_assigned"].get(), "Назначенная толщина подката")
                b0 = parse_number(vars_["width_assigned"].get(), "Назначенная ширина подката")
                mass = parse_number(vars_["shop_mass"].get(), "Масса рулона в цех")
                inner_d = parse_number(vars_["inner_diameter"].get(), "Внутренний диаметр рулона")
                geom = calculate_coil_geometry(h0, b0, mass, inner_d)
            except ValueError as exc:
                if show_errors:
                    messagebox.showerror("Проверка рулона", str(exc), parent=win)
                return None, [str(exc)]
            max_mass = float(shop_limits.get("max_mass_t", 32))
            inner_min = float(shop_limits.get("inner_diameter_min_mm", 720))
            inner_max = float(shop_limits.get("inner_diameter_max_mm", 760))
            outer_min = float(shop_limits.get("outer_diameter_min_mm", 1000))
            outer_max = float(shop_limits.get("outer_diameter_max_mm", 2200))
            ratio_max = float(shop_limits.get("diameter_width_max", 2.2))
            if mass > max_mass:
                errors.append(f"Масса рулона {fmt(mass, 3)} т превышает максимум {fmt(max_mass, 1)} т.")
            if not inner_min <= inner_d <= inner_max:
                errors.append(f"Внутренний диаметр {fmt(inner_d, 1)} мм вне диапазона {fmt(inner_min, 0)}–{fmt(inner_max, 0)} мм.")
            if not outer_min <= geom["outer_diameter_mm"] <= outer_max:
                errors.append(f"Наружный диаметр {fmt(geom['outer_diameter_mm'], 1)} мм вне диапазона {fmt(outer_min, 0)}–{fmt(outer_max, 0)} мм.")
            if geom["diameter_to_width"] > ratio_max:
                errors.append(f"Отношение D/B={fmt(geom['diameter_to_width'], 3)} больше допустимого {fmt(ratio_max, 1)}.")
            vars_["outer_diameter"].set(fmt(geom["outer_diameter_mm"], 1))
            vars_["diameter_width"].set(fmt(geom["diameter_to_width"], 3))
            vars_["strip_length"].set(fmt(geom["strip_length_m"], 1))
            status_msg = "Рулон соответствует ограничениям цеха НТА." if not errors else "Рулон не соответствует ограничениям: " + " ".join(errors)
            shop_status.set(status_msg)
            if show_errors and errors:
                messagebox.showwarning("Верификация рулона в цехе", "Обнаружены ограничения:\n\n" + "\n".join("• " + e for e in errors), parent=win)
            return geom, errors

        def accept_width() -> None:
            value = vars_["width_recommended"].get()
            if value and value != "—":
                vars_["width_assigned"].set(value)

        def accept_thickness() -> None:
            value = vars_["thickness_recommended"].get()
            if value and value != "—":
                # Pick the nearest catalogue thickness if the exact value is not available.
                try:
                    recommended = parse_number(value, "Рекомендуемая толщина")
                    chosen = min(hot_thicknesses, key=lambda x: abs(x - recommended))
                    vars_["thickness_assigned"].set(fmt(chosen, 1))
                except ValueError:
                    vars_["thickness_assigned"].set(value)

        def calculate() -> None:
            if order_data is not None and not record:
                messagebox.showerror("Нет химсостава", "Нельзя выполнить связанный расчет: химический состав для выбранной марки не найден в Excel.", parent=win)
                return
            try:
                p = {
                    "h_xk": parse_number(vars_["h_xk"].get(), "Толщина готовой полосы hхк"),
                    "b_xk": parse_number(vars_["b_xk"].get(), "Ширина готовой полосы bхк"),
                    "width_multiple": parse_number(vars_["width_multiple"].get(), "Кратность ширины m"),
                    "edge_trim": parse_number(vars_["edge_trim"].get(), "Обрезь одной кромки δкр"),
                    "trim_count": parse_number(vars_["trim_count"].get(), "Количество обрезок nкр"),
                    "steel_type": vars_["steel_type"].get(),
                    "coating": vars_["coating"].get(),
                    "sigma_limit": parse_number(vars_["sigma_limit"].get(), "Нормативная характеристика [σ]"),
                    "group": vars_["group"].get(),
                    "tft": parse_number(vars_["tft"].get(), "Температура конца прокатки TFT"),
                    "tct": parse_number(vars_["tct"].get(), "Температура смотки TCT"),
                    "mill": vars_["mill"].get(),
                    "chemistry": {key: parse_number(chemistry_vars[key].get(), key) for key in chemistry_vars},
                }
                result = calculate_subcoil(p)
            except (ValueError, KeyError, OverflowError) as exc:
                messagebox.showerror("Ошибка исходных данных", str(exc), parent=win)
                return

            if p["group"] not in result["matching_groups"]:
                message = (
                    f"По химическому составу получены группы: {', '.join(result['matching_groups'])}.\n"
                    f"Выбрана группа {p['group']}. Продолжить с выбранной группой?"
                )
                if not messagebox.askyesno("Проверка группы стали", message, parent=win):
                    return

            vars_["width_recommended"].set(fmt(result["hot_band_width_recommended"], 0))
            vars_["thickness_recommended"].set(fmt(result["h0_recommended"], 1))
            if not vars_["width_assigned"].get().strip():
                accept_width()
            if not vars_["thickness_assigned"].get().strip():
                accept_thickness()
            # Recalculate shop mass from the selected technology; user may then adjust the field if required.
            coeff = technology_lookup.get(vars_["technology"].get(), 1.0)
            coefficient_var.set(fmt(coeff, 6))
            geom, geom_errors = get_assigned_geometry(show_errors=False)

            last_result.clear()
            last_result.update(result)
            last_params.clear()
            last_params.update(p)
            report = self._format_subcoil_report(result, p, order_data)
            additional = [
                "", "6. Задание на подкат по форме этапа 2",
                f"Продукция: {order_data.get('product_type', 'ХОЛОДНОКАТАНЫЙ ПРОКАТ') if order_data else 'отдельный расчет'}",
                f"Технология: {vars_['technology'].get()}",
                f"Сквозной расходный коэффициент: {fmt(coeff, 6)}",
                f"Стан горячей прокатки (ШСГП): {vars_['hot_mill'].get()}",
                f"Назначенная толщина подката: {vars_['thickness_assigned'].get()} мм",
                f"Назначенная ширина подката: {vars_['width_assigned'].get()} мм",
                f"Масса рулона в цех: {vars_['shop_mass'].get()} т",
                f"Внутренний диаметр рулона: {vars_['inner_diameter'].get()} мм",
            ]
            if geom:
                additional.extend([
                    f"Расчётная длина полосы в рулоне: {fmt(geom['strip_length_m'], 1)} м",
                    "Формулы рулона: L = G/(ρ·h·b); D = 2·√(1000·L·h/π + (dвн/2)²)",
                    f"Расчётный наружный диаметр рулона: {fmt(geom['outer_diameter_mm'], 1)} мм",
                    f"Отношение D/B: {fmt(geom['diameter_to_width'], 3)}",
                    "Проверка рулона: " + ("соответствует ограничениям НТА" if not geom_errors else "НЕ соответствует ограничениям НТА: " + "; ".join(geom_errors)),
                ])
            else:
                additional.append("Геометрию рулона пока не удалось рассчитать: проверьте назначенные размеры, массу и внутренний диаметр.")
            if order_data is not None:
                additional.append("Химический состав получен автоматически из Excel по марке стали, выбранной на этапе 1.")
            set_result(report + "\n" + "\n".join(additional))

        def update_group_from_chemistry(*_args: Any) -> None:
            self._update_group_suggestions(chemistry_vars, suggestions)
            try:
                c = parse_number(chemistry_vars["C"].get(), "C")
                mn = parse_number(chemistry_vars["Mn"].get(), "Mn")
                si = parse_number(chemistry_vars["Si"].get(), "Si")
                ti = parse_number(chemistry_vars["Ti"].get(), "Ti")
                mo = parse_number(chemistry_vars["Mo"].get(), "Mo")
                v = parse_number(chemistry_vars["V"].get(), "V")
                nb = parse_number(chemistry_vars["Nb"].get(), "Nb")
                c_star = c + mn / 6 + si / 3
                r_star = (1 - (ti + mo + v + nb)) / c_star
                matches = get_matching_groups(c_star, r_star)
                if matches and order_data is None:
                    vars_["group"].set(matches[0])
            except (ValueError, ZeroDivisionError):
                pass

        if order_data is None:
            for var in chemistry_vars.values():
                var.trace_add("write", update_group_from_chemistry)

        actions = ttk.Frame(panel)
        actions.pack(fill="x", pady=(8, 10))
        ttk.Button(actions, text="Рассчитать рекомендованные размеры", style="Primary.TButton", command=calculate).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Проверить рулон в цехе", command=lambda: get_assigned_geometry(True)).pack(side="left", padx=4)
        if order_data is None:
            ttk.Button(actions, text="Пример 1 — Mild", command=lambda: load_example("Пример 1 - Mild, стан 2500")).pack(side="left", padx=4)
            ttk.Button(actions, text="Пример 2 — HSLA", command=lambda: load_example("Пример 2 - HSLA, стан 2000")).pack(side="left", padx=4)
            ttk.Button(actions, text="Пример 3 — DP", command=lambda: load_example("Пример 3 - DP, горячее цинкование")).pack(side="left", padx=4)
        ttk.Button(actions, text="Закрыть", command=lambda: self._close_window("podkat", win)).pack(side="right")

        def load_example(example_key: str) -> None:
            data = EXAMPLES[example_key]
            for key in ("h_xk", "b_xk", "width_multiple", "edge_trim", "trim_count", "steel_type", "coating", "sigma_limit", "group", "tft", "tct", "mill"):
                vars_[key].set(str(data[key]).replace(".", ",") if isinstance(data[key], float) else str(data[key]))
            for key, value in data["chemistry"].items():
                chemistry_vars[key].set(str(value).replace(".", ","))
            self._update_group_suggestions(chemistry_vars, suggestions)
            set_result(f"Загружены исходные данные: {example_key}.\\nНажмите «Рассчитать рекомендованные размеры».\\n")

        # When the user selects a different technology, update coefficient and estimated shop mass.
        # Existing mass remains editable because actual coil mass may be specified by process instructions.

    @staticmethod
    def _update_group_suggestions(chemistry_vars: dict[str, tk.StringVar], target: tk.StringVar) -> None:
        try:
            c = parse_number(chemistry_vars["C"].get(), "C")
            mn = parse_number(chemistry_vars["Mn"].get(), "Mn")
            si = parse_number(chemistry_vars["Si"].get(), "Si")
            ti = parse_number(chemistry_vars["Ti"].get(), "Ti")
            mo = parse_number(chemistry_vars["Mo"].get(), "Mo")
            v = parse_number(chemistry_vars["V"].get(), "V")
            nb = parse_number(chemistry_vars["Nb"].get(), "Nb")
            c_star = c + mn / 6.0 + si / 3.0
            r_star = (1.0 - (ti + mo + v + nb)) / c_star if c_star > 0 else float("nan")
            matched = get_matching_groups(c_star, r_star)
            text = ", ".join(matched) if matched else "не определены"
            target.set(f"C* = {fmt(c_star, 4)}%; r* = {fmt(r_star, 4)}. Подходящие группы по таблице 2: {text}.")
        except ValueError:
            target.set("Подходящие группы по C* и r*: заполните химический состав числовыми значениями.")

    @staticmethod
    def _format_subcoil_report(r: dict[str, Any], p: dict[str, Any], order_data: dict[str, Any] | None = None) -> str:
        coeffs = r["coefficients"]
        group_range = GROUP_LIMITS[r["group"]]
        lines = [
            "РЕЗУЛЬТАТ ВЫБОРА РАЗМЕРОВ ГОРЯЧЕКАТАНОГО ПОДКАТА",
            "=" * 62,
            "1. Химические характеристики стали",
            f"C* = C + Mn/6 + Si/3 = {fmt(r['c_star'], 5)} %",
            f"LA* = Ti + Mo + V + Nb = {fmt(r['la_star'], 5)} %",
            f"α* = (1 − Al)/C* = {fmt(r['alpha_star'], 5)}",
            f"r* = (1 − LA*)/C* = {fmt(r['r_star'], 5)}",
            f"Подходящие группы по таблице 2: {', '.join(r['matching_groups'])}",
            f"Выбранная группа: {r['group']}  (C*: {group_range['c_min']}-{group_range['c_max']}; r*: {group_range['r_min']}-{group_range['r_max']})",
            f"TFT = {fmt(r['tft'], 0)} °C; TCT = {fmt(r['tct'], 0)} °C",
            r["sigma_formula"],
            f"σH = {fmt(r['sigma_h'], 3)} МПа",
            "",
            "2. Ширина подката (формула 1)",
            f"B = bхк·m + δкр·nкр = {fmt(r['b_xk'], 1)}·{r['width_multiple']} + {fmt(r['edge_trim'], 1)}·{r['trim_count']} = {fmt(r['hot_band_width'], 1)} мм",
            f"b0 = B − δкр = {fmt(r['hot_band_width'], 1)} − {fmt(r['edge_trim'], 1)} = {fmt(r['b0'], 1)} мм",
            "",
            "3. Суммарное обжатие для обеспечения свойств (формулы 3-4)",
            f"Тип стали: {r['steel_type']}; режим коэффициентов по покрытию: {r['coating']}",
            f"[σ] = {fmt(r['sigma_limit'], 2)} МПа",
            f"Коэффициенты: c0={coeffs[0]:g}; c1={coeffs[1]:g}; c2={coeffs[2]:g}" + (f"; c3={coeffs[3]:g}" if len(coeffs) == 4 else ""),
            r["eps_formula"],
            f"εΣ[σ] = {fmt(r['eps_sigma'], 3)} %",
            f"H0[σ] = hхк / (1 − εΣ[σ]/100) = {fmt(r['h0_sigma'], 4)} мм",
            "",
            "4. Ограничение по энергосиловым параметрам (формулы 5-6)",
            f"Стан: {p['mill']}; число клетей N={r['passes']}; Lро={fmt(r['contact_length'], 0)} мм",
            "[η̅]PMW = 4,052·σH⁻⁰·⁰⁹⁵·hхк⁻⁰·¹⁷⁷·(b0/Lро)⁻⁰·⁰¹⁷·(b0/hхк)⁻⁰·⁰⁸⁵",
            f"[η̅]PMW = {fmt(r['eta_bar'], 5)}",
            f"εΣ[PMW] = 100·(1 − 1/[η̅]PMWᴺ) = {fmt(r['eps_pmw'], 3)} %",
            f"H0[PMW] = hхк / (1 − εΣ[PMW]/100) = {fmt(r['h0_pmw'], 4)} мм",
            "",
            "5. Рекомендуемые размеры",
            f"H0 = (H0[σ] + H0[PMW])/2 = ({fmt(r['h0_sigma'], 4)} + {fmt(r['h0_pmw'], 4)})/2 = {fmt(r['h0_average'], 4)} мм",
            f"Рекомендуемая толщина подката: {fmt(r['h0_recommended'], 1)} мм",
            f"Рекомендуемая ширина горячекатаной полосы: {fmt(r['hot_band_width_recommended'], 0)} мм",
            "",
            "Примечание: расчет выполнен с сохранением полной точности промежуточных значений; до 0,1 мм округляется итоговая толщина.",
        ]
        if order_data is not None:
            extras_text = ", ".join(f"{k}: {v}" for k, v in order_data.get("extras", {}).items()) or "—"
            order_lines = [
                "РАСЧЕТ ПОДКАТА ДЛЯ СФОРМИРОВАННОГО ЗАКАЗА",
                "=" * 62,
                f"Нормативный документ: {order_data['standard_title']}",
                f"Готовая полоса: {fmt(order_data['thickness_mm'], 3)} × {fmt(order_data['width_mm'], 1)} мм",
                f"Кромка: {order_data.get('edge', '—')}; качество: {order_data.get('quality', '—')}",
                f"Марка стали: {order_data.get('steel_mark', '—')} ({order_data.get('grade_standard', '—')})",
                f"Дополнительные свойства заказа: {extras_text}",
                f"Источник химического состава: CCCCCTM.xlsx, лист «{order_data.get('chemistry_source') or '—'}»",
                "Химический состав, %: " + ("; ".join(f"{k}={fmt(float(v), 6)}" for k, v in (order_data.get("chemistry") or {}).items() if isinstance(v, (int, float))) or "не передан"),
                "",
            ]
            lines = order_lines + lines
        return "\n".join(lines)


def run_self_tests() -> None:
    """Контрольные расчеты методики и проверка передачи состава из Excel."""
    for label, example in EXAMPLES.items():
        params = {**{k: v for k, v in example.items() if k != "chemistry"}, "chemistry": example["chemistry"]}
        out = calculate_subcoil(params)
        print(
            f"{label}: B={out['hot_band_width_recommended']:.0f} мм; "
            f"σH={out['sigma_h']:.2f} МПа; H0={out['h0_recommended']:.1f} мм"
        )
    first = calculate_subcoil({**EXAMPLES["Пример 1 - Mild, стан 2500"], "chemistry": EXAMPLES["Пример 1 - Mild, стан 2500"]["chemistry"]})
    second = calculate_subcoil({**EXAMPLES["Пример 2 - HSLA, стан 2000"], "chemistry": EXAMPLES["Пример 2 - HSLA, стан 2000"]["chemistry"]})
    third = calculate_subcoil({**EXAMPLES["Пример 3 - DP, горячее цинкование"], "chemistry": EXAMPLES["Пример 3 - DP, горячее цинкование"]["chemistry"]})
    assert first["hot_band_width"] == 1310 and abs(first["sigma_h"] - 312) < 1
    assert second["hot_band_width"] == 1290 and abs(second["sigma_h"] - 385) < 1
    assert third["hot_band_width"] == 1240

    catalogs = load_catalogs()
    # Проверка, что покрытия и наборы полей не смешаны между разными ГОСТ.
    for key in STANDARDS_WITHOUT_COATING_FIELD:
        names = {str(x.get("name", "")).casefold() for x in catalogs["standards"][key]["extras"]}
        assert not any("покрыт" in name for name in names), f"Лишнее поле покрытия в {key}"
    assert {g["standard"] for g in catalogs["standards"]["GOST13345"]["grades"]} == {"ГОСТ 13345"}
    assert catalogs["standards"]["GOST13345"]["edge_options"] == ["О"]
    assert catalogs["standards"]["GOST52204"]["edge_options"] == ["О"]
    assert catalogs["standards"]["GOST9045"]["edge_options"] == ["НО", "О"]
    assert catalogs["standards"]["GOST52246"]["edge_options"] == ["НО", "О"]
    assert catalogs["standards"]["GOST14918"]["edge_options"] == ["НО", "О"]
    tinplate_13345 = next(
        item for item in catalogs["standards"]["GOST13345"]["extras"]
        if item["name"] == "Тип покрытия жести"
    )
    assert tinplate_13345["dependents"][0]["options_by_value"]["ЧЖ"] == []
    tinplate_52204 = next(
        item for item in catalogs["standards"]["GOST52204"]["extras"]
        if item["name"] == "Тип покрытия жести"
    )
    electro_class = next(x for x in tinplate_52204["dependents"] if x["name"] == "Класс электролитического покрытия")
    assert electro_class["options_by_value"]["ЭЖ"] and not electro_class["options_by_value"]["ЧЖ"]
    zinc_14918 = next(
        item for item in catalogs["standards"]["GOST14918"]["extras"]
        if item["name"] == "Тип цинкового покрытия"
    )
    zinc_classes = next(x for x in zinc_14918["dependents"] if x["name"] == "Класс покрытия, г/м²")
    assert len(zinc_classes["options_by_value"]["ЦАМ"]) == 16
    assert catalogs["standards"]["GOST9045"]["max_diameters"] == [1200, 1850, 2200]
    assert catalogs["stan_limits"]["inner_diameter_max"] == 600
    valid_geom = calculate_coil_geometry(0.6, 1270, 20, 600)
    valid_errors = validate_order(
        0.6, 1270, 20, 600, valid_geom["outer_diameter_mm"],
        valid_geom["diameter_to_width"], 2200, catalogs["stan_limits"],
    )
    assert not valid_errors, valid_errors
    invalid_geom = calculate_coil_geometry(0.6, 1270, 20, 610)
    invalid_errors = validate_order(
        0.6, 1270, 20, 610, invalid_geom["outer_diameter_mm"],
        invalid_geom["diameter_to_width"], 2200, catalogs["stan_limits"],
    )
    assert any("Внутренний диаметр" in item for item in invalid_errors)
    assert {x["name"] for x in catalogs["standards"]["GOST52246"]["extras"]} >= {"Тип цинкового покрытия", "Отделка поверхности"}
    assert {x["name"] for x in catalogs["standards"]["GOST14918"]["extras"]} >= {"Тип цинкового покрытия", "Отделка поверхности"}
    assert RollingMillApp._suggest_podkat_coating({
        "standard_key": "GOST9045", "extras": {}, "chemistry_record": {"steel_type": "Mild D"}
    }) == "Без покрытия"
    assert RollingMillApp._suggest_podkat_coating({
        "standard_key": "GOST13345", "extras": {"Тип покрытия жести": "ГЖ"}
    }) == "Без покрытия"
    assert RollingMillApp._suggest_podkat_coating({
        "standard_key": "GOST52246", "extras": {"Тип цинкового покрытия": "ГЦ"}
    }) == "Горячее цинкование"
    assert RollingMillApp._suggest_podkat_coating({
        "standard_key": "GOST14918", "extras": {"Тип цинкового покрытия": "ЦА"}
    }) == "Горячее цинкование"
    assert RollingMillApp._product_type_for_standard("GOST9045") == "ХОЛОДНОКАТАНЫЙ ПРОКАТ"
    assert RollingMillApp._product_type_for_standard("GOST13345") == "ЖЕСТЬ"
    assert RollingMillApp._product_type_for_standard("GOST52246") == "ОЦИНКОВАННЫЙ ПРОКАТ"
    app_for_test = RollingMillApp.__new__(RollingMillApp)
    app_for_test.catalogs = catalogs
    assert app_for_test._default_technology_for_order({
        "standard_key": "GOST52246", "extras": {"Тип цинкового покрытия": "ГЦ"}
    }) == "ГОРЯЧЕОЦИНКОВАННЫЙ"
    assert app_for_test._default_technology_for_order({
        "standard_key": "GOST13345", "extras": {"Тип покрытия жести": "ЭЖ"}
    }) == "ЖЕСТЬ ЭЖ Т"
    assert app_for_test._default_technology_for_order({
        "standard_key": "GOST13345", "extras": {"Тип покрытия жести": "ГЖ"}
    }) == "ЖЕСТЬ ЧЖ Т"  # Fallback; the workbook has no dedicated GЖ route.
    mark_record = next(
        (item for item in catalogs.get("steel_compositions", [])
         if item.get("mark") == "08Ю СВ" and item.get("standard") == "ГОСТ 9045"),
        None,
    )
    assert mark_record is not None, "В Excel-справочнике отсутствует марка 08Ю СВ / ГОСТ 9045."
    chemistry = mark_record["chemistry"]
    required = ("C", "Mn", "Si", "Al", "Ti", "Mo", "V", "Nb")
    assert all(isinstance(chemistry.get(key), (int, float)) for key in required)
    c_star = chemistry["C"] + chemistry["Mn"] / 6 + chemistry["Si"] / 3
    la_star = chemistry["Ti"] + chemistry["Mo"] + chemistry["V"] + chemistry["Nb"]
    r_star = (1 - la_star) / c_star
    assert get_matching_groups(c_star, r_star) == ["I"]
    linked_example = calculate_subcoil({
        "h_xk": 0.6, "b_xk": 1250, "width_multiple": 1, "edge_trim": 20, "trim_count": 1,
        "steel_type": "Mild", "coating": "Без покрытия", "sigma_limit": 353,
        "group": "I", "tft": 870, "tct": 630, "mill": "2500 (4 клети)",
        "chemistry": {key: float(chemistry.get(key) or 0) for key in required},
    })
    assert linked_example["hot_band_width_recommended"] == 1270
    technology = next(x for x in catalogs["technology_options"] if x["name"] == "ХОЛОДНОКАТАНЫЙ АНО")
    assert abs(float(technology["coefficient"]) - 1.080866025) < 1e-8
    coil = calculate_coil_geometry(2.4, 1270, 25.0 * technology["coefficient"], 760)
    assert 1000 <= coil["outer_diameter_mm"] <= 2200
    if sys.stdout is not None:
        print(
            "Связанный пример 08Ю СВ: химсостав загружен из Excel, группа I, "
            f"B={linked_example['hot_band_width_recommended']:.0f} мм, H0={linked_example['h0_recommended']:.1f} мм; "
            f"Kрасх={technology['coefficient']:.6f}, Dнар={coil['outer_diameter_mm']:.1f} мм"
        )
        print("Контрольные проверки пройдены.")


def main() -> None:
    if "--self-test" in sys.argv:
        run_self_tests()
        return
    try:
        catalogs = load_catalogs()
    except Exception as exc:
        # The error is printed if the GUI cannot be started because the data package is missing.
        if sys.stderr is not None:
            print(str(exc), file=sys.stderr)
        try:
            tmp = tk.Tk()
            tmp.withdraw()
            messagebox.showerror("Не удалось запустить программу", str(exc), parent=tmp)
            tmp.destroy()
        except tk.TclError:
            pass
        return
    root = tk.Tk()
    RollingMillApp(root, catalogs)
    root.mainloop()


if __name__ == "__main__":
    main()
