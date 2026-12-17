import io
import os
import re

import cv2
import numpy as np
import pandas as pd
import pytesseract
import pdfplumber
from PIL import Image


# ==================================================
# إعداد Tesseract OCR
# ==================================================

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

OCR_CONFIG = "--oem 3 --psm 6"
OCR_LANGUAGE = "eng"


# ==================================================
# قراءة الصور وتجهيزها
# ==================================================

def read_image(file_bytes):
    image = Image.open(io.BytesIO(file_bytes)).convert("RGB")
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def preprocess_image(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    gray = cv2.resize(
        gray, None, fx=2, fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    return cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31, 11
    )


def ocr_cell(cell_image):
    if cell_image is None or cell_image.size == 0:
        return ""

    if cell_image.shape[0] > 8 and cell_image.shape[1] > 8:
        cell_image = cell_image[3:-3, 3:-3]

    cell_image = cv2.copyMakeBorder(
        cell_image, 12, 12, 12, 12,
        cv2.BORDER_CONSTANT, value=255
    )

    try:
        text = pytesseract.image_to_string(
            cell_image,
            lang=OCR_LANGUAGE,
            config=OCR_CONFIG
        )
    except Exception as error:
        raise RuntimeError(
            f"حدث خطأ أثناء قراءة الخلية باستخدام Tesseract: {error}"
        )

    return re.sub(r"\s+", " ", text).strip()


# ==================================================
# تجميع مواقع الخطوط المتقاربة
# ==================================================

def group_line_positions(values, tolerance=8):
    if len(values) == 0:
        return []

    values = sorted(int(value) for value in values)
    groups = [[values[0]]]

    for value in values[1:]:
        if value - groups[-1][-1] <= tolerance:
            groups[-1].append(value)
        else:
            groups.append([value])

    return [int(round(np.mean(group))) for group in groups]


def projection_runs(projection, threshold, min_gap=3):
    indices = np.where(projection >= threshold)[0]
    if len(indices) == 0:
        return []

    groups = [[int(indices[0])]]
    for value in indices[1:]:
        value = int(value)
        if value - groups[-1][-1] <= min_gap:
            groups[-1].append(value)
        else:
            groups.append([value])

    return [int(round(np.mean(group))) for group in groups]


# ==================================================
# اكتشاف خطوط الجدول
# ==================================================

def detect_grid_lines(processed):
    inverted = cv2.bitwise_not(processed)
    height, width = inverted.shape

    horizontal_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (max(25, width // 35), 1)
    )
    vertical_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (1, max(25, height // 35))
    )

    horizontal = cv2.morphologyEx(
        inverted, cv2.MORPH_OPEN, horizontal_kernel
    )
    vertical = cv2.morphologyEx(
        inverted, cv2.MORPH_OPEN, vertical_kernel
    )

    horizontal = cv2.dilate(
        horizontal,
        cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1)),
        iterations=1
    )
    vertical = cv2.dilate(
        vertical,
        cv2.getStructuringElement(cv2.MORPH_RECT, (1, 3)),
        iterations=1
    )

    horizontal_projection = np.sum(horizontal > 0, axis=1)
    vertical_projection = np.sum(vertical > 0, axis=0)

    y_positions = projection_runs(
        horizontal_projection,
        threshold=max(30, int(width * 0.30)),
        min_gap=5
    )
    x_positions = projection_runs(
        vertical_projection,
        threshold=max(30, int(height * 0.18)),
        min_gap=5
    )

    x_positions = group_line_positions(x_positions, tolerance=8)
    y_positions = group_line_positions(y_positions, tolerance=8)

    return x_positions, y_positions, horizontal, vertical


# ==================================================
# استخراج الجدول مع مراعاة الخلايا المدمجة
# ==================================================

def extract_grid_table(image):
    processed = preprocess_image(image)

    x_positions, y_positions, horizontal, vertical = detect_grid_lines(
        processed
    )

    if len(x_positions) < 2 or len(y_positions) < 2:
        return pd.DataFrame()

    height, width = processed.shape
    x_positions = [x for x in x_positions if 0 <= x < width]
    y_positions = [y for y in y_positions if 0 <= y < height]

    if len(x_positions) < 2 or len(y_positions) < 2:
        return pd.DataFrame()

    column_count = len(x_positions) - 1
    rows = []

    for row_index in range(len(y_positions) - 1):
        y1 = y_positions[row_index]
        y2 = y_positions[row_index + 1]

        if y2 - y1 < 14:
            continue

        row_top = min(y1 + 3, y2 - 1)
        row_bottom = max(row_top + 1, y2 - 3)
        row_vertical = vertical[row_top:row_bottom, :]

        active_boundaries = [0]
        for boundary_index in range(1, len(x_positions) - 1):
            x = x_positions[boundary_index]
            x_start = max(0, x - 2)
            x_end = min(width, x + 3)

            region = row_vertical[:, x_start:x_end]
            if region.size == 0:
                continue

            coverage = np.mean(region > 0)
            if coverage >= 0.22:
                active_boundaries.append(boundary_index)

        active_boundaries.append(column_count)
        active_boundaries = sorted(set(active_boundaries))

        row = [""] * column_count

        for cell_number in range(len(active_boundaries) - 1):
            start_col = active_boundaries[cell_number]
            end_col = active_boundaries[cell_number + 1]

            x1 = x_positions[start_col]
            x2 = x_positions[end_col]

            if x2 - x1 < 12:
                continue

            cell = processed[row_top:row_bottom, x1 + 2:x2 - 2]
            text = ocr_cell(cell)
            row[start_col] = text

        if any(str(value).strip() for value in row):
            rows.append(row)

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows)


# ==================================================
# قراءة النص كسطور عند تعذر اكتشاف شبكة الجدول
# ==================================================

def extract_text_lines(image):
    processed = preprocess_image(image)

    data = pytesseract.image_to_data(
        processed,
        lang=OCR_LANGUAGE,
        config=OCR_CONFIG,
        output_type=pytesseract.Output.DATAFRAME
    )

    data = data.dropna(subset=["text"])
    data["text"] = data["text"].astype(str).str.strip()
    data = data[data["text"] != ""]

    if data.empty:
        return pd.DataFrame()

    rows = []
    grouped = data.groupby(
        ["block_num", "par_num", "line_num"],
        sort=True
    )

    for _, group in grouped:
        group = group.sort_values("left")
        rows.append(" ".join(group["text"].tolist()))

    return pd.DataFrame({"Extracted Text": rows})


def extract_image_table(image):
    table = extract_grid_table(image)

    if not table.empty and table.shape[1] >= 2:
        return table

    return extract_text_lines(image)


# ==================================================
# قراءة PDF
# ==================================================

def extract_pdf_tables(file_bytes):
    tables = []

    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_tables = page.extract_tables()

            if page_tables:
                for table in page_tables:
                    if table:
                        df = pd.DataFrame(table).dropna(how="all")
                        if not df.empty:
                            tables.append(df)
            else:
                text = page.extract_text()
                if text:
                    lines = [
                        line.strip()
                        for line in text.splitlines()
                        if line.strip()
                    ]
                    if lines:
                        tables.append(
                            pd.DataFrame({"Extracted Text": lines})
                        )

    return tables


# ==================================================
# قراءة Excel
# ==================================================

def extract_excel_tables(file_bytes):
    excel = pd.ExcelFile(io.BytesIO(file_bytes))
    tables = []

    for sheet_name in excel.sheet_names:
        df = pd.read_excel(
            excel, sheet_name=sheet_name, header=None
        ).dropna(how="all")

        if not df.empty:
            tables.append({"sheet": sheet_name, "data": df})

    return tables


# ==================================================
# الدالة الرئيسية لقراءة الملفات
# ==================================================

def extract_table(file_bytes, file_type):
    file_type = file_type.lower().replace(".", "")

    if file_type in ["png", "jpg", "jpeg"]:
        image = read_image(file_bytes)
        df = extract_image_table(image)
        return {
            "type": "image",
            "tables": [df] if not df.empty else []
        }

    if file_type == "pdf":
        return {
            "type": "pdf",
            "tables": extract_pdf_tables(file_bytes)
        }

    if file_type in ["xlsx", "xls"]:
        return {
            "type": "excel",
            "tables": extract_excel_tables(file_bytes)
        }

    raise ValueError("صيغة الملف غير مدعومة")


# ==================================================
# تنظيف القيم والصفوف والأعمدة المستخرجة فعلياً
# ==================================================

def _to_clean_str(value):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except Exception:
        pass

    if isinstance(value, float) and value.is_integer():
        text = str(int(value))
    else:
        text = str(value)

    text = re.sub(r"\s+", " ", text).strip()
    if not text or text.lower() == "none":
        return None
    return text


def normalize_header(value):
    cleaned = _to_clean_str(value)
    return cleaned.lower() if cleaned else ""


def find_header_row(df):
    keywords = [
        "clo", "clos", "plo", "plos",
        "question", "questions", "points", "marks",
        "knowledge", "cognitive", "skills", "values",
        "total", "السؤال", "الأسئلة", "الدرجة"
    ]

    best_index = None
    best_score = 0

    for index in range(min(len(df), 20)):
        values = [
            normalize_header(value)
            for value in df.iloc[index].tolist()
        ]

        score = sum(
            1 for value in values
            if any(keyword in value for keyword in keywords)
        )

        if score > best_score:
            best_score = score
            best_index = index

    return best_index if best_score >= 2 else None


def clean_extracted_table(df):
    if df is None or df.empty:
        return pd.DataFrame()

    work = df.copy()
    for col in work.columns:
        work[col] = work[col].apply(_to_clean_str)

    # حذف الصفوف الفارغة بالكامل
    work = work[work.apply(lambda r: any(v is not None for v in r), axis=1)].reset_index(drop=True)
    if work.empty:
        return pd.DataFrame()

    cols = list(work.columns)

    def _find_target_col(keywords):
        for c in cols:
            c_norm = normalize_header(c)
            if any(kw in c_norm for kw in keywords):
                return c
        return None

    clo_col = _find_target_col(["clo"])
    plo_col = _find_target_col(["plo"])
    q_col = _find_target_col(["question", "السؤال", "الأسئلة"])
    p_col = _find_target_col(["point", "الدرجة"])

    categories = {"knowledge", "cognitive", "skills", "skill", "values", "value"}
    total_labels = {"total", "grand total", "المجموع", "الإجمالي", "المجموع الكلي"}

    # نقل كل قيمة منزاحة في أي عمود إلى عمودها الصحيح في نفس الصف
    for idx in range(len(work)):
        row_has_total = any(
            isinstance(work.at[idx, c], str) and work.at[idx, c].strip().lower() in total_labels
            for c in cols
        )

        for c in cols:
            val = work.at[idx, c]
            if not isinstance(val, str):
                continue

            v_clean = val.strip()
            v_norm = v_clean.lower()

            # 1) نقل أكواد CLO (مثل CLO1.2) إلى عمود CLOs
            if clo_col and c != clo_col and re.search(r"clo\s*\d", v_clean, re.IGNORECASE):
                cur_clo = work.at[idx, clo_col]
                if cur_clo is None or normalize_header(cur_clo) in categories:
                    work.at[idx, clo_col] = v_clean
                    work.at[idx, c] = None

            # 2) نقل أكواد PLO (مثل K1, K2, S1, S2, S3, V1) إلى عمود PLOs
            elif plo_col and c != plo_col and re.search(r"\b[ksv]\s*\d+\b", v_clean, re.IGNORECASE):
                if work.at[idx, plo_col] is None:
                    matched_plo = re.search(r"\b[ksv]\s*\d+\b", v_clean, re.IGNORECASE).group(0)
                    work.at[idx, plo_col] = matched_plo.upper().replace(" ", "")
                    work.at[idx, c] = None

            # 3) نقل أرقام/أسماء الأسئلة (مثل Q1 (A- E), Q2) إلى عمود Questions
            elif q_col and c != q_col and re.search(r"\bq\s*\d+", v_clean, re.IGNORECASE):
                if work.at[idx, q_col] is None:
                    work.at[idx, q_col] = v_clean
                    work.at[idx, c] = None

            # 4) نقل كلمة Total إلى عمود CLOs أو Questions إذا كانت في عمود آخر
            elif v_norm in total_labels:
                if clo_col and c != clo_col and work.at[idx, clo_col] is None:
                    work.at[idx, clo_col] = "Total"
                    work.at[idx, c] = None
                elif q_col and c != q_col and work.at[idx, q_col] is None:
                    work.at[idx, q_col] = "Total"
                    work.at[idx, c] = None

            # 5) نقل أرقام الدرجات المنزاحة (مثل 40 في صف Total) إلى عمود Points
            elif p_col and c != p_col and re.fullmatch(r"\d+(?:\.\d+)?", v_clean):
                if work.at[idx, p_col] is None:
                    work.at[idx, p_col] = v_clean
                    work.at[idx, c] = None

        # إذا كان الصف هو Total ولم يُقرأ رقم Points له، اجمعي درجات Points الموجودة في صفوف الأسئلة
        if row_has_total and p_col and work.at[idx, p_col] is None:
            pts_sum = 0.0
            found_any_pt = False
            for r_i in range(len(work)):
                if r_i == idx:
                    continue
                pt_val = work.at[r_i, p_col]
                if isinstance(pt_val, str) and re.fullmatch(r"\d+(?:\.\d+)?", pt_val.strip()):
                    pts_sum += float(pt_val.strip())
                    found_any_pt = True
            if found_any_pt:
                work.at[idx, p_col] = str(int(pts_sum)) if pts_sum.is_integer() else str(pts_sum)

    # تنظيف كلمات التصنيف (knowledge / Skills / Values) إذا علقت داخل عمود CLOs
    if clo_col:
        for idx in range(len(work)):
            v = work.at[idx, clo_col]
            if isinstance(v, str) and normalize_header(v) in categories:
                work.at[idx, clo_col] = None

    # إبقاء الأعمدة الأساسية النظيفة فقط وحذف أي عمود Column X أو عمود فارغ
    ordered_cols = []
    for c in [clo_col, plo_col, q_col, p_col]:
        if c and c in work.columns and c not in ordered_cols:
            if any(v is not None for v in work[c]):
                ordered_cols.append(c)

    if not ordered_cols:
        for c in work.columns:
            if any(v is not None for v in work[c]):
                ordered_cols.append(c)

    work = work[ordered_cols]
    work = work[work.apply(lambda r: any(v is not None for v in r), axis=1)].reset_index(drop=True)
    return work


def prepare_dataframe(df):
    if df is None or df.empty:
        return pd.DataFrame()

    df = df.copy().dropna(how="all")
    header_index = find_header_row(df)

    if header_index is not None:
        headers = []
        for index, value in enumerate(df.iloc[header_index].tolist()):
            cleaned_h = _to_clean_str(value)
            headers.append(cleaned_h if cleaned_h else f"Column {index + 1}")

        df = df.iloc[header_index + 1:].copy()
        df.columns = headers
    else:
        df.columns = [f"Column {index + 1}" for index in range(len(df.columns))]

    return clean_extracted_table(df)


# ==================================================
# اختيار جدول الدرجات الأنسب وإنشاء الجدول النهائي
# ==================================================

def score_grading_table(df):
    if df is None or df.empty:
        return -1

    keywords = [
        "clo", "clos", "plo", "plos",
        "question", "questions", "points", "marks",
        "knowledge", "skills", "values", "total",
        "q1", "q2", "q3", "q4", "q5", "q6"
    ]
    header_keywords = [
        "department", "course title", "course code", "semester", "model a"
    ]

    text_blob = " ".join(
        str(val).strip().lower()
        for col in df.columns
        for val in ([col] + df[col].dropna().astype(str).tolist())
    )

    score = sum(1 for kw in keywords if kw in text_blob)
    penalty = sum(2 for h in header_keywords if h in text_blob)
    return score - penalty


def create_dataframe(extracted_data):
    tables = extracted_data.get("tables", [])
    if not tables:
        return pd.DataFrame()

    prepared_tables = []

    for item in tables:
        if isinstance(item, dict):
            df = item.get("data", pd.DataFrame())
        elif isinstance(item, pd.DataFrame):
            df = item
        else:
            continue

        prepared = prepare_dataframe(df)
        if not prepared.empty:
            prepared_tables.append(prepared)

    if not prepared_tables:
        return pd.DataFrame()

    best_table = max(prepared_tables, key=score_grading_table)
    return best_table.copy().reset_index(drop=True)


# ==================================================
# اختبار جاهزية Tesseract
# ==================================================

def check_tesseract():
    try:
        version = pytesseract.get_tesseract_version()
        languages = pytesseract.get_languages(config="")
        return {
            "ready": True,
            "version": str(version),
            "english": "eng" in languages
        }
    except Exception as error:
        return {
            "ready": False,
            "error": str(error)
        }