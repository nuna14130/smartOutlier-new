# ==============================================================================
# 1) البرمجة والتحليل (Python)
# ==============================================================================
import io
import re
import base64
import hashlib

import docx
import pandas as pd
import streamlit as st

from reader import extract_table, create_dataframe
from file import save_file_to_storage

try:
    from i18n import get_lang, t
except Exception:
    def get_lang() -> str:
        lang = st.session_state.get("language", "ar") if hasattr(st, "session_state") else "ar"
        return "en" if lang == "en" else "ar"

    _FALLBACK_AR = {
        "eg_title": "الرصد الإلكتروني للاختبارات",
        "eg_sub": "ارفعي نموذج توزيع الدرجات، واختاري الدرجات بالنقر لتُضاف تلقائيًا في الجدول وتُصدَّر إلى Excel",
        "exam_type": "نوع الاختبار",
        "student_name": "اسم الطالبة (اختياري)",
        "student_id": "الرقم الجامعي (اختياري)",
        "marked_total": "المجموع المرصود",
        "percentage": "النسبة المئوية",
        "completed_questions": "الأسئلة المرصودة",
    }

    _FALLBACK_EN = {
        "eg_title": "Electronic Exam Grading",
        "eg_sub": "Upload the grading scheme, pick marks by click to update the table automatically and export to Excel",
        "exam_type": "Exam Type",
        "student_name": "Student Name (Optional)",
        "student_id": "Student ID (Optional)",
        "marked_total": "Marked Total",
        "percentage": "Percentage",
        "completed_questions": "Graded Questions",
    }

    def t(key: str, **kwargs) -> str:
        table = _FALLBACK_EN if get_lang() == "en" else _FALLBACK_AR
        val = table.get(key, key)
        return val.format(**kwargs) if kwargs else val


def _egt(key: str, **kwargs) -> str:
    lang = get_lang()
    extra = {
        "ar": {
            "crumb_root": "MetricA",
            "crumb_sec": "الراصد الذكي والرصد الإلكتروني",
            "step1": "رفع النموذج",
            "step2": "الرصد بالنقر",
            "step3": "تحديث الجدول تلقائيًا",
            "step4": "النسخ والتصدير",
            "card1_title": "بيانات الاختبار والنموذج",
            "card1_desc": "ارفعي ملف أو صورة نموذج توزيع الدرجات وأدخلي بيانات الطالبة",
            "uploader_label": "ارفعي صورة أو ملف نموذج توزيع الدرجات",
            "exam_mid": "اختبار ميد",
            "exam_final": "اختبار نهائي",
            "exam_quiz": "اختبار قصير",
            "exam_other": "اختبار آخر",
            "img_preview": "معاينة صورة ورقة الاختبار المرفوعة",
            "spinner_extract": "جاري قراءة النموذج واستخراج الجدول...",
            "warn_no_table": "لم يتم استخراج جدول واضح. جربي ملفًا أوضح أو ملف Word/Excel/PDF.",
            "succ_extract": "تم استخراج {count} صفًا من النموذج.",
            "err_extract": "حدث خطأ أثناء قراءة النموذج: {err}",
            "info_upload_first": "ارفعي نموذج توزيع الدرجات بالأعلى حتى يظهر الجدول وأزرار الرصد هنا.",
            "warn_no_points": "لم أتعرف على عمود الدرجة العظمى (Points). راجعي هيكل الجدول بالأسفل.",
            "q_fallback": "السؤال {num}",
            "card2_title": "رصد الدرجات بالنقر (Marks)",
            "card2_desc": "اختاري درجة كل سؤال، وستُضاف تلقائيًا داخل الجدول بالأسفل",
            "warn_no_questions": "لم يتم العثور على أسئلة لها درجات عظمى. راجعي عمود Points في الجدول.",
            "col_question": "السؤال",
            "col_pick_marks": "اختيار الدرجة (Marks)",
            "mark_input_label": "درجة {question}",
            "card3_title": "الجدول النهائي المرصود (محدّث تلقائيًا)",
            "card3_desc": "تظهر درجات الطالبة المختارة تلقائيًا في عمود Marks، ويمكنكِ تعديل أي خلية يدويًا إذا لزم الأمر",
            "summary_title": "ملخص النتيجة",
            "warn_remaining": "باقي {count} سؤال بدون رصد.",
            "card5_title": "النسخ واللصق",
            "card5_desc": "انسخي عمود Marks أو صدّري الجدول إلى Excel واحفظيه في الملفات والتخزين",
            "paste_caption": "الصقي الدرجات هنا بالترتيب (درجة واحدة في كل سطر)، وسيتحدث الجدول تلقائيًا:",
            "paste_placeholder": "مثال:\n8\n10\n7.5",
            "paste_success": "تم تحديث درجات {count} سؤالًا في الجدول.",
            "paste_wrong_count": "عدد الدرجات ({entered}) لا يطابق عدد الأسئلة ({expected}). الصقي درجة لكل سؤال.",
            "paste_invalid": "القيمة في السطر {line} ليست درجة رقمية.",
            "paste_range": "درجة السطر {line} يجب أن تكون بين 0 و {maximum}.",
            "paste_integer": "درجة السؤال في السطر {line} يجب أن تكون عددًا صحيحًا بلا كسور.",
            "no_marks_yet": "لم يتم رصد درجات بعد",
            "export_caption": "أو حمّلي الجدول كاملاً واحفظيه تلقائيًا في «الملفات والتخزين»:",
            "col_student_name": "اسم الطالبة",
            "col_student_id": "الرقم الجامعي",
            "sheet_name": "رصد الدرجات",
            "student_fallback": "طالبة",
            "file_prefix": "رصد",
            "dl_excel_btn": "⬇️ تصدير جدول الرصد إلى Excel",
            "succ_dl_saved": "تم تنزيل الملف وحفظه في «الملفات والتخزين» داخل مجلد ({folder}).",
            "save_only_btn": "💾 حفظ في الملفات والتخزين فقط",
            "succ_saved_only": "تم حفظ '{name}' في «الملفات والتخزين» داخل مجلد ({folder}).",
        },
        "en": {
            "crumb_root": "MetricA",
            "crumb_sec": "Smart Grader & Electronic Grading",
            "step1": "Upload Scheme",
            "step2": "Click to Grade",
            "step3": "Auto Table Update",
            "step4": "Copy & Export",
            "card1_title": "Exam & Scheme Details",
            "card1_desc": "Upload the grading scheme file or image and enter student details",
            "uploader_label": "Upload grading scheme image or file",
            "exam_mid": "Midterm Exam",
            "exam_final": "Final Exam",
            "exam_quiz": "Quiz",
            "exam_other": "Other Exam",
            "img_preview": "Uploaded Exam Sheet Preview",
            "spinner_extract": "Reading scheme and extracting table...",
            "warn_no_table": "No clear table was extracted. Try a clearer file or Word/Excel/PDF.",
            "succ_extract": "Extracted {count} rows from the scheme.",
            "err_extract": "Error reading scheme: {err}",
            "info_upload_first": "Upload the grading scheme above to display the table and grading controls here.",
            "warn_no_points": "Could not detect the maximum points column (Points). Check the table structure below.",
            "q_fallback": "Question {num}",
            "card2_title": "Click-to-Grade Marks",
            "card2_desc": "Select the mark for each question to populate the table below automatically",
            "warn_no_questions": "No questions with maximum points were found. Check the Points column.",
            "col_question": "Question",
            "col_pick_marks": "Select Mark (Marks)",
            "mark_input_label": "Mark for {question}",
            "card3_title": "Final Graded Table (Auto-Updated)",
            "card3_desc": "Selected student marks appear automatically in the Marks column, and you can edit any cell manually",
            "summary_title": "Result Summary",
            "warn_remaining": "{count} question(s) still ungraded.",
            "card5_title": "Copy & Paste",
            "card5_desc": "Copy the Marks column or export the table to Excel and save it in Files & Storage",
            "paste_caption": "Paste marks here in question order (one mark per line). The table updates automatically:",
            "paste_placeholder": "Example:\n8\n10\n7.5",
            "paste_success": "Updated marks for {count} question(s) in the table.",
            "paste_wrong_count": "The number of marks ({entered}) does not match the number of questions ({expected}). Paste one mark per question.",
            "paste_invalid": "The value on line {line} is not a number.",
            "paste_range": "The mark on line {line} must be between 0 and {maximum}.",
            "paste_integer": "The mark for the question on line {line} must be a whole number.",
            "no_marks_yet": "No marks recorded yet",
            "export_caption": "Or download the full table and save it automatically to «Files & Storage»:",
            "col_student_name": "Student Name",
            "col_student_id": "Student ID",
            "sheet_name": "Grading",
            "student_fallback": "Student",
            "file_prefix": "Grading",
            "dl_excel_btn": "⬇️ Export Grading Table to Excel",
            "succ_dl_saved": "File downloaded and saved to «Files & Storage» inside folder ({folder}).",
            "save_only_btn": "💾 Save to Files & Storage Only",
            "succ_saved_only": "Saved '{name}' to «Files & Storage» inside folder ({folder}).",
        },
    }
    if key in extra[lang]:
        tpl = extra[lang][key]
        return tpl.format(**kwargs) if kwargs else tpl
    return t(key, **kwargs)


def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("utf-8")


# أدوات التعرف على الأعمدة وتنظيف القيم (Python)
def normalize_text(value):
    text = str(value).strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def find_column(df, keywords):
    for column in df.columns:
        name = normalize_text(column)
        if any(keyword in name for keyword in keywords):
            return column
    return None


def get_question_column(df):
    return find_column(
        df,
        ["questions", "question", "السؤال", "الأسئلة", "رقم السؤال"],
    )


def get_points_column(df):
    exact_names = [
        "points",
        "point",
        "max points",
        "maximum points",
        "الدرجة العظمى",
        "الدرجة الكلية",
        "الدرجة القصوى",
        "الدرجة",
    ]
    for column in df.columns:
        name = normalize_text(column)
        if name in exact_names:
            return column
    return find_column(
        df,
        ["maximum points", "max points", "الدرجة العظمى", "الدرجة القصوى", "الدرجة الكلية"],
    )


def get_clo_column(df):
    best_column = None
    best_score = 0
    for column in df.columns:
        score = sum(
            bool(re.search(r"\bCLO\s*\d", str(value), re.IGNORECASE))
            for value in df[column].dropna()
        )
        if score > best_score:
            best_score = score
            best_column = column
    if best_column is not None:
        return best_column
    return find_column(df, ["clo", "clos"])


def get_plo_column(df):
    named = find_column(df, ["plo", "plos"])
    if named is not None:
        return named
    best_column = None
    best_score = 0
    for column in df.columns:
        score = sum(
            bool(re.fullmatch(r"[KSV]\s*\d+", str(value).strip(), re.IGNORECASE))
            for value in df[column].dropna()
        )
        if score > best_score:
            best_score = score
            best_column = column
    return best_column


def convert_points(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    english_digits = "0123456789"
    text = text.translate(str.maketrans(arabic_digits, english_digits))
    text = text.replace(",", ".")
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group())
    except ValueError:
        return None


def is_total_row(question):
    text = normalize_text(question)
    return text in [
        "total", "grand total", "المجموع", "الإجمالي", "المجموع الكلي", "total marks",
    ]


def row_has_total(row):
    return any(is_total_row(val) for val in row.values if pd.notna(val))


def display_value(value):
    if pd.isna(value):
        return "-"
    text = str(value).strip()
    return text if text else "-"


def format_num(value):
    if value is None or value == "":
        return ""
    num = float(value)
    return int(num) if num.is_integer() else round(num, 2)


def make_unique_headers(raw_headers):
    seen = {}
    unique_headers = []
    for idx, header in enumerate(raw_headers):
        clean_name = re.sub(r"\s+", " ", str(header)).strip()
        if not clean_name:
            clean_name = f"Column_{idx + 1}"
        if clean_name in seen:
            seen[clean_name] += 1
            unique_headers.append(f"{clean_name}_{seen[clean_name]}")
        else:
            seen[clean_name] = 1
            unique_headers.append(clean_name)
    return unique_headers


def extract_docx_table_df(file_bytes: bytes) -> pd.DataFrame:
    document = docx.Document(io.BytesIO(file_bytes))
    if not document.tables:
        return pd.DataFrame()
    candidate_dfs = []
    for table in document.tables:
        raw_rows = []
        for row in table.rows:
            cells_text = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
            if any(cells_text):
                raw_rows.append(cells_text)
        if len(raw_rows) < 2:
            continue
        max_cols = max(len(r) for r in raw_rows)
        padded_rows = [r + [""] * (max_cols - len(r)) for r in raw_rows]
        headers = make_unique_headers(padded_rows[0])
        body = padded_rows[1:]
        df = pd.DataFrame(body, columns=headers)
        df = df[df.apply(lambda r: any(str(v).strip() != "" for v in r), axis=1)].reset_index(drop=True)
        if not df.empty:
            candidate_dfs.append(df)
    if not candidate_dfs:
        return pd.DataFrame()
    for df in candidate_dfs:
        if get_points_column(df) is not None and get_question_column(df) is not None:
            return df
    for df in candidate_dfs:
        if get_points_column(df) is not None:
            return df
    return candidate_dfs[0]


# ==============================================================================
# 2) بناء الواجهة (HTML / SVG)
# ==============================================================================
def _hero_doc_svg() -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 88 88" fill="none">'
        '<defs>'
        '<linearGradient id="egGrad" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#35C2C1"/>'
        '<stop offset="52%" stop-color="#4F8EE8"/>'
        '<stop offset="100%" stop-color="#6D5BD0"/>'
        '</linearGradient>'
        '<linearGradient id="egPen" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#F59E0B"/>'
        '<stop offset="100%" stop-color="#EA580C"/>'
        '</linearGradient>'
        '</defs>'
        '<rect x="14" y="10" width="48" height="64" rx="10" fill="#FFFFFF" stroke="url(#egGrad)" stroke-width="3.6"/>'
        '<line x1="24" y1="25" x2="52" y2="25" stroke="#4F8EE8" stroke-width="3.2" stroke-linecap="round"/>'
        '<line x1="24" y1="36" x2="52" y2="36" stroke="#6D5BD0" stroke-width="3.2" stroke-linecap="round"/>'
        '<line x1="24" y1="47" x2="44" y2="47" stroke="#35C2C1" stroke-width="3.2" stroke-linecap="round"/>'
        '<line x1="24" y1="58" x2="38" y2="58" stroke="#94A3B8" stroke-width="3.2" stroke-linecap="round"/>'
        '<path d="M51 54 L71 34 L77 40 L57 60 L48 63 Z" fill="url(#egPen)" stroke="#1B2A6B" stroke-width="2" stroke-linejoin="round"/>'
        '<path d="M68 37 L74 43" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round"/>'
        '</svg>'
    )
    return f'<img src="data:image/svg+xml;base64,{_b64(svg)}" width="74" height="74" alt="">'


def _cloud_upload_svg() -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 46" fill="none">'
        '<defs>'
        '<linearGradient id="egCloud" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#35C2C1"/>'
        '<stop offset="50%" stop-color="#4F8EE8"/>'
        '<stop offset="100%" stop-color="#6D5BD0"/>'
        '</linearGradient>'
        '</defs>'
        '<path d="M19 37H46C52.1 37 57 32.3 57 26.5C57 21.1 52.8 16.7 47.4 16.1C45.3 9.7 39.2 5 32 5C23.5 5 16.5 11.5 15.8 19.8C10.9 21 7 25.3 7 30.5C7 34.1 10 37 13.8 37H19Z" '
        'stroke="url(#egCloud)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M32 33V19M26 24L32 18L38 24" stroke="url(#egCloud)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>'
    )
    return f"data:image/svg+xml;base64,{_b64(svg)}"


def _mini_icon_svg(kind: str) -> str:
    icons = {
        "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
        "doc": '<rect x="5" y="3" width="14" height="18" rx="3"/><line x1="9" y1="9" x2="15" y2="9"/><line x1="9" y1="13" x2="15" y2="13"/><line x1="9" y1="17" x2="13" y2="17"/>',
        "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.7.5 1.2 1.3 1.3 2.1h4.4c.1-.8.6-1.6 1.3-2.1A6 6 0 0 0 12 3z"/>',
        "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
        "table": '<rect x="3" y="4" width="18" height="16" rx="3"/><line x1="3" y1="10" x2="21" y2="10"/><line x1="9" y1="4" x2="9" y2="20"/>',
        "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    }
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" '
        f'fill="none" stroke="#1B2A6B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f'{icons[kind]}</svg>'
    )
    return f'<img src="data:image/svg+xml;base64,{_b64(svg)}" width="20" height="20" style="vertical-align:middle;" alt="">'


def _md_html(html_str: str) -> None:
    st.markdown(" ".join(html_str.split()), unsafe_allow_html=True)


def _render_header_and_steps() -> None:
    clean_title = t("eg_title").replace("📝", "").strip()
    steps = [
        (1, _egt("step1")),
        (2, _egt("step2")),
        (3, _egt("step3")),
        (4, _egt("step4")),
    ]
    steps_html = "".join(
        f'<div class="eg-step-pill"><span class="eg-step-num">{num}</span>{label}</div>'
        for num, label in steps
    )

    _md_html(
        f"""
        <div class="eg-breadcrumb">
            {_mini_icon_svg("home")}
            <strong>{_egt("crumb_root")}</strong>
            <span>‹</span>
            <span>{_egt("crumb_sec")}</span>
        </div>
        <div class="eg-header-card">
            {_hero_doc_svg()}
            <div class="eg-header-text">
                <h1 class="eg-title">{clean_title}</h1>
                <p class="eg-sub">{t("eg_sub")}</p>
            </div>
        </div>
        <div class="eg-steps-grid">
            {steps_html}
        </div>
        """
    )


# ==============================================================================
# 3) التنسيق (CSS) — نفس أسلوب تحليل الدرجات النظيف قبل وبعد الرفع
# ==============================================================================
def _apply_eg_theme() -> None:
    is_ar = get_lang() == "ar"
    dark = st.session_state.get("theme", "light") == "dark" if hasattr(st, "session_state") else False
    direction = "rtl" if is_ar else "ltr"
    text_align = "right" if is_ar else "left"
    step_num_margin = "margin-left: 8px;" if is_ar else "margin-right: 8px;"
    cloud_uri = _cloud_upload_svg()

    card_bg = "#151E32" if dark else "rgba(255,255,255,0.96)"
    card_line = "#263449" if dark else "#E6EAF6"
    navy_col = "#F1F5FF" if dark else "#1B2A6B"
    navy_soft_col = "#CBD5E1" if dark else "#34457F"
    muted_col = "#94A3B8" if dark else "#7C89AB"
    tbl_head_bg = "#1B263E" if dark else "#F3F5FC"
    pill_bg = "#1E293B" if dark else "#EEF2FF"
    drop_bg = "#1A253C" if dark else "#F7F9FF"
    input_bg = "#1A253C" if dark else "#F8FAFF"
    app_bg = (
        "radial-gradient(circle at 10% 10%, rgba(59,130,246,.16), transparent 26%),"
        "radial-gradient(circle at 90% 15%, rgba(139,92,246,.16), transparent 26%),"
        "linear-gradient(135deg,#0B1120,#0F172A,#162036)"
        if dark
        else "radial-gradient(circle at 0% 0%, rgba(120,170,255,.20), transparent 26%),"
        "radial-gradient(circle at 100% 100%, rgba(150,130,255,.16), transparent 28%),"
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
            direction: {direction};
            text-align: {text_align};
            font-family: 'Tajawal', 'Segoe UI', sans-serif;
            background: {app_bg};
            background-attachment: fixed;
            overflow-anchor: none !important;
        }}

        button, input, textarea, label, p {{
            font-family: 'Tajawal', 'Segoe UI', sans-serif;
        }}

        /* حماية أيقونات Streamlit (مثل الأسهم وأيقونة الرفع) من تغيير الخط */
        [data-testid="stIconMaterial"],
        span[data-testid="stIconMaterial"],
        [class*="material-symbols"] {{
            font-family: 'Material Symbols Rounded' !important;
        }}

        .eg-breadcrumb {{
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
            margin-bottom: 12px;
        }}

        .eg-breadcrumb strong {{
            color: {navy_col};
            font-weight: 900;
        }}

        .eg-header-card {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 20px;
            padding: 26px 32px;
            border-radius: 22px;
            background: {card_bg};
            border: 1px solid {card_line};
            box-shadow: 0 12px 30px rgba(60,75,150,.06);
            margin-bottom: 16px;
            text-align: center;
        }}

        .eg-header-text {{
            text-align: center;
        }}

        .eg-title {{
            font-size: 40px;
            font-weight: 900;
            color: {navy_col};
            margin: 0 0 6px;
            line-height: 1.2;
        }}

        .eg-sub {{
            font-size: 16px;
            color: {muted_col};
            margin: 0;
            font-weight: 500;
        }}

        .eg-steps-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 14px;
            margin-bottom: 18px;
        }}

        .eg-step-pill {{
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 13px 16px;
            border-radius: 16px;
            background: {card_bg};
            border: 1px solid {card_line};
            box-shadow: 0 6px 18px rgba(60,75,150,.05);
            color: {navy_col};
            font-size: 15px;
            font-weight: 800;
            text-align: center;
        }}

        .eg-step-num {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 26px;
            height: 26px;
            border-radius: 50%;
            background: {pill_bg};
            color: #6D5BD0;
            {step_num_margin}
            font-size: 13px;
            font-weight: 900;
        }}

        .eg-step-pill.active {{
            background: linear-gradient(90deg, #548EEA 0%, #735CE6 100%);
            border-color: transparent;
            color: #FFFFFF;
            box-shadow: 0 10px 24px rgba(100,105,225,.24);
        }}

        .eg-step-pill.active .eg-step-num {{
            background: rgba(255,255,255,0.24);
            color: #FFFFFF;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 20px !important;
            border: 1px solid {card_line} !important;
            background: {card_bg};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
            overflow-anchor: none !important;
        }}

        .eg-card-head {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 2px;
        }}

        .eg-card-title {{
            font-size: 20px;
            font-weight: 900;
            color: {navy_col};
        }}

        .eg-card-desc {{
            font-size: 13px;
            color: {muted_col};
            margin-bottom: 14px;
        }}

        /* صندوق الرفع — نفس أسلوب تحليل الدرجات النظيف */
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

        /* زر الرفع قبل الرفع: الزر الأصلي نظيف بدون ::after أو تراكب */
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

        [data-testid="stFileUploaderDropzone"] button:first-of-type:hover {{
            border-color: #6D5BD0 !important;
            color: #6D5BD0 !important;
        }}

        /* إبراز بطاقة الملف الأصلية داخل الصندوق وتوضيح زر × الفعّال */
        [data-testid="stFileUploaderFile"] {{
            background: {card_bg} !important;
            border: 1px solid {card_line} !important;
            border-radius: 12px !important;
            padding: 8px 12px !important;
            margin-top: 8px !important;
        }}

        [data-testid="stFileUploaderFileName"] {{
            color: {navy_col} !important;
            font-weight: 800 !important;
            font-size: 14px !important;
        }}

        [data-testid="stFileUploaderDeleteBtn"] button {{
            background: #EF4444 !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 50% !important;
            width: 26px !important;
            height: 26px !important;
            min-height: 26px !important;
            padding: 0 !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            box-shadow: 0 4px 10px rgba(239,68,68,.28) !important;
        }}

        [data-testid="stFileUploaderDeleteBtn"] button:hover {{
            background: #DC2626 !important;
        }}

        [data-testid="stFileUploaderDeleteBtn"] svg {{
            fill: #FFFFFF !important;
            stroke: #FFFFFF !important;
            width: 14px !important;
            height: 14px !important;
        }}

        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {{
            background: {input_bg} !important;
            border-radius: 12px !important;
            border: 1px solid {card_line} !important;
        }}

        .eg-bottom-hint {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            padding: 15px 20px;
            border-radius: 16px;
            background: linear-gradient(90deg, rgba(79,142,232,.08) 0%, rgba(109,91,208,.10) 100%);
            border: 1px solid {card_line};
            color: {navy_col};
            font-size: 15px;
            font-weight: 800;
            margin-top: 14px;
            text-align: center;
        }}

        .eg-tbl-head {{
            padding: 10px 12px;
            border-radius: 12px;
            background: {tbl_head_bg};
            border: 1px solid {card_line};
            color: {navy_col};
            font-size: 14px;
            font-weight: 900;
            margin-bottom: 8px;
        }}

        .eg-q-badge {{
            font-size: 15px;
            font-weight: 900;
            color: {navy_col};
        }}

        .eg-meta-pill {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 50px;
            background: {pill_bg};
            color: {navy_soft_col};
            font-size: 13px;
            font-weight: 800;
        }}

        .eg-pts-pill {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 50px;
            background: #EFEBFF;
            color: #6D5BD0;
            font-size: 13px;
            font-weight: 900;
        }}

        .eg-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 16px;
            margin: 8px 0 14px;
        }}

        .eg-kpi-card {{
            padding: 18px 22px;
            border-radius: 18px;
            background: {card_bg};
            border: 1px solid {card_line};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
        }}

        .eg-kpi-label {{
            font-size: 15px;
            font-weight: 800;
            color: {navy_soft_col};
            margin-bottom: 6px;
        }}

        .eg-kpi-val {{
            font-size: 34px;
            font-weight: 900;
            color: {navy_col};
            line-height: 1.15;
        }}

        .eg-kpi-val.purple {{ color: #6D5BD0; }}
        .eg-kpi-val.teal {{ color: #17A97C; }}

        div.stButton > button,
        div.stDownloadButton > button {{
            min-height: 46px;
            border: none !important;
            border-radius: 14px !important;
            color: #FFFFFF !important;
            font-size: 15px !important;
            font-weight: 800 !important;
            background: linear-gradient(90deg,#4F8EE8 0%,#6D5BD0 100%) !important;
            box-shadow: 0 9px 22px rgba(95,100,220,.22) !important;
            transition: background .15s, box-shadow .15s !important;
        }}

        div.stButton > button:hover,
        div.stDownloadButton > button:hover {{
            box-shadow: 0 14px 28px rgba(95,100,220,.32) !important;
        }}

        @media (max-width: 900px) {{
            .eg-header-card {{ flex-direction: column; }}
            .eg-title {{ font-size: 28px; }}
            .eg-steps-grid {{ grid-template-columns: repeat(2, 1fr); }}
            .eg-kpi-grid {{ grid-template-columns: 1fr; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _apply_active_step_css(active_step: int) -> None:
    st.markdown(
        f"""
        <style>
        .eg-steps-grid .eg-step-pill:nth-child({active_step}) {{
            background: linear-gradient(90deg, #548EEA 0%, #735CE6 100%) !important;
            border-color: transparent !important;
            color: #FFFFFF !important;
            box-shadow: 0 10px 24px rgba(100,105,225,.24) !important;
        }}
        .eg-steps-grid .eg-step-pill:nth-child({active_step}) .eg-step-num {{
            background: rgba(255,255,255,0.24) !important;
            color: #FFFFFF !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# دالة عرض صفحة الرصد الإلكتروني (الربط بين Python + HTML + CSS)
# ==============================================================================
def _queue_pasted_marks():
    """Apply pasted marks on the next Streamlit rerun, before mark widgets render."""
    st.session_state["eg_apply_paste_pending"] = True


def show_electronic_grading_page():
    _apply_eg_theme()

    if "eg_rows" not in st.session_state:
        st.session_state.eg_rows = pd.DataFrame()
    if "eg_uploaded_id" not in st.session_state:
        st.session_state.eg_uploaded_id = None
    if "eg_student_name" not in st.session_state:
        st.session_state.eg_student_name = ""
    if "eg_student_id" not in st.session_state:
        st.session_state.eg_student_id = ""

    _render_header_and_steps()

    has_rows = isinstance(st.session_state.eg_rows, pd.DataFrame) and not st.session_state.eg_rows.empty
    _apply_active_step_css(2 if has_rows else 1)

    with st.container(border=True):
        _md_html(
            f"""
            <div class="eg-card-head">
                {_mini_icon_svg("doc")}
                <span class="eg-card-title">{_egt("card1_title")}</span>
            </div>
            <div class="eg-card-desc">{_egt("card1_desc")}</div>
            """
        )
        upload_col, exam_col = st.columns([2, 1])

        with upload_col:
                   uploaded_file = st.file_uploader(
                       _egt("uploader_label"),
                       type=["png", "jpg", "jpeg", "pdf", "xlsx", "xls", "docx"],
                   )

        with exam_col:
            exam_type = st.selectbox(
                t("exam_type"),
                [
                    _egt("exam_mid"),
                    _egt("exam_final"),
                    _egt("exam_quiz"),
                    _egt("exam_other"),
                ],
                key="eg_exam_type",
            )

        name_col, id_col = st.columns(2)
        with name_col:
            st.session_state.eg_student_name = st.text_input(
                t("student_name"),
                value=st.session_state.eg_student_name,
                placeholder=t("student_name"),
                key="eg_student_name_input",
            )
        with id_col:
            st.session_state.eg_student_id = st.text_input(
                t("student_id"),
                value=st.session_state.eg_student_id,
                placeholder=t("student_id"),
                key="eg_student_id_input",
            )

    if uploaded_file is None:
        st.session_state.eg_rows = pd.DataFrame()
        st.session_state.eg_uploaded_id = None

    file_hash = "default"
    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        file_hash = hashlib.md5(file_bytes).hexdigest()
        file_id = (uploaded_file.name, uploaded_file.size, file_hash)
        file_type = uploaded_file.name.rsplit(".", 1)[-1].lower()

        if file_type in ["png", "jpg", "jpeg"]:
            with st.expander(_egt("img_preview"), expanded=True):
                st.image(file_bytes, use_container_width=True)

        if st.session_state.eg_uploaded_id != file_id:
            try:
                with st.spinner(_egt("spinner_extract")):
                    if file_type == "docx":
                        extracted_df = extract_docx_table_df(file_bytes)
                    else:
                        extracted_data = extract_table(file_bytes, file_type)
                        extracted_df = create_dataframe(extracted_data)

                if extracted_df.empty:
                    st.session_state.eg_rows = pd.DataFrame()
                    st.session_state.eg_uploaded_id = None
                    st.warning(_egt("warn_no_table"))
                else:
                    clean_cols = [
                        c for c in extracted_df.columns if normalize_text(c) != "marks"
                    ]
                    st.session_state.eg_rows = extracted_df[clean_cols].copy()
                    st.session_state.eg_uploaded_id = file_id
                    st.success(_egt("succ_extract", count=len(extracted_df)))
            except Exception as error:
                st.session_state.eg_rows = pd.DataFrame()
                st.session_state.eg_uploaded_id = None
                st.error(_egt("err_extract", err=error))

    if st.session_state.eg_rows.empty:
        _apply_active_step_css(1)
        _md_html(
            f"""
            <div class="eg-bottom-hint">
                {_mini_icon_svg("bulb")}
                <span>{_egt("info_upload_first")}</span>
            </div>
            """
        )
        return

    base_df = st.session_state.eg_rows.copy()
    question_column = get_question_column(base_df)
    points_column = get_points_column(base_df)
    clo_column = get_clo_column(base_df)
    plo_column = get_plo_column(base_df)

    if points_column is None:
        st.warning(_egt("warn_no_points"))
        st.dataframe(base_df, use_container_width=True, hide_index=True)
        return

    question_items = []
    for index, row in base_df.iterrows():
        if row_has_total(row):
            continue
        maximum = convert_points(row[points_column])
        if maximum is None or maximum < 0:
            continue
        question = (
            display_value(row[question_column])
            if question_column is not None
            else _egt("q_fallback", num=index + 1)
        )
        if is_total_row(question):
            continue
        clo = display_value(row[clo_column]) if clo_column is not None else "-"
        plo = display_value(row[plo_column]) if plo_column is not None else "-"
        question_items.append(
            {
                "index": index,
                "question": question,
                "clo": clo,
                "plo": plo,
                "maximum": maximum,
            }
        )

    # The paste box is lower on the page, so its callback queues the text here.
    # Apply it before the radio/number widgets are created so the table updates
    # during the same Streamlit rerun.
    if st.session_state.pop("eg_apply_paste_pending", False):
        paste_text = st.session_state.get("eg_paste_marks_input", "")
        pasted_lines = paste_text.splitlines()
        while pasted_lines and not pasted_lines[-1].strip():
            pasted_lines.pop()

        if len(pasted_lines) != len(question_items):
            st.session_state.eg_paste_status = (
                "error",
                _egt("paste_wrong_count", entered=len(pasted_lines), expected=len(question_items)),
            )
        else:
            parsed_marks = []
            paste_error = None
            arabic_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

            for line_number, raw_line in enumerate(pasted_lines, start=1):
                # When a copied Excel range contains tabs, use its first column.
                cell = raw_line.split("\t", 1)[0].strip().translate(arabic_digits)
                cell = cell.replace("٫", ".").replace("،", ".")
                if not cell:
                    mark = 0.0
                else:
                    try:
                        mark = float(cell)
                    except ValueError:
                        paste_error = _egt("paste_invalid", line=line_number)
                        break

                maximum = question_items[line_number - 1]["maximum"]
                if mark < 0 or mark > maximum:
                    paste_error = _egt(
                        "paste_range", line=line_number, maximum=f"{maximum:g}"
                    )
                    break
                if float(maximum).is_integer() and not float(mark).is_integer():
                    paste_error = _egt("paste_integer", line=line_number)
                    break
                parsed_marks.append(mark)

            if paste_error:
                st.session_state.eg_paste_status = ("error", paste_error)
            else:
                for item, mark in zip(question_items, parsed_marks):
                    mark_key = f"eg_mark_{file_hash[:10]}_{item['index']}"
                    maximum = item["maximum"]
                    st.session_state[mark_key] = (
                        int(mark) if float(maximum).is_integer() else float(mark)
                    )
                st.session_state.eg_paste_status = (
                    "success",
                    _egt("paste_success", count=len(parsed_marks)),
                )

    with st.container(border=True):
        _md_html(
            f"""
            <div class="eg-card-head">
                {_mini_icon_svg("target")}
                <span class="eg-card-title">{_egt("card2_title")}</span>
            </div>
            <div class="eg-card-desc">{_egt("card2_desc")}</div>
            """
        )

        if not question_items:
            st.warning(_egt("warn_no_questions"))
            return

        header = st.columns([1.2, 1.0, 0.8, 0.8, 4.0])
        for col, label in zip(
            header,
            [_egt("col_question"), "CLO", "PLO", "Points", _egt("col_pick_marks")],
        ):
            with col:
                _md_html(f'<div class="eg-tbl-head">{label}</div>')

        marks = []
        max_total = 0
        completed_count = 0

        for item in question_items:
            index = item["index"]
            question = item["question"]
            clo = item["clo"]
            plo = item["plo"]
            maximum = item["maximum"]
            max_total += maximum

            cols = st.columns([1.2, 1.0, 0.8, 0.8, 4.0], vertical_alignment="center")
            with cols[0]:
                _md_html(f'<span class="eg-q-badge">{question}</span>')
            with cols[1]:
                _md_html(f'<span class="eg-meta-pill">{clo}</span>')
            with cols[2]:
                _md_html(f'<span class="eg-meta-pill">{plo}</span>')
            with cols[3]:
                _md_html(f'<span class="eg-pts-pill">{maximum:g}</span>')

            with cols[4]:
                mark_key = f"eg_mark_{file_hash[:10]}_{index}"
                if float(maximum).is_integer():
                    selected_mark = st.radio(
                        _egt("mark_input_label", question=question),
                        options=list(range(int(maximum) + 1)),
                        index=None,
                        horizontal=True,
                        key=mark_key,
                        label_visibility="collapsed",
                    )
                else:
                    selected_mark = st.number_input(
                        _egt("mark_input_label", question=question),
                        min_value=0.0,
                        max_value=float(maximum),
                        step=0.5,
                        value=None,
                        key=mark_key,
                        label_visibility="collapsed",
                    )

            marks.append(selected_mark)
            if selected_mark is not None:
                completed_count += 1
            st.divider()

    if completed_count >= len(question_items) and len(question_items) > 0:
        current_step = 4
    elif completed_count > 0:
        current_step = 3
    else:
        current_step = 2

    _apply_active_step_css(current_step)

    marked_total = sum(float(m) for m in marks if m is not None)
    percentage = (marked_total / max_total * 100) if max_total > 0 else 0

    live_df = base_df.copy()
    old_marks_cols = [c for c in live_df.columns if normalize_text(c) == "marks"]
    if old_marks_cols:
        live_df = live_df.drop(columns=old_marks_cols)

    marks_by_index = {item["index"]: mark for item, mark in zip(question_items, marks)}

    marks_column_values = []
    for idx, row in live_df.iterrows():
        if row_has_total(row):
            marks_column_values.append(format_num(marked_total) if completed_count > 0 else "")
        elif idx in marks_by_index and marks_by_index[idx] is not None:
            marks_column_values.append(format_num(marks_by_index[idx]))
        else:
            marks_column_values.append("")

    live_df["Marks"] = marks_column_values

    with st.container(border=True):
        _md_html(
            f"""
            <div class="eg-card-head">
                {_mini_icon_svg("table")}
                <span class="eg-card-title">{_egt("card3_title")}</span>
            </div>
            <div class="eg-card-desc">{_egt("card3_desc")}</div>
            """
        )
        final_edited_df = st.data_editor(
            live_df,
            use_container_width=True,
            hide_index=True,
            key=f"eg_live_table_{file_hash[:12]}",
        )

    _md_html(
        f"""
        <div class="eg-card-title" style="margin-top:8px;">{_egt("summary_title")}</div>
        <div class="eg-kpi-grid">
            <div class="eg-kpi-card">
                <div class="eg-kpi-label">{t("marked_total")}</div>
                <div class="eg-kpi-val">{marked_total:g} / {max_total:g}</div>
            </div>
            <div class="eg-kpi-card">
                <div class="eg-kpi-label">{t("percentage")}</div>
                <div class="eg-kpi-val purple">{percentage:.1f}%</div>
            </div>
            <div class="eg-kpi-card">
                <div class="eg-kpi-label">{t("completed_questions")}</div>
                <div class="eg-kpi-val teal">{completed_count} / {len(question_items)}</div>
            </div>
        </div>
        """
    )

    if completed_count < len(question_items):
        st.warning(_egt("warn_remaining", count=len(question_items) - completed_count))

    st.write("")

    with st.container(border=True):
        _md_html(
            f"""
            <div class="eg-card-head">
                {_mini_icon_svg("copy")}
                <span class="eg-card-title">{_egt("card5_title")}</span>
            </div>
            <div class="eg-card-desc">{_egt("card5_desc")}</div>
            """
        )
        copy_col, export_col = st.columns([1.2, 1])

        with copy_col:
            st.caption(_egt("paste_caption"))
            st.text_area(
                _egt("paste_caption"),
                key="eg_paste_marks_input",
                placeholder=_egt("paste_placeholder"),
                height=110,
                label_visibility="collapsed",
                on_change=_queue_pasted_marks,
            )
            paste_status = st.session_state.get("eg_paste_status")
            if paste_status:
                if paste_status[0] == "success":
                    st.success(paste_status[1])
                else:
                    st.error(paste_status[1])

        with export_col:
            st.caption(_egt("export_caption"))
            export_df = final_edited_df.copy()

            if st.session_state.eg_student_name:
                export_df.insert(0, _egt("col_student_name"), st.session_state.eg_student_name)
            if st.session_state.eg_student_id:
                insert_pos = 1 if st.session_state.eg_student_name else 0
                export_df.insert(insert_pos, _egt("col_student_id"), st.session_state.eg_student_id)

            output = io.BytesIO()
            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                export_df.to_excel(writer, index=False, sheet_name=_egt("sheet_name"))
            excel_bytes = output.getvalue()

            safe_student = (
                re.sub(r"[^\w\s-]", "", st.session_state.eg_student_name).strip().replace(" ", "_")
                if st.session_state.eg_student_name
                else _egt("student_fallback")
            )
            file_name = f"{_egt('file_prefix')}_{exam_type.replace(' ', '_')}_{safe_student}.xlsx"

            if st.download_button(
                _egt("dl_excel_btn"),
                data=excel_bytes,
                file_name=file_name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            ):
                save_file_to_storage(excel_bytes, file_name, subfolder=exam_type)
                st.success(_egt("succ_dl_saved", folder=exam_type))

            if st.button(
                _egt("save_only_btn"),
                use_container_width=True,
                key=f"eg_save_storage_only_{file_hash[:10]}",
            ):
                save_file_to_storage(excel_bytes, file_name, subfolder=exam_type)
                st.success(_egt("succ_saved_only", name=file_name, folder=exam_type))


if __name__ == "__main__":
    show_electronic_grading_page()
