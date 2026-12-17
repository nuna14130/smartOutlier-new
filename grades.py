import io
import re
import json
import base64
import hashlib
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

try:
    from i18n import get_lang, t
except Exception:
    def get_lang() -> str:
        lang = st.session_state.get("language", "ar") if hasattr(st, "session_state") else "ar"
        return "en" if lang == "en" else "ar"

    def t(key: str, **kwargs) -> str:
        val = {"grades": "تحليل الدرجات"}.get(key, key) if get_lang() == "ar" else {"grades": "Grade Analysis"}.get(key, key)
        return val.format(**kwargs) if kwargs else val

STORAGE_ROOT = Path(__file__).with_name("grades_storage")


# =====================================
# نصوص الصفحة ثنائية اللغة
# =====================================

_GR_TEXT = {
    "ar": {
        "crumb_root": "MetricA",
        "crumb_sec": "تحليل الدرجات",
        "title": "تحليل الدرجات",
        "sub": "تحليل إحصائي دقيق للدرجات الأكاديمية باستخدام طريقتي IQR و Z-Score",
        "err_saved": "تعذر قراءة الملفات المحفوظة: {error}",
        "sec_data": "بيانات الطلاب",
        "sec_data_desc": "اختاري مصدر ملف الدرجات سواء برفع ملف جديد أو فتح ملف محفوظ",
        "src_label": "مصدر البيانات",
        "src_upload": "رفع ملف جديد",
        "src_saved": "ملفاتي المحفوظة",
        "upload_lbl": "ارفعي ملف الدرجات",
        "upload_btn_text": "رفع ملف",
        "hint_title": "ملاحظة مهمة",
        "hint_body": "ابدئي برفع ملف Excel أو CSV، ويُفضَّل معاينة الملف والتأكد من صحة البيانات وجودة التنسيق قبل التحليل.",
        "select_sheet": "اختاري ورقة العمل",
        "err_read": "تعذر قراءة الملف: {error}",
        "select_saved": "اختاري الملف المحفوظ",
        "err_open": "تعذر فتح الملف: {error}",
        "empty_file": "الملف لا يحتوي على بيانات.",
        "meta_file": "الملف: {name}",
        "meta_rows": "عدد السجلات: {count}",
        "meta_cols": "عدد الأعمدة: {count}",
        "sec_review": "مراجعة البيانات",
        "sec_review_desc": "استعرضي جدول الدرجات وعدّلي القيم مباشرة قبل التحليل",
        "exp_review": "عرض الجدول وتعديل الدرجات",
        "sec_save": "حفظ الملفات",
        "sec_save_desc": "احفظي ملف الدرجات أو التعديلات للرجوع إليها لاحقًا",
        "login_to_save": "سجّلي الدخول حتى تتمكني من حفظ ملفات الدرجات.",
        "exp_save_now": "حفظ الملف الحالي",
        "saved_name_lbl": "اسم الملف المحفوظ",
        "btn_save_new": "حفظ كملف جديد",
        "warn_name": "اكتبي اسمًا للملف.",
        "ok_saved": "تم حفظ الملف بشكل مستقل.",
        "err_save": "تعذر حفظ الملف: {error}",
        "btn_update": "حفظ التعديلات على هذا الملف",
        "ok_updated": "تم حفظ التعديلات.",
        "err_update": "تعذر حفظ التعديلات: {error}",
        "pop_delete": "حذف هذا الملف",
        "warn_delete": "سيُحذف هذا الملف فقط، ولا يمكن التراجع.",
        "btn_confirm_del": "تأكيد الحذف",
        "err_delete": "تعذر حذف الملف: {error}",
        "exp_copy": "حفظ نسخة مستقلة",
        "copy_name_lbl": "اسم النسخة",
        "copy_prefix": "نسخة من {name}",
        "btn_save_copy": "حفظ النسخة",
        "ok_copy": "تم حفظ نسخة مستقلة.",
        "err_copy": "تعذر حفظ النسخة: {error}",
        "no_numeric": "لا توجد أعمدة رقمية مناسبة للتحليل.",
        "sec_select": "تحديد الدرجات والإعدادات الإحصائية",
        "sec_select_desc": "يمكن اختيار عمود واحد أو عدة أعمدة، ويُحلَّل كل عمود بشكل مستقل",
        "multi_cols": "اختاري أعمدة الدرجات المطلوب تحليلها",
        "exp_stats": "الإعدادات الإحصائية",
        "method_lbl": "طريقة اكتشاف القيم الشاذة",
        "z_thresh": "عتبة Z-Score",
        "btn_run": "تحليل البيانات",
        "warn_select": "اختاري عمود درجات واحدًا على الأقل.",
        "info_rerun": "تم تغيير البيانات أو الإعدادات. اضغطي تحليل البيانات لتحديث النتائج.",
        "sec_results": "نتائج التحليل",
        "kpi_analyzed": "القيم المحللة",
        "kpi_outliers": "القيم الشاذة",
        "kpi_normal": "القيم الطبيعية",
        "cap_counts": "الأعداد تمثل قيم الدرجات في الأعمدة المحددة، وليس بالضرورة عدد الطلاب.",
        "warn_invalid": "توجد {count} قيمة غير صالحة لم تدخل في الحسابات.",
        "tab_outliers": "القيم الشاذة",
        "tab_summary": "الملخص الإحصائي",
        "tab_all": "جميع النتائج",
        "no_outliers": "لم تُكتشف قيم شاذة وفق الطريقة المختارة.",
        "cap_outlier": "القيمة الشاذة غير معتادة إحصائيًا، ولا تعني بالضرورة وجود خطأ.",
        "btn_download": "⬇️ تحميل التقرير الإحصائي Excel",
        "outcomes_title": "قياس تحقيق المستهدف ومخرجات التعلم",
        "outcomes_desc": "حددي المستهدف، ثم اربطي أعمدة الدرجات بمخرجات المقرر CLOs ومخرجات البرنامج PLOs.",
        "target_label": "النسبة المستهدفة (%)",
        "clo_label": "أعمدة مخرجات المقرر (CLOs)",
        "plo_label": "أعمدة مخرجات البرنامج (PLOs)",
        "max_score": "الدرجة العظمى للعمود",
        "clo_results": "نتائج تحقيق CLOs",
        "plo_results": "نتائج تحقيق PLOs",
        "outcome": "المخرج",
        "source_column": "عمود الدرجات",
        "attainment": "نسبة التحقيق (%)",
        "target_status": "حالة المستهدف",
        "achieved": "متحقق",
        "not_achieved": "غير متحقق",
        "overall_attainment": "نسبة التحقيق الإجمالية",
        "choose_outcome": "اختاري عمودًا واحدًا على الأقل لعرض قياس المخرجات.",
    },
    "en": {
        "crumb_root": "MetricA",
        "crumb_sec": "Grade Analysis",
        "title": "Grade Analysis",
        "sub": "Accurate statistical analysis of academic grades using IQR and Z-Score methods",
        "err_saved": "Could not load saved files: {error}",
        "sec_data": "Student Data",
        "sec_data_desc": "Choose your grade data source by uploading a new file or opening a saved one",
        "src_label": "Data source",
        "src_upload": "Upload new file",
        "src_saved": "My saved files",
        "upload_lbl": "Upload grades file",
        "upload_btn_text": "Browse files",
        "hint_title": "Important Note",
        "hint_body": "Start by uploading an Excel or CSV file, and preview the table to verify data quality before running analysis.",
        "select_sheet": "Select worksheet",
        "err_read": "Could not read file: {error}",
        "select_saved": "Select saved file",
        "err_open": "Could not open file: {error}",
        "empty_file": "The file contains no data.",
        "meta_file": "File: {name}",
        "meta_rows": "Records: {count}",
        "meta_cols": "Columns: {count}",
        "sec_review": "Review Data",
        "sec_review_desc": "Preview the grades table and edit values directly before running analysis",
        "exp_review": "Show table and edit grades",
        "sec_save": "Save Files",
        "sec_save_desc": "Save your grade file or edits for future access",
        "login_to_save": "Log in to save your grade files.",
        "exp_save_now": "Save current file",
        "saved_name_lbl": "Saved file name",
        "btn_save_new": "Save as new file",
        "warn_name": "Please enter a file name.",
        "ok_saved": "File saved independently.",
        "err_save": "Could not save file: {error}",
        "btn_update": "Save changes to this file",
        "ok_updated": "Changes saved.",
        "err_update": "Could not save changes: {error}",
        "pop_delete": "Delete this file",
        "warn_delete": "Only this file will be deleted and cannot be undone.",
        "btn_confirm_del": "Confirm delete",
        "err_delete": "Could not delete file: {error}",
        "exp_copy": "Save independent copy",
        "copy_name_lbl": "Copy name",
        "copy_prefix": "Copy of {name}",
        "btn_save_copy": "Save copy",
        "ok_copy": "Independent copy saved.",
        "err_copy": "Could not save copy: {error}",
        "no_numeric": "No suitable numeric columns found for analysis.",
        "sec_select": "Select Grades & Statistical Settings",
        "sec_select_desc": "Select one or multiple columns; each column is analyzed independently",
        "multi_cols": "Select grade columns to analyze",
        "exp_stats": "Statistical settings",
        "method_lbl": "Outlier detection method",
        "z_thresh": "Z-Score threshold",
        "btn_run": "Analyze Data",
        "warn_select": "Select at least one grade column.",
        "info_rerun": "Data or settings changed. Click Analyze Data to update results.",
        "sec_results": "Analysis Results",
        "kpi_analyzed": "Analyzed values",
        "kpi_outliers": "Outliers",
        "kpi_normal": "Normal values",
        "cap_counts": "Counts represent grade values in the selected columns, not necessarily student counts.",
        "warn_invalid": "{count} invalid value(s) were excluded from calculations.",
        "tab_outliers": "Outliers",
        "tab_summary": "Statistical Summary",
        "tab_all": "All Results",
        "no_outliers": "No outliers detected with the selected method.",
        "cap_outlier": "An outlier is statistically unusual and does not necessarily indicate an error.",
        "btn_download": "⬇️ Download Statistical Report (Excel)",
        "outcomes_title": "Target & Learning Outcomes Attainment",
        "outcomes_desc": "Set the target, then map grade columns to Course Learning Outcomes (CLOs) and Program Learning Outcomes (PLOs).",
        "target_label": "Target percentage (%)",
        "clo_label": "Course Learning Outcomes columns (CLOs)",
        "plo_label": "Program Learning Outcomes columns (PLOs)",
        "max_score": "Maximum score for this column",
        "clo_results": "CLO Attainment Results",
        "plo_results": "PLO Attainment Results",
        "outcome": "Outcome",
        "source_column": "Grade column",
        "attainment": "Attainment (%)",
        "target_status": "Target status",
        "achieved": "Achieved",
        "not_achieved": "Not achieved",
        "overall_attainment": "Overall attainment",
        "choose_outcome": "Select at least one column to measure outcomes.",
    },
}


def _gt(key: str, **kwargs) -> str:
    lang = get_lang()
    val = _GR_TEXT[lang].get(key)
    if val is None:
        return t(key, **kwargs)
    return val.format(**kwargs) if kwargs else val


# =====================================
# أيقونات SVG نظيفة مطابقة لهوية MetricA
# =====================================

def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("utf-8")


def _hero_chart_svg() -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">'
        '<defs>'
        '<linearGradient id="grBar1" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#35C2C1"/>'
        '<stop offset="100%" stop-color="#4F8EE8"/>'
        '</linearGradient>'
        '<linearGradient id="grBar2" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#4F8EE8"/>'
        '<stop offset="100%" stop-color="#6D5BD0"/>'
        '</linearGradient>'
        '<linearGradient id="grBar3" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#6D5BD0"/>'
        '<stop offset="100%" stop-color="#8B5CF6"/>'
        '</linearGradient>'
        '</defs>'
        '<rect x="10" y="30" width="11" height="24" rx="5.5" fill="url(#grBar1)"/>'
        '<rect x="26.5" y="18" width="11" height="36" rx="5.5" fill="url(#grBar2)"/>'
        '<rect x="43" y="10" width="11" height="44" rx="5.5" fill="url(#grBar3)"/>'
        '</svg>'
    )
    return f'<img src="data:image/svg+xml;base64,{_b64(svg)}" width="52" height="52" alt="">'


def _cloud_upload_svg() -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 46" fill="none">'
        '<defs>'
        '<linearGradient id="grCloud" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#35C2C1"/>'
        '<stop offset="50%" stop-color="#4F8EE8"/>'
        '<stop offset="100%" stop-color="#6D5BD0"/>'
        '</linearGradient>'
        '</defs>'
        '<path d="M19 37H46C52.1 37 57 32.3 57 26.5C57 21.1 52.8 16.7 47.4 16.1C45.3 9.7 39.2 5 32 5C23.5 5 16.5 11.5 15.8 19.8C10.9 21 7 25.3 7 30.5C7 34.1 10 37 13.8 37H19Z" '
        'stroke="url(#grCloud)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M32 33V19M26 24L32 18L38 24" stroke="url(#grCloud)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>'
    )
    return f"data:image/svg+xml;base64,{_b64(svg)}"


def _mini_icon_svg(kind: str, size: int = 20) -> str:
    icons = {
        "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
        "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z"/>',
        "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
        "save": '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>',
        "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
        "chart": '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
        "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.7.5 1.2 1.3 1.3 2.1h4.4c.1-.8.6-1.6 1.3-2.1A6 6 0 0 0 12 3z"/>',
    }
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="#4F8EE8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f'{icons[kind]}</svg>'
    )
    return f'<img src="data:image/svg+xml;base64,{_b64(svg)}" width="{size}" height="{size}" style="vertical-align:middle;" alt="">'


# =====================================
# المستخدم وتخزين الملفات ببايثون
# =====================================

def current_user():
    try:
        return int(st.session_state.get("user_id"))
    except (TypeError, ValueError):
        return None


def get_user_storage_dir(user_id):
    user_dir = STORAGE_ROOT / f"user_{user_id}"
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir


def get_index_path(user_id):
    return get_user_storage_dir(user_id) / "index.json"


def read_index(user_id):
    index_path = get_index_path(user_id)
    if not index_path.exists():
        return []
    try:
        return json.loads(index_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def write_index(user_id, records):
    index_path = get_index_path(user_id)
    index_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def list_saved(user_id):
    records = read_index(user_id)
    records_sorted = sorted(records, key=lambda item: item["id"], reverse=True)
    return [
        (item["id"], item["filename"], item["updated_at"])
        for item in records_sorted
    ]


def load_saved(user_id, file_id):
    records = read_index(user_id)
    target = next((item for item in records if item["id"] == file_id), None)
    if target is None:
        raise ValueError("الملف غير موجود.")

    data_file = get_user_storage_dir(user_id) / target["storage_file"]
    if not data_file.exists():
        raise ValueError("ملف البيانات غير موجود على القرص.")

    return pd.read_json(
        io.StringIO(data_file.read_text(encoding="utf-8")),
        orient="split",
    )


def save_data(user_id, filename, df):
    name = filename.strip() or "درجات بدون اسم"
    records = read_index(user_id)
    next_id = max((item["id"] for item in records), default=0) + 1
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    storage_file = f"grades_{next_id}.json"

    data_file = get_user_storage_dir(user_id) / storage_file
    data_file.write_text(
        df.to_json(orient="split", force_ascii=False),
        encoding="utf-8",
    )

    records.append({
        "id": next_id,
        "filename": name,
        "storage_file": storage_file,
        "created_at": now_str,
        "updated_at": now_str,
    })
    write_index(user_id, records)


def update_data(user_id, file_id, df):
    records = read_index(user_id)
    target = next((item for item in records if item["id"] == file_id), None)
    if target is None:
        raise ValueError("الملف غير موجود.")

    data_file = get_user_storage_dir(user_id) / target["storage_file"]
    data_file.write_text(
        df.to_json(orient="split", force_ascii=False),
        encoding="utf-8",
    )

    target["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    write_index(user_id, records)


def delete_data(user_id, file_id):
    records = read_index(user_id)
    target = next((item for item in records if item["id"] == file_id), None)
    if target is not None:
        data_file = get_user_storage_dir(user_id) / target["storage_file"]
        if data_file.exists():
            data_file.unlink()

    remaining = [item for item in records if item["id"] != file_id]
    write_index(user_id, remaining)


# =====================================
# قراءة الملفات
# =====================================

def read_file(upload, sheet=None):
    content = upload.getvalue()

    if upload.name.lower().endswith(".csv"):
        for encoding in ("utf-8-sig", "cp1256", "latin1"):
            try:
                return pd.read_csv(
                    io.BytesIO(content),
                    encoding=encoding
                )
            except UnicodeDecodeError:
                continue

        raise ValueError("تعذر قراءة ملف CSV.")

    return pd.read_excel(
        io.BytesIO(content),
        sheet_name=sheet if sheet is not None else 0
    )


def get_sheets(upload):
    return pd.ExcelFile(
        io.BytesIO(upload.getvalue())
    ).sheet_names


def export_report(data, results, summary, settings):
    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            sheet_name="البيانات",
            index=False
        )

        results.to_excel(
            writer,
            sheet_name="نتائج التحليل",
            index=False
        )

        summary.to_excel(
            writer,
            sheet_name="الملخص الإحصائي",
            index=False
        )

        settings.to_excel(
            writer,
            sheet_name="إعدادات التحليل",
            index=False
        )

    return output.getvalue()


# =====================================
# التحليل الإحصائي
# =====================================

def numeric_columns(df):
    excluded_exact = {
        "id",
        "identifier",
        "phone",
        "mobile",
        "student id",
        "student number",
        "member_number",
        "رقم الطالب",
        "الرقم الجامعي",
        "رقم الهوية",
        "الجوال",
        "الهوية"
    }

    columns = []

    for col in df.columns:
        name = str(col).strip().lower()

        if name in excluded_exact:
            continue

        if any(x in name for x in (
            "رقم الطالب",
            "الرقم الجامعي",
            "رقم الهوية",
            "student id",
            "student number"
        )):
            continue

        values = pd.to_numeric(
            df[col],
            errors="coerce"
        )

        if values.notna().any():
            columns.append(col)

    return columns


def analyze_column(values, method, threshold):
    values = pd.to_numeric(
        values,
        errors="coerce"
    )

    valid = values.dropna()

    if len(valid) < 4:
        raise ValueError(
            "يحتاج كل عمود إلى أربع درجات رقمية على الأقل."
        )

    mean = float(valid.mean())
    median = float(valid.median())
    std = float(valid.std(ddof=0))

    if std > 0:
        z = (values - mean) / std
    else:
        z = pd.Series(
            0.0,
            index=values.index
        )

    q1 = float(valid.quantile(0.25))
    q3 = float(valid.quantile(0.75))
    iqr = q3 - q1

    if method == "IQR":
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr

        flags = (
            (values < lower) |
            (values > upper)
        )
    else:
        lower = mean - threshold * std
        upper = mean + threshold * std
        flags = z.abs() > threshold

    return {
        "values": values,
        "flags": flags.fillna(False),
        "z": z,
        "mean": mean,
        "median": median,
        "std": std,
        "q1": q1,
        "q3": q3,
        "iqr": iqr,
        "lower": lower,
        "upper": upper,
        "count": len(valid)
    }


def analyze_data(df, columns, method, threshold):
    result_rows = []
    summary_rows = []

    identifier = next(
        (
            c for c in df.columns
            if c not in columns
            and any(
                x in str(c).lower()
                for x in (
                    "اسم",
                    "name",
                    "student",
                    "الرقم الجامعي"
                )
            )
        ),
        None
    )

    for col in columns:
        stats = analyze_column(
            df[col],
            method,
            threshold
        )

        summary_rows.append({
            "عمود الدرجات": str(col),
            "عدد القيم الصالحة": stats["count"],
            "المتوسط": round(stats["mean"], 3),
            "الوسيط": round(stats["median"], 3),
            "الانحراف المعياري": round(stats["std"], 3),
            "Q1": round(stats["q1"], 3),
            "Q3": round(stats["q3"], 3),
            "IQR": round(stats["iqr"], 3),
            "الحد الأدنى": round(stats["lower"], 3),
            "الحد الأعلى": round(stats["upper"], 3),
            "القيم الشاذة": int(
                stats["flags"].sum()
            )
        })

        for pos in range(len(df)):
            value = stats["values"].iloc[pos]
            z_value = stats["z"].iloc[pos]

            if pd.isna(value):
                status = "غير صالحة"
            elif bool(stats["flags"].iloc[pos]):
                status = "شاذة"
            else:
                status = "طبيعية"

            student = (
                str(df[identifier].iloc[pos])
                if identifier is not None
                else f"السجل {pos + 1}"
            )

            result_rows.append({
                "رقم الصف": pos + 1,
                "الطالب / السجل": student,
                "مكوّن التقييم": str(col),
                "الدرجة": value,
                "Z-Score": (
                    round(float(z_value), 3)
                    if pd.notna(z_value)
                    else np.nan
                ),
                "الحالة": status
            })

    return (
        pd.DataFrame(result_rows),
        pd.DataFrame(summary_rows)
    )


def input_signature(df, columns, method, threshold):
    payload = (
        df.to_json(
            orient="split",
            date_format="iso"
        )
        + repr(columns)
        + method
        + str(threshold)
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


# =====================================
# بناء وتنسيق واجهة تحليل الدرجات (HTML + CSS)
# =====================================

def _md_html(html_str: str) -> None:
    st.markdown(" ".join(html_str.split()), unsafe_allow_html=True)


def _apply_grades_theme() -> None:
    is_ar = get_lang() == "ar"
    dark = st.session_state.get("theme", "light") == "dark" if hasattr(st, "session_state") else False
    page_dir = "rtl" if is_ar else "ltr"
    text_align = "right" if is_ar else "left"
    cloud_uri = _cloud_upload_svg()

    card_bg = "#151E32" if dark else "rgba(255,255,255,0.96)"
    card_line = "#263449" if dark else "#E6EAF6"
    navy_col = "#F1F5FF" if dark else "#1B2A6B"
    navy_soft_col = "#CBD5E1" if dark else "#34457F"
    muted_col = "#94A3B8" if dark else "#7C89AB"
    pill_bg = "#1E293B" if dark else "#EEF2FF"
    drop_bg = "#1A253C" if dark else "#F7F9FF"
    input_bg = "#1A253C" if dark else "#F8FAFF"
    hero_bg = (
        "linear-gradient(125deg, #16223A 0%, #1D2948 55%, #23284A 100%)"
        if dark
        else "linear-gradient(125deg, #F3F8FF 0%, #F7F7FF 52%, #F1F6FF 100%)"
    )
    app_bg = (
        "radial-gradient(circle at 10% 10%, rgba(59,130,246,.16), transparent 26%),"
        "radial-gradient(circle at 90% 15%, rgba(139,92,246,.16), transparent 26%),"
        "linear-gradient(135deg,#0B1120,#0F172A,#162036)"
        if dark
        else "radial-gradient(circle at 0% 0%, rgba(120,170,255,.22), transparent 28%),"
        "radial-gradient(circle at 100% 100%, rgba(150,130,255,.18), transparent 30%),"
        "linear-gradient(135deg,#FBFBFF 0%,#F6F7FF 55%,#F9F8FF 100%)"
    )

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800;900&display=swap');

        :root {{
            --navy:#1B2A6B;
            --navy-soft:#34457F;
            --muted:#7C89AB;
            --line:#E6EAF6;
            --purple:#6D5BD0;
            --blue:#4F8EE8;
            --teal:#35C2C1;
            --card:#FFFFFF;
        }}

        html {{
            scroll-behavior: auto !important;
            overflow-anchor: none !important;
        }}

        .stApp,
        [data-testid="stAppViewContainer"],
        section.main {{
            direction: {page_dir};
            text-align: {text_align};
            font-family: 'Tajawal', 'Segoe UI', sans-serif;
            background: {app_bg};
            background-attachment: fixed;
            overflow-anchor: none !important;
        }}

        button, input, textarea, label, p {{
            font-family: 'Tajawal', 'Segoe UI', sans-serif;
        }}

        /* حماية أيقونات Streamlit (مثل سهم st.expander) حتى لا يظهر اسمها كنص مثل keyboard_arrow */
        [data-testid="stIconMaterial"],
        span[data-testid="stIconMaterial"],
        [class*="material-symbols"] {{
            font-family: 'Material Symbols Rounded' !important;
        }}

        .gr-breadcrumb {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 6px 14px;
            border-radius: 999px;
            background: {card_bg};
            border: 1px solid {card_line};
            color: {muted_col};
            font-size: 13px;
            font-weight: 700;
            margin-bottom: 14px;
            box-shadow: 0 4px 12px rgba(60,75,150,.04);
        }}

        .gr-breadcrumb strong {{
            color: {navy_col};
            font-weight: 900;
        }}

        .gr-header-card {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 30px 32px;
            border-radius: 22px;
            background: {hero_bg};
            border: 1px solid {card_line};
            box-shadow: 0 12px 30px rgba(60,75,150,.06);
            margin-bottom: 18px;
            text-align: center;
        }}

        .gr-title-row {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 14px;
            margin-bottom: 8px;
        }}

        .gr-title {{
            font-size: 40px;
            font-weight: 900;
            color: {navy_col};
            margin: 0;
            line-height: 1.2;
        }}

        .gr-sub {{
            font-size: 16px;
            color: {muted_col};
            margin: 0;
            font-weight: 500;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 20px !important;
            border: 1px solid {card_line} !important;
            background: {card_bg};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
            overflow-anchor: none !important;
        }}

        .gr-sec-head {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 4px;
        }}

        .gr-sec-title {{
            font-size: 21px;
            font-weight: 900;
            color: {navy_col};
            margin: 0;
        }}

        .gr-sec-desc {{
            font-size: 13.5px;
            color: {muted_col};
            margin-bottom: 14px;
        }}

        [data-testid="stFileUploaderDropzone"] {{
            display: flex !important;
            align-items: center !important;
            justify-content: space-between !important;
            gap: 14px !important;
            flex-wrap: wrap !important;
            background: {drop_bg} !important;
            border: 1.5px dashed #B9C8F0 !important;
            border-radius: 18px !important;
            padding: 18px 22px !important;
            min-height: 112px;
        }}

        [data-testid="stFileUploaderDropzone"]::before {{
            content: "";
            display: inline-block;
            width: 52px;
            height: 38px;
            background: url("{cloud_uri}") center/contain no-repeat;
            flex-shrink: 0;
        }}

        [data-testid="stFileUploaderDropzoneInstructions"] {{
            flex: 1 1 200px;
            margin: 0 !important;
        }}

        [data-testid="stFileUploaderDropzoneInstructions"] small {{
            font-size: 12.5px !important;
            color: {muted_col} !important;
            font-weight: 700 !important;
            direction: ltr !important;
            display: inline-block !important;
        }}

        [data-testid="stFileUploaderDropzone"] button:first-of-type {{
            background: #FFFFFF !important;
            color: #1B2A6B !important;
            border: 1px solid #D5DDF5 !important;
            border-radius: 12px !important;
            padding: 8px 20px !important;
            font-weight: 800 !important;
            font-size: 14px !important;
            box-shadow: 0 4px 12px rgba(60,75,150,.06) !important;
            flex-shrink: 0;
        }}

        [data-testid="stFileUploaderDropzone"] button:first-of-type::after,
        [data-testid="stFileUploaderDropzone"] button:first-of-type::before {{
            content: none !important;
            display: none !important;
        }}

        [data-testid="stFileUploaderFile"] {{
            background: {card_bg} !important;
            border: 1px solid {card_line} !important;
            border-radius: 12px !important;
            padding: 8px 12px !important;
            margin-top: 8px !important;
        }}

        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {{
            background: {input_bg} !important;
            border-radius: 12px !important;
            border: 1px solid {card_line} !important;
        }}

        .gr-hint-card {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 14px;
            padding: 18px 24px;
            border-radius: 18px;
            background: linear-gradient(90deg, rgba(53,194,193,.12) 0%, rgba(109,91,208,.12) 100%);
            border: 1px solid {card_line};
            box-shadow: 0 8px 22px rgba(60,75,150,.05);
            margin-top: 16px;
            text-align: center;
        }}

        .gr-hint-title {{
            font-size: 15px;
            font-weight: 900;
            color: {navy_col};
            margin-bottom: 2px;
        }}

        .gr-hint-text {{
            font-size: 13.5px;
            font-weight: 600;
            color: {navy_soft_col};
        }}

        .gr-meta-bar {{
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
            margin: 12px 0 16px;
        }}

        .gr-meta-pill {{
            padding: 6px 15px;
            border-radius: 50px;
            background: {pill_bg};
            border: 1px solid {card_line};
            color: {navy_col};
            font-size: 13px;
            font-weight: 800;
        }}

        .gr-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 16px;
            margin: 10px 0 12px;
        }}

        .gr-kpi-card {{
            padding: 18px 22px;
            border-radius: 18px;
            background: {card_bg};
            border: 1px solid {card_line};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
        }}

        .gr-kpi-label {{
            font-size: 15px;
            font-weight: 800;
            color: {navy_soft_col};
            margin-bottom: 6px;
        }}

        .gr-kpi-val {{
            font-size: 36px;
            font-weight: 900;
            color: {navy_col};
            line-height: 1.15;
        }}

        .gr-kpi-val.purple {{ color: var(--purple); }}
        .gr-kpi-val.teal {{ color: #17A97C; }}

        div.stButton > button[kind="primary"],
        div.stDownloadButton > button {{
            min-height: 46px;
            border: none !important;
            border-radius: 14px !important;
            color: #FFFFFF !important;
            font-size: 15px !important;
            font-weight: 800 !important;
            background: linear-gradient(90deg,#35C2C1 0%,#4F8EE8 52%,#6D5BD0 100%) !important;
            box-shadow: 0 9px 22px rgba(95,100,220,.22) !important;
            transition: .2s !important;
        }}

        div.stButton > button:not([kind="primary"]) {{
            min-height: 44px;
            border-radius: 12px !important;
            background: {card_bg} !important;
            color: {navy_col} !important;
            border: 1px solid {card_line} !important;
            font-size: 14px !important;
            font-weight: 800 !important;
            transition: .2s !important;
        }}

        div.stButton > button:hover,
        div.stDownloadButton > button:hover {{
            transform: translateY(-2px);
        }}

        @media (max-width: 900px) {{
            .gr-title {{ font-size: 28px; }}
            .gr-kpi-grid {{ grid-template-columns: 1fr; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# =====================================
# واجهة تحليل الدرجات
# =====================================

def _outcome_attainment_table(dataframe, columns, target, prefix):
    """Calculate pooled attainment: earned points / possible points * 100."""
    rows = []
    total_earned = 0.0
    total_possible = 0.0

    for index, column in enumerate(columns, start=1):
        max_score = float(st.number_input(
            f"{_gt('max_score')}: {column}",
            min_value=0.01,
            value=100.0,
            step=1.0,
            key=f"_outcome_max_{prefix}_{str(column)}"
        ))
        values = pd.to_numeric(dataframe[column], errors="coerce").dropna()
        if values.empty:
            continue

        earned = float(values.sum())
        possible = float(len(values) * max_score)
        attainment = (earned / possible * 100.0) if possible else 0.0
        total_earned += earned
        total_possible += possible

        rows.append({
            _gt("outcome"): f"{prefix}{index}",
            _gt("source_column"): str(column),
            _gt("attainment"): round(attainment, 2),
            _gt("target_status"): (
                _gt("achieved") if attainment >= target
                else _gt("not_achieved")
            ),
        })

    table = pd.DataFrame(rows)
    overall = (
        total_earned / total_possible * 100.0
        if total_possible else None
    )
    return table, overall


def show_grades_page():
    _apply_grades_theme()

    _md_html(
        f"""
        <div class="gr-breadcrumb">
            {_mini_icon_svg("home", 16)}
            <strong>{_gt("crumb_root")}</strong>
            <span>‹</span>
            <span>{_gt("crumb_sec")}</span>
        </div>
        <div class="gr-header-card">
            <div class="gr-title-row">
                {_hero_chart_svg()}
                <h1 class="gr-title">{_gt("title")}</h1>
            </div>
            <p class="gr-sub">{_gt("sub")}</p>
        </div>
        """
    )

    uid = current_user()

    if uid is not None:
        try:
            saved_files = list_saved(uid)
        except Exception as error:
            st.error(_gt("err_saved", error=error))
            return
    else:
        saved_files = []

    with st.container(border=True):
        _md_html(
            f"""
            <div class="gr-sec-head">
                {_mini_icon_svg("folder")}
                <span class="gr-sec-title">{_gt("sec_data")}</span>
            </div>
            <div class="gr-sec-desc">{_gt("sec_data_desc")}</div>
            """
        )

        source_options = [_gt("src_upload")]

        if saved_files:
            source_options.append(_gt("src_saved"))

        source = st.radio(
            _gt("src_label"),
            source_options,
            horizontal=True
        )

        selected_file_id = None
        file_name = ""

        # ---------------------------------
        # رفع ملف جديد
        # ---------------------------------

        if source == _gt("src_upload"):
            upload = st.file_uploader(
                _gt("upload_lbl"),
                type=["xlsx", "csv"]
            )

            if upload is None:
                _md_html(
                    f"""
                    <div class="gr-hint-card">
                        {_mini_icon_svg("bulb", 26)}
                        <div>
                            <div class="gr-hint-title">{_gt("hint_title")}</div>
                            <div class="gr-hint-text">{_gt("hint_body")}</div>
                        </div>
                    </div>
                    """
                )
                return

            try:
                sheet = None

                if upload.name.lower().endswith(".xlsx"):
                    sheets = get_sheets(upload)

                    if len(sheets) > 1:
                        sheet = st.selectbox(
                            _gt("select_sheet"),
                            sheets
                        )

                df = read_file(upload, sheet)

                if sheet is None:
                    file_name = upload.name
                else:
                    file_name = f"{upload.name} - {sheet}"

                source_id = hashlib.sha256(
                    upload.getvalue()
                    + str(sheet).encode()
                ).hexdigest()

            except Exception as error:
                st.error(_gt("err_read", error=error))
                return

        # ---------------------------------
        # فتح ملف محفوظ
        # ---------------------------------

        else:
            options = {
                row[0]: f"{row[1]} | {row[2]}"
                for row in saved_files
            }

            selected_file_id = st.selectbox(
                _gt("select_saved"),
                list(options),
                format_func=lambda x: options[x]
            )

            try:
                df = load_saved(
                    uid,
                    selected_file_id
                )

            except Exception as error:
                st.error(_gt("err_open", error=error))
                return

            file_name = next(
                row[1]
                for row in saved_files
                if row[0] == selected_file_id
            )

            source_id = (
                f"saved-{uid}-{selected_file_id}"
            )

    if df.empty:
        st.warning(_gt("empty_file"))
        return

    # تصفير نتائج الملف السابق عند تغيير المصدر
    if (
        st.session_state.get("_grades_source_id")
        != source_id
    ):
        st.session_state["_grades_source_id"] = source_id

        for key in (
            "_grades_editor",
            "_grades_selected",
            "_grades_result",
            "_grades_clo_columns",
            "_grades_plo_columns"
        ):
            st.session_state.pop(key, None)
    _md_html(
        f"""
        <div class="gr-meta-bar">
            <span class="gr-meta-pill">{_gt("meta_file", name=file_name)}</span>
            <span class="gr-meta-pill">{_gt("meta_rows", count=len(df))}</span>
            <span class="gr-meta-pill">{_gt("meta_cols", count=len(df.columns))}</span>
        </div>
        """
    )

    # ---------------------------------
    # مراجعة البيانات
    # ---------------------------------

    with st.container(border=True):
        _md_html(
            f"""
            <div class="gr-sec-head">
                {_mini_icon_svg("edit")}
                <span class="gr-sec-title">{_gt("sec_review")}</span>
            </div>
            <div class="gr-sec-desc">{_gt("sec_review_desc")}</div>
            """
        )

        with st.expander(_gt("exp_review")):
            edited = st.data_editor(
                df,
                hide_index=True,
                num_rows="dynamic",
                use_container_width=True,
                key="_grades_editor"
            )

    st.write("")

    # ---------------------------------
    # حفظ الملفات
    # ---------------------------------

    with st.container(border=True):
        _md_html(
            f"""
            <div class="gr-sec-head">
                {_mini_icon_svg("save")}
                <span class="gr-sec-title">{_gt("sec_save")}</span>
            </div>
            <div class="gr-sec-desc">{_gt("sec_save_desc")}</div>
            """
        )

        if uid is None:
            st.info(_gt("login_to_save"))

        elif selected_file_id is None:
            with st.expander(
                _gt("exp_save_now"),
                expanded=True
            ):
                save_name = st.text_input(
                    _gt("saved_name_lbl"),
                    value=file_name,
                    key="_grades_save_name"
                )

                if st.button(
                    _gt("btn_save_new"),
                    type="secondary"
                ):
                    if not save_name.strip():
                        st.warning(_gt("warn_name"))
                    else:
                        try:
                            save_data(
                                uid,
                                save_name,
                                edited
                            )

                            st.success(_gt("ok_saved"))
                            st.rerun()

                        except Exception as error:
                            st.error(_gt("err_save", error=error))

        else:
            c1, c2 = st.columns(2)

            with c1:
                if st.button(
                    _gt("btn_update"),
                    use_container_width=True
                ):
                    try:
                        update_data(
                            uid,
                            selected_file_id,
                            edited
                        )

                        st.success(_gt("ok_updated"))

                    except Exception as error:
                        st.error(_gt("err_update", error=error))

            with c2:
                with st.popover(
                    _gt("pop_delete"),
                    use_container_width=True
                ):
                    st.warning(_gt("warn_delete"))

                    if st.button(
                        _gt("btn_confirm_del"),
                        type="primary"
                    ):
                        try:
                            delete_data(
                                uid,
                                selected_file_id
                            )
                            st.rerun()

                        except Exception as error:
                            st.error(_gt("err_delete", error=error))

            with st.expander(_gt("exp_copy")):
                copy_name = st.text_input(
                    _gt("copy_name_lbl"),
                    value=_gt("copy_prefix", name=file_name)
                )

                if st.button(_gt("btn_save_copy")):
                    try:
                        save_data(
                            uid,
                            copy_name,
                            edited
                        )
                        st.success(_gt("ok_copy"))
                        st.rerun()

                    except Exception as error:
                        st.error(_gt("err_copy", error=error))

    st.write("")

    # ---------------------------------
    # تحديد أعمدة الدرجات
    # ---------------------------------

    available = numeric_columns(edited)

    if not available:
        st.warning(_gt("no_numeric"))
        return

    with st.container(border=True):
        _md_html(
            f"""
            <div class="gr-sec-head">
                {_mini_icon_svg("target")}
                <span class="gr-sec-title">{_gt("sec_select")}</span>
            </div>
            <div class="gr-sec-desc">{_gt("sec_select_desc")}</div>
            """
        )

        selected = st.multiselect(
            _gt("multi_cols"),
            options=available,
            default=[],
            key="_grades_selected"
        )

        # ---------------------------------
        # الإعدادات
        # ---------------------------------

        with st.expander(_gt("exp_stats")):
            method = st.radio(
                _gt("method_lbl"),
                ["IQR", "Z-Score"],
                horizontal=True
            )

            threshold = 3.0

            if method == "Z-Score":
                threshold = st.number_input(
                    _gt("z_thresh"),
                    min_value=0.1,
                    max_value=10.0,
                    value=3.0,
                    step=0.1
                )

        current_key = input_signature(
            edited,
            selected,
            method,
            threshold
        )

        # ---------------------------------
        # تنفيذ التحليل
        # ---------------------------------

        if st.button(
            _gt("btn_run"),
            type="primary",
            use_container_width=True
        ):
            if not selected:
                st.warning(_gt("warn_select"))
            else:
                try:
                    results, summary = analyze_data(
                        edited,
                        selected,
                        method,
                        threshold
                    )

                    st.session_state["_grades_result"] = {
                        "results": results,
                        "summary": summary,
                        "input_key": current_key
                    }

                except ValueError as error:
                    st.session_state.pop(
                        "_grades_result",
                        None
                    )
                    st.error(str(error))

    result_state = st.session_state.get(
        "_grades_result"
    )

    if result_state is None:
        return

    if result_state["input_key"] != current_key:
        st.info(_gt("info_rerun"))
        return

    results = result_state["results"]
    summary = result_state["summary"]

    unusual = results[
        results["الحالة"] == "شاذة"
    ]

    normal = results[
        results["الحالة"] == "طبيعية"
    ]

    invalid = results[
        results["الحالة"] == "غير صالحة"
    ]

    # ---------------------------------
    # النتائج
    # ---------------------------------

    st.write("")
    _md_html(
        f"""
        <div class="gr-sec-head">
            {_mini_icon_svg("chart")}
            <span class="gr-sec-title">{_gt("sec_results")}</span>
        </div>
        <div class="gr-kpi-grid">
            <div class="gr-kpi-card">
                <div class="gr-kpi-label">{_gt("kpi_analyzed")}</div>
                <div class="gr-kpi-val">{len(results) - len(invalid)}</div>
            </div>
            <div class="gr-kpi-card">
                <div class="gr-kpi-label">{_gt("kpi_outliers")}</div>
                <div class="gr-kpi-val purple">{len(unusual)}</div>
            </div>
            <div class="gr-kpi-card">
                <div class="gr-kpi-label">{_gt("kpi_normal")}</div>
                <div class="gr-kpi-val teal">{len(normal)}</div>
            </div>
        </div>
        """
    )

    st.caption(_gt("cap_counts"))

    if not invalid.empty:
        st.warning(_gt("warn_invalid", count=len(invalid)))

    with st.container(border=True):
        tab1, tab2, tab3 = st.tabs([
            _gt("tab_outliers"),
            _gt("tab_summary"),
            _gt("tab_all"),
        ])

        with tab1:
            if unusual.empty:
                st.success(_gt("no_outliers"))
            else:
                st.dataframe(
                    unusual,
                    hide_index=True,
                    use_container_width=True
                )

            st.caption(_gt("cap_outlier"))

        with tab2:
            st.dataframe(
                summary,
                hide_index=True,
                use_container_width=True
            )

            st.bar_chart(
                summary.set_index(
                    "عمود الدرجات"
                )["القيم الشاذة"],
                color="#6D5BD0"
            )

        with tab3:
            def highlight_status(row):
                color = (
                    "background-color: #FFEDF1"
                    if row["الحالة"] == "شاذة"
                    else ""
                )

                return [color] * len(row)

            st.dataframe(
                results.style.apply(
                    highlight_status,
                    axis=1
                ),
                hide_index=True,
                use_container_width=True
            )

    # ---------------------------------
    # المستهدف ومخرجات التعلم CLOs / PLOs
    # ---------------------------------

    with st.container(border=True):
        _md_html(
            f"""
            <div class="gr-sec-head">
                {_mini_icon_svg("target")}
                <span class="gr-sec-title">{_gt("outcomes_title")}</span>
            </div>
            <div class="gr-sec-desc">{_gt("outcomes_desc")}</div>
            """
        )

        target_percent = st.number_input(
            _gt("target_label"),
            min_value=0.0,
            max_value=100.0,
            value=70.0,
            step=1.0,
            key="_grades_outcome_target"
        )

        clo_columns = st.multiselect(
            _gt("clo_label"),
            options=available,
            default=[],
            key="_grades_clo_columns"
        )
        if clo_columns:
            clo_table, clo_overall = _outcome_attainment_table(
                edited, clo_columns, target_percent, "CLO"
            )
            st.markdown(f"**{_gt('clo_results')}**")
            st.dataframe(clo_table, hide_index=True, use_container_width=True)
            if clo_overall is not None:
                st.metric(
                    _gt("overall_attainment") + " – CLOs",
                    f"{clo_overall:.2f}%",
                    delta=(
                        f"{clo_overall - target_percent:+.2f}% "
                        if clo_overall >= target_percent
                        else f"{clo_overall - target_percent:+.2f}% "
                    )
                )
                if clo_overall >= target_percent:
                    st.success(_gt("achieved"))
                else:
                    st.warning(_gt("not_achieved"))

        st.divider()

        plo_columns = st.multiselect(
            _gt("plo_label"),
            options=available,
            default=[],
            key="_grades_plo_columns"
        )
        if plo_columns:
            plo_table, plo_overall = _outcome_attainment_table(
                edited, plo_columns, target_percent, "PLO"
            )
            st.markdown(f"**{_gt('plo_results')}**")
            st.dataframe(plo_table, hide_index=True, use_container_width=True)
            if plo_overall is not None:
                st.metric(
                    _gt("overall_attainment") + " – PLOs",
                    f"{plo_overall:.2f}%",
                    delta=f"{plo_overall - target_percent:+.2f}%"
                )
                if plo_overall >= target_percent:
                    st.success(_gt("achieved"))
                else:
                    st.warning(_gt("not_achieved"))

        if not clo_columns and not plo_columns:
            st.info(_gt("choose_outcome"))

    # ---------------------------------
    # تحميل التقرير
    # ---------------------------------

    settings = pd.DataFrame([{
        "طريقة التحليل": method,
        "عتبة Z-Score": (
            threshold
            if method == "Z-Score"
            else "لا ينطبق"
        ),
        "الأعمدة المحللة": "، ".join(
            map(str, selected)
        ),
        "عدد السجلات": len(edited)
    }])

    st.write("")

    st.download_button(
        _gt("btn_download"),
        data=export_report(
            edited,
            results,
            summary,
            settings
        ),
        file_name="SmartOutlier_Grades_Report.xlsx",
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        use_container_width=True,
        type="primary"
    )


if __name__ == "__main__":
    show_grades_page()