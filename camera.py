import io
import re
import json
import time
import hashlib

import numpy as np
import pandas as pd
import streamlit as st

from PIL import Image, ImageOps, ImageEnhance


# ==========================================
# SMARTOUTLIER - CAMERA
# Gemini + Retry + EasyOCR Fallback
# ==========================================

FIELDS = [
    "Category",
    "CLO",
    "PLO",
    "Questions",
    "Points",
    "Marks"
]

ROWS = [
    ["knowledge", "CLO1.2", "K1", "Q1 (A-E)", "5", ""],
    ["knowledge", "CLO1.4", "K1", "Q1 (F-H)", "3", ""],
    ["knowledge", "CLO1.5", "K2", "Q1 (I)", "3", ""],
    ["knowledge", "CLO1.6", "K2", "Q1 (J-L)", "3", ""],
    ["knowledge", "CLO1.7", "K2", "Q1 (M-R)", "6", ""],
    ["Skills", "CLO2.1", "S2", "Q2", "6", ""],
    ["Skills", "CLO2.2", "S3", "Q3", "4", ""],
    ["Skills", "CLO2.3", "S2", "Q4", "4", ""],
    ["Skills", "CLO2.4", "S1", "Q5", "2", ""],
    ["Values", "CLO3.1", "V1", "Q6", "4", ""]
]

CSS = """
<style>
.block-container {
    max-width: 1050px !important;
    padding-top: 2.5rem !important;
}

.so-header {
    background: linear-gradient(110deg,#f0eaff,#faf8ff);
    border: 1px solid #e2d4f5;
    border-radius: 15px;
    padding: 22px 26px;
    margin-bottom: 22px;
    text-align: right;
    direction: rtl;
}

.so-header .heading {
    font-size: 22px;
    font-weight: 750;
    color: #57368e;
    margin-bottom: 6px;
}

.so-header .sub {
    font-size: 13px;
    color: #77678c;
}

.so-bar {
    height: 9px;
    background: #eee6fa;
    border-radius: 20px;
    overflow: hidden;
    margin: 5px 0 13px;
}

.so-fill {
    height: 100%;
    background: #8055c5;
    border-radius: 20px;
}
</style>
"""


# ==========================================
# TABLE TEMPLATE
# ==========================================

def template():
    return pd.DataFrame(
        ROWS,
        columns=FIELDS
    )


# ==========================================
# LOAD IMAGES AND PDF
# ==========================================

def load_images(raw, filename):

    if filename.lower().endswith(".pdf"):
        import fitz

        doc = fitz.open(
            stream=raw,
            filetype="pdf"
        )

        pages = []

        try:
            for page in doc:

                pix = page.get_pixmap(
                    matrix=fitz.Matrix(2.5, 2.5),
                    alpha=False
                )

                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                pages.append(image)

        finally:
            doc.close()

        return pages

    image = Image.open(io.BytesIO(raw))
    image = ImageOps.exif_transpose(image)

    return [image.convert("RGB")]


# ==========================================
# GEMINI CLIENT
# ==========================================

def get_gemini_client():

    from google import genai

    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except (KeyError, FileNotFoundError):
        raise RuntimeError(
            "ÙÙ ÙØªÙ Ø§ÙØ¹Ø«ÙØ± Ø¹ÙÙ GEMINI_API_KEY "
            "Ø¯Ø§Ø®Ù .streamlit/secrets.toml"
        )

    if not api_key or "Ø¶Ø¹Ù_" in api_key:
        raise RuntimeError(
            "ÙÙØªØ§Ø­ Gemini ØºÙØ± ÙÙØ¬ÙØ¯ Ø£Ù ØºÙØ± ØµØ­ÙØ­."
        )

    return genai.Client(api_key=api_key)


# ==========================================
# GEMINI PROMPT
# ==========================================

GEMINI_PROMPT = """
You are extracting handwritten student grades
from a university assessment table.

The table has six columns:
Category, CLO, PLO, Questions, Points, Marks.

Your task:
Read ONLY the handwritten values in the
Marks column.

Important instructions:

1. Marks contains the student's actual grades.
2. Points contains maximum possible grades.
3. Never copy values from Points into Marks.
4. Never guess or invent missing grades.
5. Preserve the order of the ten assessment rows.
6. Return null for blank or unreadable cells.
7. Read handwritten digits carefully.
8. Do not change the student's actual written grade.
9. If a handwritten value exceeds Points,
   still return what is actually written.
10. Do not use the CLO, PLO, or Questions
    columns as grades.
11. If the page is rotated, interpret it
    in its correct orientation.
12. If a number has a decimal point,
    preserve the decimal.
13. Read zero as zero when written.
14. Do not assume all students received
    maximum marks.
15. Return exactly ten entries.

Return a JSON object only:

{
  "marks": [
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null,
    null
  ]
}
"""


# ==========================================
# PARSE GEMINI RESPONSE
# ==========================================

def parse_gemini_response(response):

    if not response.text:
        raise ValueError(
            "Gemini ÙÙ ÙØ±Ø¬Ø¹ Ø£Ù Ø¨ÙØ§ÙØ§Øª."
        )

    try:
        data = json.loads(response.text)
    except json.JSONDecodeError:
        raise ValueError(
            "Gemini Ø£Ø±Ø¬Ø¹ Ø¨ÙØ§ÙØ§Øª ØºÙØ± ØµØ§ÙØ­Ø©."
        )

    marks = data.get("marks")

    if not isinstance(marks, list):
        raise ValueError(
            "Gemini ÙÙ ÙØ±Ø¬Ø¹ ÙØ§Ø¦ÙØ© Marks."
        )

    if len(marks) != 10:
        raise ValueError(
            f"Ø¹Ø¯Ø¯ Ø§ÙÙÙÙ Ø§ÙÙØ³ØªØ®Ø±Ø¬Ø© {len(marks)} "
            "Ø¨Ø¯ÙÙØ§ ÙÙ 10."
        )

    results = []

    for mark in marks:

        if mark is None or str(mark).strip() == "":
            results.append(
                ("", "ÙØ§Ø±Øº Ø£Ù ØºÙØ± ÙÙØ±ÙØ¡")
            )
            continue

        if isinstance(mark, bool):
            results.append(
                ("", "ÙØ±Ø§Ø¡Ø© ØºÙØ± ÙØ¤ÙØ¯Ø©")
            )
            continue

        value = str(mark).strip()
        value = value.replace(",", ".")

        if not re.fullmatch(
            r"\d{1,2}(?:\.\d+)?",
            value
        ):
            results.append(
                ("", "ÙØ±Ø§Ø¡Ø© ØºÙØ± ÙØ¤ÙØ¯Ø©")
            )
            continue

        number = float(value)

        if number > 100:
            results.append(
                ("", "ÙØ±Ø§Ø¡Ø© ØºÙØ± ÙØ¤ÙØ¯Ø©")
            )
            continue

        results.append(
            (
                f"{number:g}",
                "ÙØ±Ø§Ø¡Ø© Gemini - ØªØ­ØªØ§Ø¬ ÙØ±Ø§Ø¬Ø¹Ø©"
            )
        )

    return results


# ==========================================
# RETRYABLE GEMINI ERRORS
# ==========================================

def is_retryable_error(exc):

    message = str(exc).lower()

    return any(
        keyword in message
        for keyword in [
            "503",
            "unavailable",
            "high demand",
            "overloaded",
            "429",
            "resource_exhausted",
            "rate limit",
            "timeout",
            "deadline_exceeded",
            "temporarily"
        ]
    )


def is_model_unavailable(exc):

    message = str(exc).lower()

    return any(
        keyword in message
        for keyword in [
            "404",
            "not_found",
            "no longer available",
            "not supported",
            "not found"
        ]
    )


# ==========================================
# GEMINI OCR WITH RETRIES
# ==========================================

def read_with_gemini(image):

    from google.genai import types

    client = get_gemini_client()

    # Try a primary model, then alternatives.
    # Availability depends on the Google account.
    models = [
        "gemini-3.8-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite"
    ]

    last_error = None

    for model_name in models:

        for attempt in range(3):

            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[
                        GEMINI_PROMPT,
                        image
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0,
                        response_mime_type="application/json"
                    )
                )

                return parse_gemini_response(response)

            except Exception as exc:

                last_error = exc

                if is_model_unavailable(exc):
                    break

                if is_retryable_error(exc):

                    if attempt < 2:
                        time.sleep(
                            2 * (attempt + 1)
                        )
                        continue

                    break

                # Invalid key, permission errors,
                # and other failures are not fixed
                # by repeated requests.
                raise

    raise RuntimeError(
        "ØªØ¹Ø°Ø± Ø§ÙØ§ØªØµØ§Ù Ø¨ÙÙØ§Ø°Ø¬ Gemini: "
        + str(last_error)
    )


# ==========================================
# EASYOCR FALLBACK
# ==========================================

@st.cache_resource(show_spinner=False)
def easyocr_reader():

    import easyocr

    return easyocr.Reader(
        ["en"],
        gpu=False,
        verbose=False
    )


def grayscale(image):

    image = ImageOps.grayscale(image)

    if image.width < 1100:

        factor = 1100 / image.width

        image = image.resize(
            (
                1100,
                round(image.height * factor)
            ),
            Image.Resampling.LANCZOS
        )

    return image


def clusters(indices, min_width=2):

    if not len(indices):
        return []

    groups = []

    start = previous = int(indices[0])

    for value in indices[1:]:

        value = int(value)

        if value > previous + 2:

            if previous - start + 1 >= min_width:
                groups.append(
                    (start, previous)
                )

            start = value

        previous = value

    if previous - start + 1 >= min_width:
        groups.append(
            (start, previous)
        )

    return [
        (a + b) // 2
        for a, b in groups
    ]


# ==========================================
# FIND ORIGINAL TABLE GRID
# ==========================================

def grid_candidates(image):

    arr = np.asarray(
        grayscale(image)
    )

    dark = arr < 115

    height, width = dark.shape

    row_counts = dark.sum(axis=1)

    lines = clusters(
        np.flatnonzero(
            row_counts > width * 0.47
        )
    )

    if len(lines) < 11:
        return None

    best = None

    for start in range(len(lines)):

        for end in range(
            start + 10,
            min(start + 17, len(lines))
        ):

            group = lines[start:end + 1]

            gaps = np.diff(group)

            if (
                len(gaps) < 10
                or np.median(gaps) < 15
            ):
                continue

            for offset in range(
                len(gaps) - 9
            ):

                sub = gaps[
                    offset:offset + 10
                ]

                med = float(
                    np.median(sub)
                )

                if med <= 0:
                    continue

                irregularity = float(
                    np.median(
                        np.abs(sub - med)
                    ) / med
                )

                if irregularity > 0.25:
                    continue

                first = group[offset]
                last = group[offset + 10]

                score = (
                    (last - first) / height
                    - irregularity * 2
                )

                if best is None or score > best[0]:

                    best = (
                        score,
                        group[
                            offset:offset + 11
                        ]
                    )

    if best is None:
        return None

    boundaries = best[1]

    y0 = boundaries[0]
    y1 = boundaries[-1]

    band = dark[
        max(0, y0 + 4):
        min(height, y1 - 4)
    ]

    if band.size == 0:
        return None

    col_counts = band.sum(axis=0)

    verticals = clusters(
        np.flatnonzero(
            col_counts
            > band.shape[0] * 0.60
        )
    )

    right_side = [
        x for x in verticals
        if x > width * 0.52
    ]

    if len(right_side) < 2:
        return None

    right_edge = max(right_side)

    left_options = [
        x for x in right_side
        if x < right_edge - 30
    ]

    if not left_options:
        return None

    left_edge = max(left_options)

    if right_edge - left_edge < 35:
        return None

    return (
        boundaries,
        left_edge,
        right_edge
    )


# ==========================================
# EASYOCR DIGIT RECOGNITION
# ==========================================

def recognize_digit_cell(cell):

    cell = grayscale(cell)

    cell = ImageOps.autocontrast(
        cell,
        cutoff=2
    )

    variants = [
        cell,
        ImageEnhance.Contrast(
            cell
        ).enhance(2.0),
        ImageEnhance.Sharpness(
            cell
        ).enhance(2.0)
    ]

    votes = {}

    for variant in variants:

        variant = variant.resize(
            (
                variant.width * 3,
                variant.height * 3
            ),
            Image.Resampling.LANCZOS
        )

        try:
            result = easyocr_reader().readtext(
                np.asarray(variant),
                detail=1,
                paragraph=False,
                allowlist="0123456789.",
                decoder="greedy"
            )

        except Exception:
            continue

        for _, text, confidence in result:

            text = re.sub(
                r"\s+",
                "",
                str(text)
            )

            if not re.fullmatch(
                r"\d{1,2}(?:\.\d)?",
                text
            ):
                continue

            value = float(text)

            if value > 100:
                continue

            normalized = f"{value:g}"

            if confidence >= 0.20:

                votes[normalized] = (
                    votes.get(normalized, 0)
                    + 1
                )

    if not votes:
        return "", "ØºÙØ± ÙÙØ±ÙØ¡"

    winner, count = max(
        votes.items(),
        key=lambda item: item[1]
    )

    sorted_votes = sorted(
        votes.values(),
        reverse=True
    )

    if count < 2:
        return "", "ÙØ±Ø§Ø¡Ø© ØºÙØ± ÙØ¤ÙØ¯Ø©"

    if (
        len(sorted_votes) > 1
        and sorted_votes[1] == count
    ):
        return "", "ÙØ±Ø§Ø¡Ø© ØºÙØ± ÙØ¤ÙØ¯Ø©"

    status = (
        "ÙØ­ØªØ§Ø¬ ÙØ±Ø§Ø¬Ø¹Ø©"
        if len(votes) > 1
        else "ÙÙØ±ÙØ¡ Ø¢ÙÙÙØ§ - EasyOCR"
    )

    return winner, status


# ==========================================
# READ ORIGINAL TABLE WITH EASYOCR
# ==========================================

def read_with_easyocr(image):

    for angle in (0, 90, 270, 180):

        rotated = image.rotate(
            angle,
            expand=True
        )

        grid = grid_candidates(rotated)

        if grid is None:
            continue

        boundaries, x0, x1 = grid

        # The detected grid is based on
        # the resized grayscale image.
        prepared = grayscale(rotated)

        results = []

        for i in range(10):

            top = boundaries[i]
            bottom = boundaries[i + 1]

            crop = prepared.crop(
                (
                    x0 + 5,
                    top + 4,
                    x1 - 5,
                    bottom - 4
                )
            )

            value, status = recognize_digit_cell(
                crop
            )

            results.append(
                (value, status)
            )

        if any(
            value for value, _ in results
        ):
            return results

    return None


# ==========================================
# EXTRACTION
# ==========================================

def extract(raw, filename):

    pages = load_images(
        raw,
        filename
    )

    output = template()

    statuses = ["ÙÙ ØªÙÙØ±Ø£"] * 10

    warnings = []

    for page_number, page in enumerate(
        pages,
        start=1
    ):

        results = None

        # 1. Try Gemini first.
        try:
            results = read_with_gemini(page)

        except Exception as exc:

            warnings.append(
                f"Ø§ÙØµÙØ­Ø© {page_number}: "
                f"ØªØ¹Ø°Ø± Ø§Ø³ØªØ®Ø¯Ø§Ù Gemini: {exc}"
            )

        # 2. Use EasyOCR if Gemini fails.
        if results is None:

            try:
                results = read_with_easyocr(
                    page
                )

            except Exception as exc:

                warnings.append(
                    f"Ø§ÙØµÙØ­Ø© {page_number}: "
                    f"ØªØ¹Ø°Ø± Ø§Ø³ØªØ®Ø¯Ø§Ù EasyOCR: {exc}"
                )

        if results is None:
            continue

        for i, (value, status) in enumerate(
            results
        ):

            if (
                value
                and not str(
                    output.at[i, "Marks"]
                ).strip()
            ):

                output.at[i, "Marks"] = value

                statuses[i] = status

            elif (
                not value
                and statuses[i] == "ÙÙ ØªÙÙØ±Ø£"
            ):
                statuses[i] = status

        if all(
            str(value).strip()
            for value in output["Marks"]
        ):
            break

    return (
        output,
        statuses,
        pages,
        warnings
    )


# ==========================================
# PLO ANALYSIS
# ==========================================

def analyze(df):

    data = df[
        ["PLO", "Points", "Marks"]
    ].copy().fillna("")

    data["PLO"] = (
        data["PLO"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    for col in ("Points", "Marks"):

        data[col] = pd.to_numeric(
            data[col]
            .astype(str)
            .str.replace(
                ",",
                ".",
                regex=False
            ),
            errors="coerce"
        )

    valid = (
        data["PLO"].str.fullmatch(
            r"[KSV]\d+",
            na=False
        )
        & data["Points"].gt(0)
        & data["Marks"].ge(0)
        & data["Marks"].le(
            data["Points"]
        )
    )

    good = data[valid]

    if good.empty:

        return (
            pd.DataFrame(),
            None,
            int((~valid).sum())
        )

    summary = good.groupby(
        "PLO",
        as_index=False
    )[["Points", "Marks"]].sum()

    summary["Ø§ÙÙØ³Ø¨Ø© %"] = (
        100
        * summary["Marks"]
        / summary["Points"]
    ).round(1)

    earned = float(
        good["Marks"].sum()
    )

    maximum = float(
        good["Points"].sum()
    )

    return (
        summary,
        (
            earned,
            maximum,
            earned / maximum * 100
        ),
        int((~valid).sum())
    )


# ==========================================
# EXCEL EXPORT
# ==========================================

def make_excel(table, summary):

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        table.to_excel(
            writer,
            index=False,
            sheet_name="Student Grades"
        )

        if not summary.empty:

            summary.to_excel(
                writer,
                index=False,
                sheet_name="PLO Results"
            )

        for sheet in writer.book.worksheets:

            sheet.freeze_panes = "A2"

            for column in sheet.columns:

                sheet.column_dimensions[
                    column[0].column_letter
                ].width = 23

    return output.getvalue()


# ==========================================
# CAMERA PAGE
# ==========================================

def show_camera_page():

    st.markdown(
        CSS,
        unsafe_allow_html=True
    )

    st.markdown(
        """
        <div class="so-header">
            <div class="heading">
                ð· ØµÙØ­Ø© Ø§ÙØªØµÙÙØ± ÙØ§ÙØ§Ø³ØªØ®Ø±Ø§Ø¬ Ø§ÙØ°ÙÙ
            </div>
            <div class="sub">
                ÙØ±Ø§Ø¡Ø© Ø¯Ø±Ø¬Ø§Øª Ø§ÙØ·Ø§ÙØ¨ Ø§ÙÙÙØªÙØ¨Ø© Ø¨Ø§ÙÙÙÙ
                ÙØªØ­ÙÙÙ ÙØ®Ø±Ø¬Ø§Øª Ø§ÙØªØ¹ÙÙ
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # ======================================
    # 1. UPLOAD
    # ======================================

    with st.container(border=True):

        st.subheader(
            "Ù¡. Ø±ÙØ¹ ÙÙÙ Ø§Ø®ØªØ¨Ø§Ø± Ø§ÙØ·Ø§ÙØ¨"
        )

        upload = st.file_uploader(
            "Ø§Ø±ÙØ¹Ù ØµÙØ±Ø© Ø£Ù PDF Ø§ÙØ®Ø§Øµ Ø¨Ø§ÙØ·Ø§ÙØ¨",
            type=[
                "pdf",
                "png",
                "jpg",
                "jpeg"
            ],
            key="cam_upload"
        )

    if upload is None:

        st.info(
            "ÙØ±Ø¬Ù Ø±ÙØ¹ ÙÙÙ Ø§ÙØ·Ø§ÙØ¨ ÙÙØ±Ø§Ø¡Ø© Ø¯Ø±Ø¬Ø§ØªÙ."
        )

        return

    raw = upload.getvalue()

    source_id = (
        hashlib.sha256(raw).hexdigest()[:16]
        + "_retry_fallback_v1"
    )

    # ======================================
    # 2. EXTRACTION
    # ======================================

    if st.session_state.get("cam_src") != source_id:

        try:

            with st.spinner(
                "Ø¬Ø§Ø±Ù ÙØ±Ø§Ø¡Ø© Ø§ÙØ¯Ø±Ø¬Ø§Øª ÙØªØ­ÙÙÙ Ø§ÙÙÙÙ..."
            ):

                base, statuses, pages, warnings = extract(
                    raw,
                    upload.name
                )

        except Exception as exc:

            st.error(
                "ØªØ¹Ø°Ø±Øª ÙØ¹Ø§ÙØ¬Ø© Ø§ÙÙÙÙ."
            )

            st.caption(
                f"Ø³Ø¨Ø¨ Ø§ÙØ®Ø·Ø£: {exc}"
            )

            base = template()

            statuses = ["ÙÙ ØªÙÙØ±Ø£"] * 10

            warnings = [str(exc)]

            try:
                pages = load_images(
                    raw,
                    upload.name
                )
            except Exception:
                pages = []

        st.session_state["cam_table"] = base

        st.session_state["cam_statuses"] = statuses

        st.session_state["cam_pages"] = pages

        st.session_state["cam_warnings"] = warnings

        st.session_state["cam_src"] = source_id

        st.session_state["cam_approved"] = None

    base = st.session_state["cam_table"]

    statuses = st.session_state["cam_statuses"]

    warnings = st.session_state.get(
        "cam_warnings",
        []
    )

    # ======================================
    # PREVIEW
    # ======================================

    with st.expander(
        "ÙØ¹Ø§ÙÙØ© Ø§ÙÙÙÙ Ø§ÙÙØ±ÙÙØ¹"
    ):

        for page in st.session_state["cam_pages"]:

            st.image(
                page,
                use_container_width=True
            )

    if warnings:

        with st.expander(
            "ØªÙØ§ØµÙÙ ÙØ­Ø§ÙÙØ§Øª Ø§ÙÙØ±Ø§Ø¡Ø©"
        ):

            for warning in warnings:

                st.warning(warning)

    found = sum(
        bool(str(value).strip())
        for value in base["Marks"]
    )

    if found:

        st.warning(
            f"ØªÙ Ø§Ø³ØªØ®Ø±Ø§Ø¬ {found} ÙÙ 10 Ø¯Ø±Ø¬Ø§Øª Ø¢ÙÙÙØ§. "
            "Ø±Ø§Ø¬Ø¹Ù Ø¬ÙÙØ¹ Ø§ÙØ¯Ø±Ø¬Ø§Øª ÙØ¨Ù Ø§ÙØ§Ø¹ØªÙØ§Ø¯."
        )

    else:

        st.warning(
            "ÙÙ ÙØªÙ Ø§Ø³ØªØ®Ø±Ø§Ø¬ Ø¯Ø±Ø¬Ø§Øª ÙÙØ«ÙÙØ©. "
            "ÙÙÙÙÙ Ø¥Ø¯Ø®Ø§Ù Ø§ÙØ¯Ø±Ø¬Ø§Øª ÙØ¯ÙÙÙØ§."
        )

    # ======================================
    # 3. REVIEW
    # ======================================

    with st.container(border=True):

        st.subheader(
            "Ù¢. ÙØ±Ø§Ø¬Ø¹Ø© Ø§ÙØ¨ÙØ§ÙØ§Øª Ø§ÙÙÙØªØ´ÙØ©"
        )

        st.caption(
            "Ø±Ø§Ø¬Ø¹Ù Ø¯Ø±Ø¬Ø§Øª Marks ÙØµØ­Ø­Ù "
            "Ø£Ù ÙÙÙØ© ØºÙØ± Ø¯ÙÙÙØ©."
        )

        corrected = st.data_editor(
            base,
            hide_index=True,
            num_rows="dynamic",
            use_container_width=True,
            key=f"editor_retry_{source_id}"
        ).fillna("")

        with st.expander(
            "Ø­Ø§ÙØ© Ø§ÙÙØ±Ø§Ø¡Ø© Ø§ÙØ¢ÙÙØ© ÙÙÙ ØµÙ"
        ):

            st.dataframe(
                pd.DataFrame({
                    "CLO": base["CLO"],
                    "Ø­Ø§ÙØ© Ø§ÙÙØ±Ø§Ø¡Ø©": statuses
                }),
                hide_index=True,
                use_container_width=True
            )

    # ======================================
    # 4. PLO ANALYSIS
    # ======================================

    with st.container(border=True):

        st.subheader(
            "Ù£. ØªØ­ÙÙÙ ÙØ®Ø±Ø¬Ø§Øª Ø§ÙØªØ¹ÙÙ (PLO)"
        )

        summary, total, incomplete = analyze(
            corrected
        )

        if summary.empty:

            st.info(
                "Ø±Ø§Ø¬Ø¹Ù Ø¯Ø±Ø¬Ø§Øª Marks ÙØ¥Ø¸ÙØ§Ø± Ø§ÙÙØ³Ø¨."
            )

        else:

            for _, row in summary.iterrows():

                pct = float(
                    row["Ø§ÙÙØ³Ø¨Ø© %"]
                )

                st.markdown(
                    f"**{row['PLO']}** "
                    f"(Ø§ÙÙØ­ØµÙØ©: "
                    f"{row['Marks']:g}/"
                    f"{row['Points']:g}): "
                    f"**{pct:.1f}%**"
                )

                st.markdown(
                    f"""
                    <div class="so-bar">
                        <div class="so-fill"
                             style="width:{pct:.1f}%">
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            earned, maximum, percent = total

            st.metric(
                "Ø§ÙÙØ³Ø¨Ø© Ø§ÙØ¥Ø¬ÙØ§ÙÙØ© ÙØªØ­ÙÙÙ Ø§ÙÙØ®Ø±Ø¬Ø§Øª",
                f"{percent:.1f}%",
                f"{earned:g} ÙÙ {maximum:g} Ø¯Ø±Ø¬Ø©"
            )

        if incomplete:

            st.warning(
                f"ÙÙØ§Ù {incomplete} ØµÙÙÙ ÙØ§ÙØµØ© "
                "Ø£Ù Ø¯Ø±Ø¬Ø§ØªÙØ§ Ø£ÙØ¨Ø± ÙÙ Points. "
                "ÙØ§ ØªØ¯Ø®Ù ÙÙ Ø­Ø³Ø§Ø¨ Ø§ÙÙØ³Ø¨ Ø­ØªÙ ØªÙØ±Ø§Ø¬ÙØ¹."
            )

    # ======================================
    # 5. APPROVAL AND EXPORT
    # ======================================

    with st.container(border=True):

        st.subheader(
            "Ù¤. Ø§Ø¹ØªÙØ§Ø¯ ÙØªØµØ¯ÙØ±"
        )

        reviewed = st.checkbox(
            "Ø±Ø§Ø¬Ø¹Øª Ø§ÙØ¨ÙØ§ÙØ§Øª ÙØ£ÙØ§ÙÙ Ø¹ÙÙ Ø§Ø¹ØªÙØ§Ø¯ Ø§ÙØ¬Ø¯ÙÙ",
            key=f"cam_review_{source_id}"
        )

        signature = hashlib.sha256(
            corrected.to_csv(
                index=False
            ).encode("utf-8")
        ).hexdigest()

        if st.button(
            "Ø§Ø¹ØªÙØ§Ø¯ Ø§ÙØ¬Ø¯ÙÙ",
            type="primary",
            use_container_width=True,
            disabled=not reviewed,
            key=f"cam_approve_{source_id}"
        ):

            st.session_state["cam_approved"] = signature

        if (
            st.session_state.get("cam_approved")
            == signature
        ):

            st.success(
                "ØªÙ Ø§Ø¹ØªÙØ§Ø¯ Ø§ÙØ¬Ø¯ÙÙ."
            )

            a, b = st.columns(2)

            with a:

                st.download_button(
                    "ØªØµØ¯ÙØ± Excel",
                    data=make_excel(
                        corrected,
                        summary
                    ),
                    file_name="SmartOutlier.xlsx",
                    mime=(
                        "application/vnd.openxmlformats-"
                        "officedocument.spreadsheetml.sheet"
                    ),
                    use_container_width=True
                )

            with b:

                st.download_button(
                    "ØªØµØ¯ÙØ± CSV",
                    data=corrected.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    file_name="SmartOutlier.csv",
                    mime="text/csv",
                    use_container_width=True
                )


if __name__ == "__main__":
    show_camera_page()