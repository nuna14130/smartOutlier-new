import os
import re
import json
import base64
import secrets
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import streamlit as st

st.cache = st.cache_resource

from streamlit_cookies_manager import EncryptedCookieManager

from auth_db import (
    create_user,
    authenticate_user,
    create_login_session,
    get_session_user,
    revoke_login_session,
)

from grades import show_grades_page
from settings import show_settings_page, apply_app_settings
from file import show_files_page
from camera import show_camera_page
from electronic_grading import show_electronic_grading_page
from brand import LOGO_B64

try:
    from finances import show_finances_page as _external_finances_page
except Exception:
    _external_finances_page = None

try:
    from i18n import get_lang, t
except Exception:
    def get_lang() -> str:
        lang = st.session_state.get("language", "ar") if hasattr(st, "session_state") else "ar"
        return "en" if lang == "en" else "ar"

    _FALLBACK_AR = {
        "app_name": "MetricA",
        "app_sub": "التقييم الأكاديمي وتحليل النتائج",
        "home": "الرئيسية",
        "grades": "تحليل الدرجات",
        "finances": "التحليل المالي",
        "files": "الملفات والبيانات",
        "camera": "الراصد الذكي",
        "settings": "الإعدادات",
        "logout": "تسجيل الخروج",
        "back": "← العودة إلى الرئيسية",
        "accuracy": "دقة التحليل",
        "outliers": "القيم الشاذة",
        "start_grades": "ابدأ تحليل الدرجات ←",
        "start_finances": "ابدأ التحليل المالي ←",
        "login": "تسجيل الدخول",
        "login_sub": "مرحبًا بك في MetricA",
        "username": "اسم المستخدم",
        "username_ph": "اكتبي اسمك",
        "password": "كلمة المرور",
        "password_ph": "اكتبي كلمة المرور",
        "enter": "دخول",
        "login_warn": "اكتبي اسم المستخدم وكلمة المرور.",
        "welcome_back": "مرحباً بعودتك",
        "dash_title": "لوحة التحكم",
        "dash_sub": "نظرة شاملة على أداء الطلاب ونتائج التحليل",
        "kpi_students": "إجمالي الطلاب",
        "kpi_ops": "عمليات التحليل",
        "grade_dist": "توزيع درجات الطلاب",
        "finance_trend": "الاتجاه العام للأداء المالي",
        "possible_outlier": "قيمة شاذة محتملة",
        "recent": "آخر الأنشطة",
        "search_ph": "البحث في النظام...",
        "view_all": "عرض الكل ←",
    }

    _FALLBACK_EN = {
        "app_name": "MetricA",
        "app_sub": "Academic Assessment & Outcome Analysis",
        "home": "Home",
        "grades": "Grade Analysis",
        "finances": "Financial Analysis",
        "files": "Files & Data",
        "camera": "Smart Grader",
        "settings": "Settings",
        "logout": "Log Out",
        "back": "← Back to Home",
        "accuracy": "Analysis accuracy",
        "outliers": "Outliers",
        "start_grades": "Start Grade Analysis ←",
        "start_finances": "Start Financial Analysis ←",
        "login": "Log In",
        "login_sub": "Welcome to MetricA",
        "username": "Username",
        "username_ph": "Enter your name",
        "password": "Password",
        "password_ph": "Enter your password",
        "enter": "Log In",
        "login_warn": "Enter username and password.",
        "welcome_back": "Welcome back",
        "dash_title": "Dashboard",
        "dash_sub": "A complete view of student performance and analysis results",
        "kpi_students": "Total students",
        "kpi_ops": "Analysis runs",
        "grade_dist": "Student grade distribution",
        "finance_trend": "Overall financial performance",
        "possible_outlier": "Possible outlier",
        "recent": "Recent activity",
        "search_ph": "Search the system...",
        "view_all": "← View all",
    }

    def t(key: str, **kwargs) -> str:
        table = _FALLBACK_EN if get_lang() == "en" else _FALLBACK_AR
        val = table.get(key, key)
        return val.format(**kwargs) if kwargs else val




# ============================================
# حفظ الملفات والمجلدات مركزيًا في الملفات والتخزين
# ============================================

BASE_STORAGE_ROOT = Path(__file__).with_name("user_files")
GRADES_STORAGE_ROOT = Path(__file__).with_name("grades_storage")


def get_active_user_storage_dir(subfolder: str = "") -> Path:
    user_id = st.session_state.get("user_id")
    owner_folder = f"u_{user_id}" if user_id is not None else "shared"
    target_dir = BASE_STORAGE_ROOT / owner_folder
    if subfolder:
        safe_sub = re.sub(r'[\\/:*?"<>|]+', "_", str(subfolder).strip())
        if safe_sub:
            target_dir = target_dir / safe_sub
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir


def save_to_managed_storage(
    file_bytes: bytes,
    file_name: str,
    subfolder: str = "",
    overwrite: bool = True,
) -> Path:
    target_dir = get_active_user_storage_dir(subfolder=subfolder)
    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", Path(str(file_name)).name).strip()
    if not safe_name:
        safe_name = "exported_file.xlsx"

    dest_path = target_dir / safe_name
    if not overwrite and dest_path.exists():
        stem = dest_path.stem
        suffix = dest_path.suffix
        counter = 1
        while dest_path.exists():
            dest_path = target_dir / f"{stem}_{counter}{suffix}"
            counter += 1

    dest_path.write_bytes(file_bytes)
    return dest_path


def ensure_managed_folder(folder_name: str, parent_subfolder: str = "") -> Path:
    parent_dir = get_active_user_storage_dir(subfolder=parent_subfolder)
    fallback_folder = "مجلد_جديد" if get_lang() == "ar" else "new_folder"
    safe_folder = re.sub(r'[\\/:*?"<>|]+', "_", str(folder_name).strip()) or fallback_folder
    folder_path = parent_dir / safe_folder
    folder_path.mkdir(parents=True, exist_ok=True)
    return folder_path


def _format_bytes_size(size_bytes: int) -> str:
    if size_bytes <= 0:
        return "0 B"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.3f} GB"


def get_real_recent_activities(limit: int = 5):
    is_ar = get_lang() == "ar"
    activities = []

    user_id = st.session_state.get("user_id")
    user_files_dir = get_active_user_storage_dir()

    if user_files_dir.exists():
        for f in user_files_dir.rglob("*"):
            if f.is_file():
                try:
                    stat = f.stat()
                    ext = f.suffix.lower().lstrip(".") or ("ملف" if is_ar else "file")
                    if ext in ("xlsx", "xls", "csv"):
                        act_type = "ملف درجات" if is_ar else "Grades file"
                        pill_cls = "grades"
                        target_page = "grades"
                    elif ext == "pdf":
                        act_type = "تقرير" if is_ar else "Report"
                        pill_cls = "report"
                        target_page = "files"
                    else:
                        act_type = ext.upper()
                        pill_cls = "finance"
                        target_page = "files"

                    try:
                        rel_parent = f.parent.relative_to(user_files_dir)
                        folder_rel = "" if str(rel_parent) == "." else str(rel_parent).replace("\\", "/")
                    except ValueError:
                        folder_rel = ""

                    activities.append({
                        "sort_ts": stat.st_mtime,
                        "name": f.name,
                        "type": act_type,
                        "pill_cls": pill_cls,
                        "date": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %I:%M %p"),
                        "status": "مكتمل" if is_ar else "Completed",
                        "status_cls": "done",
                        "size_str": _format_bytes_size(stat.st_size),
                        "full_path": str(f),
                        "folder_rel": folder_rel,
                        "target_page": target_page,
                    })
                except OSError:
                    continue

    if user_id is not None:
        idx_path = GRADES_STORAGE_ROOT / f"user_{user_id}" / "index.json"
        if idx_path.exists():
            try:
                records = json.loads(idx_path.read_text(encoding="utf-8"))
                for rec in records:
                    updated_raw = rec.get("updated_at") or rec.get("created_at") or ""
                    ts = 0.0
                    date_disp = updated_raw
                    try:
                        dt = datetime.strptime(updated_raw, "%Y-%m-%d %H:%M:%S")
                        ts = dt.timestamp()
                        date_disp = dt.strftime("%d/%m/%Y %I:%M %p")
                    except ValueError:
                        pass

                    activities.append({
                        "sort_ts": ts,
                        "name": str(rec.get("filename") or ("ملف درجات" if is_ar else "Grades file")),
                        "type": "تحليل درجات" if is_ar else "Grade Analysis",
                        "pill_cls": "grades",
                        "date": date_disp,
                        "status": "مكتمل" if is_ar else "Completed",
                        "status_cls": "done",
                        "size_str": _format_bytes_size(int(rec.get("size_bytes") or 0)) if rec.get("size_bytes") else ("تحليل محفوظ" if is_ar else "Saved analysis"),
                        "full_path": str(rec.get("path") or idx_path.parent),
                        "folder_rel": "",
                        "target_page": "grades",
                    })
            except Exception:
                pass

    activities.sort(key=lambda item: item["sort_ts"], reverse=True)
    return activities[:limit]


def search_system_items(query: str):
    q = (query or "").strip().lower()
    if not q:
        return []

    is_ar = get_lang() == "ar"
    results = []

    pages_catalog = [
        {
            "target": "grades",
            "title": "تحليل الدرجات" if is_ar else "Grade Analysis",
            "category": "قسم النظام" if is_ar else "System Section",
            "keywords": ["درجات", "قيم شاذة", "iqr", "z-score", "grades", "outliers"],
        },
        {
            "target": "finances",
            "title": "التحليل المالي" if is_ar else "Financial Analysis",
            "category": "قسم النظام" if is_ar else "System Section",
            "keywords": ["مالي", "مالية", "أداء", "finance", "financial", "trend"],
        },
        {
            "target": "files",
            "title": "الملفات والبيانات" if is_ar else "Files & Data",
            "category": "قسم النظام" if is_ar else "System Section",
            "keywords": ["ملفات", "مجلد", "تخزين", "سعة", "رفع", "files", "folders", "storage"],
        },
        {
            "target": "camera",
            "title": "الراصد الذكي" if is_ar else "Smart Grader",
            "category": "قسم النظام" if is_ar else "System Section",
            "keywords": ["راصد", "رصد", "إلكتروني", "اختبار", "camera", "grader", "scan"],
        },
        {
            "target": "settings",
            "title": "الإعدادات" if is_ar else "Settings",
            "category": "قسم النظام" if is_ar else "System Section",
            "keywords": ["إعدادات", "لغة", "مظهر", "داكن", "فاتح", "settings", "language", "theme"],
        },
    ]

    for page_item in pages_catalog:
        haystack = f"{page_item['title'].lower()} {' '.join(page_item['keywords'])}"
        if q in haystack:
            results.append({
                "title": page_item["title"],
                "badge": page_item["category"],
                "target": page_item["target"],
                "action_label": "انتقال" if is_ar else "Open",
            })

    user_files_dir = get_active_user_storage_dir()
    if user_files_dir.exists():
        for entry in user_files_dir.rglob("*"):
            if q in entry.name.lower():
                rel_parent = ""
                try:
                    parent_rel = entry.parent.relative_to(user_files_dir)
                    rel_parent = "" if str(parent_rel) == "." else str(parent_rel).replace("\\", "/")
                except ValueError:
                    rel_parent = ""

                results.append({
                    "title": entry.name,
                    "badge": ("مجلد" if entry.is_dir() else "ملف") if is_ar else ("Folder" if entry.is_dir() else "File"),
                    "target": "files",
                    "folder_path": rel_parent if entry.is_dir() else rel_parent,
                    "action_label": "فتح في الملفات" if is_ar else "Open in Files",
                })

    for act in get_real_recent_activities(limit=20):
        if q in str(act.get("name", "")).lower() or q in str(act.get("type", "")).lower():
            results.append({
                "title": act["name"],
                "badge": act["type"],
                "target": "grades" if "درجات" in act["type"] or "grade" in act["type"].lower() else "files",
                "action_label": "عرض" if is_ar else "View",
            })

    return results[:8]


# ============================================
# جلسات تسجيل الدخول
# ============================================

SECRET_PATH = Path(__file__).with_name(
    ".smartoutlier_cookie_secret"
)


def get_cookie_secret():
    env_secret = os.environ.get(
        "SMARTOUTLIER_COOKIE_SECRET"
    )

    if env_secret:
        return env_secret

    if SECRET_PATH.exists():
        return SECRET_PATH.read_text(
            encoding="utf-8"
        ).strip()

    secret = secrets.token_urlsafe(48)

    try:
        fd = os.open(
            str(SECRET_PATH),
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600
        )

        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(secret)

    except FileExistsError:
        secret = SECRET_PATH.read_text(
            encoding="utf-8"
        ).strip()

    return secret


cookies = EncryptedCookieManager(
    prefix="smartoutlier_",
    password=get_cookie_secret()
)

if not cookies.ready():
    st.stop()


# ============================================
# حالة الصفحة
# ============================================

if "page" not in st.session_state:
    st.session_state.page = "login"

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "username" not in st.session_state:
    st.session_state.username = ""

if "user_id" not in st.session_state:
    st.session_state.user_id = None

if "theme" not in st.session_state:
    st.session_state.theme = "light"

if "language" not in st.session_state:
    st.session_state.language = "ar"

if "selected_activity_idx" not in st.session_state:
    st.session_state.selected_activity_idx = None


# ============================================
# استرجاع جلسة الدخول
# ============================================

session_token = cookies.get("login_token")

if session_token:
    session_user = get_session_user(session_token)

    if session_user:
        st.session_state.username = session_user["username"]
        st.session_state.user_id = session_user["id"]
        st.session_state.logged_in = True

        if st.session_state.page == "login":
            st.session_state.page = "home"

    else:
        cookies["login_token"] = ""
        cookies.save()

        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.user_id = None
        st.session_state.page = "login"

else:
    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.user_id = None
    st.session_state.page = "login"


# ============================================
# النصوص والمساعدات (مرتبطة بـ i18n.py)
# ============================================

def _at(key: str, **kwargs) -> str:
    lang = get_lang()
    extra = {
        "ar": {
            "nav_home": "الرئيسية",
            "nav_grades": "تحليل الدرجات",
            "nav_finances": "التحليل المالي",
            "nav_files": "الملفات والبيانات",
            "nav_camera": "الراصد الذكي",
            "nav_settings": "الإعدادات",
            "banner_slogan": "بيانات أفضل.. مستقبل أذكى",
            "start_grades": "ابدأ تحليل الدرجات ←",
            "start_finances": "ابدأ التحليل المالي ←",
            "fin_tag": "✦ MetricA • التحليل المالي",
            "fin_title": "التحليل المالي",
            "fin_sub": "متابعة الاتجاه العام للأداء المالي واكتشاف القيم الشاذة في البيانات المالية",
            "fin_k1": "إجمالي القيم المالية",
            "fin_k2": "المتوسط الشهري (ألف)",
            "fin_k3": "أعلى قيمة مسجلة (ألف)",
            "fin_chart_title": "الاتجاه العام للأداء المالي",
            "fin_tip": "يمكنك رفع ملف بيانات مالية من صفحة «الملفات والبيانات» لتحليل بياناتك الخاصة.",
            "no_recent": "لا توجد أنشطة مسجلة بعد. ارفعي ملفًا أو احفظي تحليلًا ليظهر هنا.",
            "guest_user": "مستخدم النظام",
            "col_file": "اسم الملف",
            "col_type": "النوع",
            "col_date": "تاريخ التحديث",
            "col_status": "الحالة",
            "col_action": "الإجراء",
            "view_details": "عرض التفاصيل",
            "detail_title": "تفاصيل النشاط",
            "detail_size": "الحجم",
            "detail_path": "المسار",
            "detail_open_files": "فتح في الملفات",
            "detail_open_grades": "فتح في تحليل الدرجات",
            "detail_close": "إغلاق",
            "account_label": "الحساب",
            "mode_login": "تسجيل الدخول",
            "mode_register": "إنشاء حساب",
            "confirm_password": "تأكيد كلمة المرور",
            "create_account_btn": "إنشاء الحساب",
            "pw_mismatch": "كلمتا المرور غير متطابقتين.",
            "account_created": "تم إنشاء الحساب. اختاري تسجيل الدخول الآن.",
            "login_success": "تم تسجيل الدخول بنجاح",
            "invalid_creds": "اسم المستخدم أو كلمة المرور غير صحيحة.",
            "months": ["يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر"],
            "ranges": ["أقل من 60", "60 - 70", "70 - 80", "80 - 90", "أكثر من 90"],
        },
        "en": {
            "nav_home": "Home",
            "nav_grades": "Grade Analysis",
            "nav_finances": "Financial Analysis",
            "nav_files": "Files & Data",
            "nav_camera": "Smart Grader",
            "nav_settings": "Settings",
            "banner_slogan": "Better Data.. Smarter Future",
            "start_grades": "Start Grade Analysis ←",
            "start_finances": "Start Financial Analysis ←",
            "fin_tag": "✦ MetricA • Financial Analysis",
            "fin_title": "Financial Analysis",
            "fin_sub": "Track overall financial performance trends and detect outliers in financial data",
            "fin_k1": "Tracked Months",
            "fin_k2": "Monthly Average (k)",
            "fin_k3": "Peak Value (k)",
            "fin_chart_title": "Overall Financial Performance",
            "fin_tip": "You can upload a financial dataset from Files & Data to analyze your own records.",
            "no_recent": "No recorded activity yet. Upload a file or save an analysis to see it here.",
            "guest_user": "System User",
            "col_file": "File name",
            "col_type": "Type",
            "col_date": "Updated date",
            "col_status": "Status",
            "col_action": "Action",
            "view_details": "View details",
            "detail_title": "Activity Details",
            "detail_size": "Size",
            "detail_path": "Path",
            "detail_open_files": "Open in Files",
            "detail_open_grades": "Open in Grade Analysis",
            "detail_close": "Close",
            "account_label": "Account",
            "mode_login": "Log in",
            "mode_register": "Create account",
            "confirm_password": "Confirm password",
            "create_account_btn": "Create account",
            "pw_mismatch": "Passwords do not match.",
            "account_created": "Account created. Please log in.",
            "login_success": "Logged in successfully",
            "invalid_creds": "Invalid username or password.",
            "months": ["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"],
            "ranges": ["< 60", "60 - 70", "70 - 80", "80 - 90", "> 90"],
        },
    }
    if key in extra[lang]:
        val = extra[lang][key]
        if isinstance(val, str) and kwargs:
            return val.format(**kwargs)
        return val
    return t(key, **kwargs)


def tx(key):
    return _at(key)


def get_active_username():
    name = (st.session_state.get("username") or "").strip()
    return name if name else _at("guest_user")


def go_to(page_name):
    if page_name == "storage":
        page_name = "files"
    st.session_state.page = page_name
    st.rerun()


# ============================================
# بناء الواجهة بالـ HTML والرسوم
# ============================================

@lru_cache(maxsize=1)
def _dark_logo_b64() -> str:
    """
    نسخة من الشعار للوضع الداكن: الأجزاء الداكنة (الكحلي والرمادي الداكن)
    تتحول إلى أزرق مضيء، والألوان الفاتحة (التركوازي والبنفسجي) تبقى كما هي،
    والخلفية تبقى شفافة. إذا حصل أي خطأ يرجع الشعار الأصلي.
    """
    try:
        import io

        import numpy as np
        from PIL import Image

        img = Image.open(io.BytesIO(base64.b64decode(LOGO_B64))).convert("RGBA")
        alpha = img.getchannel("A")

        hsv = np.array(img.convert("RGB").convert("HSV"), dtype=np.float32)
        h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]

        dark = v < 170
        gray = s < 45

        h = np.where(dark & gray, 158.0, h)
        s = np.where(dark, np.maximum(s, 140.0), s)
        v = np.where(dark, 150.0 + v * 0.55, v)

        out = np.stack([h, s, v], axis=-1).clip(0, 255).astype(np.uint8)
        rgb = Image.fromarray(out, "HSV").convert("RGB")
        rgb.putalpha(alpha)

        buffer = io.BytesIO()
        rgb.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode()

    except Exception:
        return LOGO_B64


def logo_html(css_class="brand-logo"):
    if LOGO_B64:
        logo_data = LOGO_B64
        if st.session_state.get("theme", "light") == "dark":
            logo_data = _dark_logo_b64()
        return f'<img class="{css_class}" src="data:image/png;base64,{logo_data}" alt="MetricA">'
    return '<div class="sidebar-logo"><div class="sidebar-logo-inner"></div></div>'


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


ICONS = {
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    "bars": '<rect x="4" y="12" width="4" height="8" rx="1"/><rect x="10" y="7" width="4" height="13" rx="1"/><rect x="16" y="3" width="4" height="17" rx="1"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-9"/><path d="M15 6h6v6"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "camera": '<path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13.5" r="3.5"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="7.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "logout": '<path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4"/><path d="M16 8l4 4-4 4M20 12H9"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><circle cx="17" cy="9" r="2.8"/><path d="M17 14c2.8 0 4.5 1.8 4.5 4.5"/>',
    "warning": '<path d="M12 3L2 20h20z"/><path d="M12 10v5M12 17.5h.01"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.3"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "eye": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "spin": '<path d="M12 3a9 9 0 1 0 9 9"/>',
    "arrow": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
}


def svg_icon(name, color="#000000", size=24, sw=1.9):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{sw}" '
        f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'
    )


def icon_img(name, color, size=24, css_class="ico", sw=1.9):
    return (
        f'<img class="{css_class}" width="{size}" height="{size}" '
        f'src="data:image/svg+xml;base64,{b64(svg_icon(name, color, size, sw))}">'
    )


def wave_hand_svg() -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="none">'
        '<path d="M8.5 11.5V6.8a1.3 1.3 0 1 1 2.6 0v4.2'
        'm0-5.4V4.8a1.3 1.3 0 1 1 2.6 0v6.2'
        'm0-5.2V5.4a1.3 1.3 0 1 1 2.6 0v6.4'
        'm0-4.8V7.6a1.3 1.3 0 1 1 2.6 0v7.9'
        'c0 3.3-2.5 5.5-5.7 5.5-2.7 0-4.7-1.6-6.1-4.1l-.9-1.6a1.3 1.3 0 0 1 2.2-1.3l1.3 1.9" '
        'stroke="#1F6F8B" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M18.2 5.2a6.2 6.2 0 0 1 2.1 2.5" stroke="#7A77E8" stroke-width="1.8" stroke-linecap="round"/>'
        '<path d="M16.8 6.8a4.2 4.2 0 0 1 1.4 1.7" stroke="#7A77E8" stroke-width="1.8" stroke-linecap="round"/>'
        '<path d="M4.2 17.5a6.2 6.2 0 0 0 2.1 2.5" stroke="#7A77E8" stroke-width="1.8" stroke-linecap="round"/>'
        '</svg>'
    )


def welcome_badge_html(text: str) -> str:
    return (
        f'<div class="dash-hello">'
        f'<span class="welcome-ico-chip">{svg_img(wave_hand_svg(), "welcome-ico")}</span>'
        f'<span>{text}</span>'
        f'</div>'
    )


def svg_img(svg: str, css_class="") -> str:
    return f'<img class="{css_class}" src="data:image/svg+xml;base64,{b64(svg)}">'


def smooth_path(pts):
    d = f"M{pts[0][0]:.2f} {pts[0][1]:.2f}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += (
            f" C{c1[0]:.2f} {c1[1]:.2f} {c2[0]:.2f} {c2[1]:.2f} "
            f"{p2[0]:.2f} {p2[1]:.2f}"
        )
    return d


def sparkline(values, color):
    w, h = 120, 40
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    step = w / (len(values) - 1)
    pts = [(i * step, h - 6 - (v - lo) / span * (h - 14)) for i, v in enumerate(values)]
    d = smooth_path(pts)
    area = d + f" L{w} {h} L0 {h} Z"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{color}" stop-opacity=".25"/>'
        f'<stop offset="1" stop-color="{color}" stop-opacity="0"/>'
        f'</linearGradient></defs>'
        f'<path d="{area}" fill="url(#g)"/>'
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'</svg>'
    )
    return svg_img(svg, "kpi-spark")


def bar_chart_html(values, ranges, tag_text):
    colors = ["teal", "blue", "purple", "blue", "teal"]
    top = 600
    plot_h = 190
    cols = ""
    for i, v in enumerate(values):
        cols += (
            f'<div class="bcol {colors[i]}" style="left:{i * 20}%">'
            f'<div class="bval">{v}</div>'
            f'<div class="bbar" style="height:{v / top * plot_h:.0f}px"></div></div>'
        )
    arrow = svg_img(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 30" fill="none">'
        '<path d="M2 4 C 24 0, 44 8, 54 22" stroke="#E5566F" stroke-width="1.8" stroke-linecap="round"/>'
        '<path d="M47 19 L55 25 L56 15" stroke="#E5566F" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "arrow-img",
    )
    ylabels = "".join(f"<span>{t}</span>" for t in (600, 400, 200, 0))
    xlabels = "".join(
        f'<span style="left:{i * 20 + 10}%"><bdi dir="ltr">{r}</bdi></span>' for i, r in enumerate(ranges)
    )
    return (
        f'<div class="plot-wrap"><div class="y-axis">{ylabels}</div>'
        f'<div class="plot"><div class="tag-red">{icon_img("warning", "#E5566F", 14)} {tag_text}</div>'
        f'{arrow}{cols}</div></div>'
        f'<div class="x-labels">{xlabels}</div>'
    )


def line_chart_html(months):
    values = [22, 29, 43, 38, 52, 63]
    xs = [3 + i * (94 / 5) for i in range(6)]
    ys = [(1 - v / 75) * 100 for v in values]
    pts = list(zip(xs, ys))
    line = smooth_path(pts)
    area = line + f" L{xs[-1]:.2f} 100 L{xs[0]:.2f} 100 Z"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none">'
        '<defs>'
        '<linearGradient id="a" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#6AA6F0" stop-opacity=".28"/>'
        '<stop offset="1" stop-color="#8E7CF0" stop-opacity=".04"/></linearGradient>'
        '<linearGradient id="l" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#4FA3E8"/><stop offset="1" stop-color="#6D5BD0"/></linearGradient>'
        '</defs>'
        f'<path d="{area}" fill="url(#a)"/>'
        f'<path d="{line}" fill="none" stroke="url(#l)" stroke-width="2.4" '
        'vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>'
    )
    dots = "".join(
        f'<div class="pt{" last" if i == len(pts) - 1 else ""}" style="left:{x:.2f}%;top:{y:.2f}%"></div>'
        for i, (x, y) in enumerate(pts)
    )
    ylabels = "".join(f"<span>{t}</span>" for t in ("75k", "50k", "25k", "0"))
    xlabels = "".join(
        f'<span style="left:{xs[i]:.2f}%">{m}</span>' for i, m in enumerate(months)
    )
    return (
        f'<div class="plot-wrap"><div class="y-axis">{ylabels}</div>'
        f'<div class="plot"><img class="plot-svg" src="data:image/svg+xml;base64,{b64(svg)}">{dots}</div></div>'
        f'<div class="x-labels">{xlabels}</div>'
    )


def waves_svg(flip=False):
    paths = ""
    for i in range(24):
        o = i * 5
        paths += (
            f'<path d="M-30 {150 + o} C 100 {80 + o}, 230 {30 + o * 0.5}, 460 {-20 + o * 0.15}" '
            f'fill="none" stroke="url(#w)" stroke-width="0.9" stroke-opacity="{0.55 - i * 0.015:.2f}"/>'
        )
    tr = ' transform="rotate(180 260 130)"' if flip else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 260">'
        '<defs><linearGradient id="w" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#5BC8E8"/><stop offset="1" stop-color="#8A7CF0"/>'
        f'</linearGradient></defs><g{tr}>{paths}</g></svg>'
    )


def md_html(s: str):
    st.markdown(" ".join(s.split()), unsafe_allow_html=True)


def show_finances_view():
    if callable(_external_finances_page):
        _external_finances_page()
        return

    is_ar = get_lang() == "ar"
    dark = st.session_state.get("theme", "light") == "dark"
    card_bg = "#151E32" if dark else "#FFFFFF"
    card_line = "#263449" if dark else "#E6EAF6"
    navy_col = "#F1F5FF" if dark else "#1B2A6B"
    muted_col = "#94A3B8" if dark else "#7C89AB"
    tag_bg = "#231E46" if dark else "#EFEBFF"
    tag_col = "#A799FF" if dark else "#6D5BD0"
    align = "right" if is_ar else "left"

    md_html(
        f"""
        <div style="padding:26px 30px;border-radius:20px;background:{card_bg};border:1px solid {card_line};box-shadow:0 10px 28px rgba(60,75,150,.06);margin-bottom:16px;text-align:{align};">
            <div style="display:inline-flex;align-items:center;gap:6px;padding:5px 14px;border-radius:50px;background:{tag_bg};color:{tag_col};font-size:13px;font-weight:800;margin-bottom:10px;">
                {_at("fin_tag")}
            </div>
            <h1 style="display:flex;align-items:center;gap:12px;font-size:36px;font-weight:900;color:{navy_col};margin:0 0 8px;line-height:1.25;">
                {icon_img("trend", navy_col, 32, "ico", 2.2)}
                <span>{_at("fin_title")}</span>
            </h1>
            <p style="font-size:16px;color:{muted_col};margin:0;line-height:1.7;">
                {_at("fin_sub")}
            </p>
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:16px;text-align:{align};">
            <div style="padding:20px 22px;border-radius:18px;background:{card_bg};border:1px solid {card_line};box-shadow:0 10px 28px rgba(60,75,150,.06);">
                <div style="font-size:15px;font-weight:800;color:{muted_col};margin-bottom:6px;">{_at("fin_k1")}</div>
                <div style="font-size:34px;font-weight:900;color:{navy_col};">6</div>
            </div>
            <div style="padding:20px 22px;border-radius:18px;background:{card_bg};border:1px solid {card_line};box-shadow:0 10px 28px rgba(60,75,150,.06);">
                <div style="font-size:15px;font-weight:800;color:{muted_col};margin-bottom:6px;">{_at("fin_k2")}</div>
                <div style="font-size:34px;font-weight:900;color:#6D5BD0;">43.8k</div>
            </div>
            <div style="padding:20px 22px;border-radius:18px;background:{card_bg};border:1px solid {card_line};box-shadow:0 10px 28px rgba(60,75,150,.06);">
                <div style="font-size:15px;font-weight:800;color:{muted_col};margin-bottom:6px;">{_at("fin_k3")}</div>
                <div style="font-size:34px;font-weight:900;color:#17A97C;">63k</div>
            </div>
        </div>
        """
    )

    with st.container(border=True):
        md_html(
            f"""
            <div class="card-head">
                {icon_img("trend", "#3E5BC0", 26, "ico", 2.2)}
                <div class="card-title">{_at("fin_chart_title")}</div>
            </div>
            {line_chart_html(_at("months"))}
            """
        )

    st.info(_at("fin_tip"))


# ============================================
# تنسيق الواجهة بالـ CSS
# ============================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800;900&display=swap');

:root {
    --navy:#1B2A6B;
    --navy-soft:#34457F;
    --muted:#7C89AB;
    --line:#E6EAF6;
    --purple:#6D5BD0;
    --blue:#4F8EE8;
    --teal:#35C2C1;
    --card:#FFFFFF;
}

.stApp {
    direction: rtl;
    font-family: 'Tajawal', 'Segoe UI', sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent;
}

[data-testid="stToolbar"], .stAppDeployButton {
    visibility: hidden;
}

.block-container {
    max-width: 1280px;
    padding-top: 1rem;
    padding-bottom: 2.5rem;
}

#MainMenu, footer {
    visibility: hidden;
}

button, input, textarea {
    font-family: 'Tajawal', 'Segoe UI', sans-serif !important;
}

img.ico {
    display:inline-block;
    vertical-align:middle;
}

/* إصلاح نص اسم الأيقونة في زر فتح/طي القائمة الجانبية */
[data-testid="stSidebarCollapseButton"] span,
[data-testid="stSidebarExpandButton"] span,
[data-testid="collapsedControl"] span {
    font-size: 0 !important;
    line-height: 0 !important;
    color: transparent !important;
}

[data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
[data-testid="stSidebarExpandButton"] [data-testid="stIconMaterial"],
[data-testid="collapsedControl"] [data-testid="stIconMaterial"] {
    font-family: 'Material Symbols Rounded', 'Material Icons' !important;
    font-size: 20px !important;
    line-height: 1 !important;
    color: var(--navy) !important;
}

/* ---------- SIDEBAR ---------- */

section[data-testid="stSidebar"] {
    direction: rtl;
    background: #FFFFFF;
    border-left: 1px solid var(--line);
    box-shadow: -8px 0 30px rgba(60,70,150,.05);
}

section[data-testid="stSidebar"] div.stButton > button,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] .menu-slogan-bar {
    color: var(--navy) !important;
}

.brand-logo {
    display:block;
    width:80%;
    max-width:215px;
    margin:4px auto 12px;
}

.sidebar-logo {
    width:68px;
    height:68px;
    border-radius:22px;
    margin:10px auto 14px;
    display:flex;
    align-items:center;
    justify-content:center;
    background:linear-gradient(135deg,#D8FAF5,#E4E5FF);
    border:1px solid #D9E6F3;
}

.sidebar-logo-inner {
    width:35px;
    height:35px;
    border:3px solid #35BFC0;
    border-radius:12px 18px 12px 18px;
    transform:rotate(45deg);
}

.menu-slogan-bar {
    margin: 0 6px 16px;
    padding: 9px 14px;
    border-radius: 999px;
    background: linear-gradient(90deg, rgba(79,142,232,.12) 0%, rgba(109,91,208,.14) 100%);
    border: 1px solid #E2DFFF;
    color: var(--purple) !important;
    font-size: 13px;
    font-weight: 900;
    text-align: center;
    letter-spacing: .2px;
}

.side-divider {
    height:1px;
    background:var(--line);
    margin:26px 10px 12px;
}

section[data-testid="stSidebar"] div.stButton > button {
    width:100%;
    min-height:48px;
    border-radius:13px !important;
    margin-top:3px;
    padding:0 16px;
    justify-content:flex-start;
    color:var(--navy-soft) !important;
    background:transparent !important;
    border:1px solid transparent !important;
    box-shadow:none !important;
    transition:.2s !important;
}

section[data-testid="stSidebar"] div.stButton > button > div {
    width:auto;
    justify-content:flex-start;
}

section[data-testid="stSidebar"] div.stButton > button p {
    text-align:right;
    font-size:16px !important;
    font-weight:700 !important;
}

section[data-testid="stSidebar"] div.stButton > button:hover {
    transform:none;
    background:#F3F1FF !important;
}

section[data-testid="stSidebar"] .st-key-logout div.stButton > button,
section[data-testid="stSidebar"] .st-key-logout div.stButton > button * {
    color:var(--purple) !important;
}

/* ---------- TOP BAR ---------- */

.dash-title-row {
    display:flex;
    align-items:center;
    gap:14px;
    margin-top:2px;
}

.dash-title {
    font-size:48px;
    font-weight:900;
    line-height:1.25;
    color:var(--navy);
}

.dash-sub {
    color:var(--muted);
    font-size:18px;
    margin:4px 0 18px;
}

.dash-hello {
    display:inline-flex;
    align-items:center;
    gap:10px;
    font-size:21px;
    font-weight:900;
    color:var(--navy);
    white-space:nowrap;
}

.welcome-ico-chip {
    width:38px;
    height:38px;
    border-radius:50%;
    display:inline-flex;
    align-items:center;
    justify-content:center;
    background:linear-gradient(135deg,#FFFFFF 0%,#EEF2FF 100%);
    border:1px solid #DCE3F8;
    box-shadow:0 4px 12px rgba(70,85,160,.10);
}

.welcome-ico {
    width:22px;
    height:22px;
    display:block;
}

.st-key-home_system_search div[data-testid="stTextInput"] input {
    height:50px !important;
    border-radius:50px !important;
    background:rgba(255,255,255,.96) !important;
    border:1px solid var(--line) !important;
    box-shadow:0 6px 18px rgba(70,80,160,.06) !important;
    padding:0 20px !important;
    color:var(--navy) !important;
    font-size:15px !important;
    font-weight:700 !important;
}

.st-key-home_system_search div[data-testid="stTextInput"] input::placeholder {
    color:var(--muted) !important;
    font-weight:600 !important;
}

.date-pill {
    height:50px;
    display:flex;
    align-items:center;
    justify-content:center;
    gap:10px;
    padding:0 20px;
    border-radius:50px;
    font-size:15px;
    font-weight:800;
    color:var(--navy);
    background:rgba(255,255,255,.95);
    border:1px solid var(--line);
    box-shadow:0 6px 18px rgba(70,80,160,.06);
    white-space:nowrap;
}

.search-results-box {
    margin:10px 0 18px;
    padding:14px 18px;
    border-radius:18px;
    background:rgba(255,255,255,.97);
    border:1px solid var(--line);
    box-shadow:0 10px 26px rgba(60,75,150,.07);
}

.search-results-head {
    font-size:14.5px;
    font-weight:900;
    color:var(--navy);
    margin-bottom:10px;
}

.search-res-title {
    font-size:15px;
    font-weight:800;
    color:var(--navy);
}

/* ---------- KPI ---------- */

.kpi-grid {
    display:grid;
    grid-template-columns:repeat(4,1fr);
    gap:16px;
    margin-bottom:6px;
}

.kpi {
    padding:18px 20px 12px;
    border-radius:18px;
    background:var(--card);
    border:1px solid var(--line);
    box-shadow:0 10px 28px rgba(60,75,150,.06);
}

.kpi-top {
    display:flex;
    align-items:flex-start;
    justify-content:space-between;
}

.kpi-label {
    font-size:17px;
    font-weight:800;
    color:var(--navy-soft);
    margin-top:2px;
}

.kpi-value {
    font-size:42px;
    font-weight:900;
    color:var(--navy);
    line-height:1.15;
    margin-top:-6px;
}

.kpi-foot {
    display:flex;
    align-items:center;
    justify-content:space-between;
    direction:ltr;
    margin-top:2px;
}

.kpi-delta {
    font-size:14px;
    font-weight:800;
    color:#17A97C;
}

.kpi-spark {
    width:130px;
    height:36px;
}

/* ---------- CARDS ---------- */

div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius:18px !important;
    border:1px solid var(--line) !important;
    background:rgba(255,255,255,.96);
    box-shadow:0 10px 28px rgba(60,75,150,.06);
}

.card-head {
    display:flex;
    align-items:center;
    gap:10px;
    margin-bottom:14px;
}

.card-title {
    font-size:19px;
    font-weight:900;
    color:var(--navy);
}

/* ---------- CHARTS ---------- */

.plot-wrap {
    display:flex;
    direction:ltr;
    gap:8px;
}

.y-axis {
    width:34px;
    height:190px;
    display:flex;
    flex-direction:column;
    justify-content:space-between;
    text-align:right;
    font-size:13px;
    color:var(--navy-soft);
    transform:translateY(-8px);
    padding-bottom:0;
}

.plot {
    position:relative;
    flex:1;
    height:190px;
    border-left:1px solid #D9DFEF;
    border-bottom:1px solid #D9DFEF;
    background-image:linear-gradient(#E9EDF8 1px, transparent 1px);
    background-size:100% 33.3333%;
    background-repeat:repeat-y;
}

.plot-svg {
    position:absolute;
    inset:0;
    width:100%;
    height:100%;
}

.pt {
    position:absolute;
    width:11px;
    height:11px;
    margin:-5.5px 0 0 -5.5px;
    border-radius:50%;
    background:#4F9BE8;
    border:2px solid #fff;
    box-shadow:0 1px 4px rgba(60,90,170,.35);
}

.pt.last {
    background:#7C5CE6;
    width:13px;
    height:13px;
    margin:-6.5px 0 0 -6.5px;
}

.x-labels {
    position:relative;
    direction:ltr;
    height:26px;
    margin-left:42px;
    margin-top:8px;
}

.x-labels span {
    position:absolute;
    transform:translateX(-50%);
    font-size:13px;
    color:var(--navy-soft);
    white-space:nowrap;
}

.bcol {
    position:absolute;
    bottom:0;
    height:100%;
    width:20%;
    display:flex;
    flex-direction:column;
    justify-content:flex-end;
    align-items:center;
}

.bval {
    font-size:14px;
    font-weight:800;
    color:var(--navy-soft);
    margin-bottom:4px;
}

.bbar {
    width:62%;
    border-radius:3px 3px 0 0;
    transform-origin:bottom;
    animation:growBar .8s ease both;
}

.bcol.teal .bbar   {background:linear-gradient(180deg,#43CDD0,#35BFC4);}
.bcol.blue .bbar   {background:linear-gradient(180deg,#639DEE,#4F8EE8);}
.bcol.purple .bbar {
    background:linear-gradient(180deg,#9A7DF0,#7C5CE6);
    box-shadow:0 0 22px rgba(240,80,110,.28);
}

.bcol.purple .bval {
    background:#FDE9EE;
    padding:1px 12px;
    border-radius:10px;
    color:var(--navy);
}

.tag-red {
    position:absolute;
    left:2%;
    top:-4px;
    z-index:2;
    display:flex;
    align-items:center;
    gap:6px;
    padding:6px 12px;
    border-radius:12px;
    background:#FDE4EA;
    color:#E04565;
    font-size:13px;
    font-weight:800;
    direction:rtl;
}

.arrow-img {
    position:absolute;
    left:36%;
    top:12px;
    width:50px;
    z-index:2;
}

@keyframes growBar {
    from {transform:scaleY(0);opacity:0;}
    to {transform:scaleY(1);opacity:1;}
}

/* ---------- BUTTONS ---------- */

div.stButton > button {
    min-height:48px;
    border:none !important;
    border-radius:14px !important;
    color:white !important;
    font-size:15px !important;
    font-weight:800 !important;
    background:linear-gradient(90deg,#4F8EE8 0%,#6D5BD0 100%) !important;
    box-shadow:0 9px 22px rgba(95,100,220,.22) !important;
    transition:.2s !important;
}

div.stButton > button:hover {
    transform:translateY(-2px);
    box-shadow:0 14px 28px rgba(95,100,220,.32) !important;
}

.st-key-home_start_grades div.stButton > button,
.st-key-home_start_finances div.stButton > button {
    background:#F1EEFF !important;
    color:var(--purple) !important;
    box-shadow:none !important;
    border:1px solid #E1DCFF !important;
    margin-top:10px;
}

.st-key-home_start_grades div.stButton > button *,
.st-key-home_start_finances div.stButton > button * {
    color:var(--purple) !important;
}

/* ---------- ACTIVITY TABLE ---------- */

.activity-card {
    margin-top:6px;
    padding:18px 20px 10px;
    border-radius:18px;
    background:var(--card);
    border:1px solid var(--line);
    box-shadow:0 10px 28px rgba(60,75,150,.06);
}

.activity-head {
    display:flex;
    align-items:center;
    justify-content:space-between;
    margin-bottom:12px;
}

.activity-title {
    display:flex;
    align-items:center;
    gap:10px;
    font-size:19px;
    font-weight:900;
    color:var(--navy);
}

.view-all {
    display:flex;
    align-items:center;
    gap:6px;
    color:var(--purple);
    font-size:15px;
    font-weight:800;
}

.activity-table {
    width:100%;
    border-collapse:collapse;
    font-size:15px;
}

.activity-table th {
    text-align:right;
    padding:12px 16px;
    color:var(--navy);
    font-weight:900;
    background:#F3F5FC;
    border-top:1px solid var(--line);
    border-bottom:1px solid var(--line);
}

.activity-table td {
    padding:12px 16px;
    color:var(--navy-soft);
    border-bottom:1px solid #EEF1FA;
}

.activity-table tr:last-child td {border-bottom:none;}

.activity-empty {
    padding:18px 12px;
    text-align:center;
    color:var(--muted);
    font-size:15px;
    font-weight:700;
}

.pill {
    display:inline-flex;
    align-items:center;
    gap:6px;
    padding:5px 16px;
    border-radius:50px;
    font-size:13px;
    font-weight:800;
}

.pill.grades  {background:#E4EEFF;color:#4F7FD8;}
.pill.finance {background:#DDF8F1;color:#1E9C86;}
.pill.report  {background:#EBE6FF;color:#6D5BD0;}
.pill.done    {background:#E4F8EE;color:#1E9C6B;}
.pill.wait    {background:#EEF1FA;color:#6C7BA3;}
.pill.action  {background:#EFEBFF;color:#6D5BD0;}

.st-key-home_view_all_activities div.stButton > button {
    min-height:36px !important;
    padding:0 14px !important;
    border-radius:50px !important;
    background:#EFEAFF !important;
    color:#6D5BD0 !important;
    border:1px solid #DFD8FF !important;
    box-shadow:none !important;
    font-size:13.5px !important;
}

.st-key-home_view_all_activities div.stButton > button * {
    color:#6D5BD0 !important;
}

div[class*="st-key-home_act_detail_"] div.stButton > button {
    min-height:34px !important;
    padding:0 14px !important;
    border-radius:50px !important;
    background:#EFEAFF !important;
    color:#6D5BD0 !important;
    border:1px solid #DFD8FF !important;
    box-shadow:none !important;
    font-size:12.5px !important;
}

div[class*="st-key-home_act_detail_"] div.stButton > button * {
    color:#6D5BD0 !important;
}

/* ---------- LOGIN ---------- */

.login-wrap {
    max-width:520px;
    margin:40px auto 0;
}

.login-card {
    padding:30px 34px 26px;
    border-radius:26px;
    background:rgba(255,255,255,.96);
    border:1px solid var(--line);
    box-shadow:0 20px 55px rgba(70,85,160,.12);
    text-align:center;
}

.login-card .brand-logo {
    width:62%;
    max-width:270px;
    margin:0 auto 10px;
}

.login-title {
    font-size:30px;
    font-weight:900;
    color:var(--navy);
    margin-bottom:7px;
}

.login-sub {
    color:var(--muted);
    font-size:14px;
    margin-bottom:10px;
}

@media (max-width: 900px) {
    .kpi-grid {grid-template-columns:repeat(2,1fr);}
    .dash-title {font-size:34px;}
}

</style>
""", unsafe_allow_html=True)


# خلفية الموجات + أيقونات القائمة الجانبية
_NAV_ICONS = {
    "nav_home": "home",
    "nav_grades": "bars",
    "nav_finances": "trend",
    "nav_files": "folder",
    "nav_camera": "camera",
    "nav_settings": "gear",
    "nav_user": "user",
    "logout": "logout",
}

_nav_icon_css = "".join(
    'section[data-testid="stSidebar"] .st-key-%s div.stButton > button::before{'
    'content:"";display:inline-block;width:23px;height:23px;flex:none;margin-left:13px;'
    'background-color:currentColor;'
    '-webkit-mask:url("data:image/svg+xml;base64,%s") center/contain no-repeat;'
    'mask:url("data:image/svg+xml;base64,%s") center/contain no-repeat;}'
    % (k, b64(svg_icon(v, "#000", 24, 2)), b64(svg_icon(v, "#000", 24, 2)))
    for k, v in _NAV_ICONS.items()
)

_is_dark_theme = st.session_state.get("theme", "light") == "dark"
_app_bg_rule = (
    ".stApp{background:"
    f'url("data:image/svg+xml;base64,{b64(waves_svg())}") left top / 560px auto no-repeat,'
    f'url("data:image/svg+xml;base64,{b64(waves_svg(True))}") right bottom / 560px auto no-repeat,'
    "radial-gradient(circle at 10% 10%, rgba(59,130,246,.16), transparent 26%),"
    "radial-gradient(circle at 90% 15%, rgba(139,92,246,.16), transparent 26%),"
    "linear-gradient(135deg,#0B1120 0%,#0F172A 55%,#162036 100%) !important;"
    "background-attachment:fixed;}"
    if _is_dark_theme
    else (
        ".stApp{background:"
        f'url("data:image/svg+xml;base64,{b64(waves_svg())}") left top / 560px auto no-repeat,'
        f'url("data:image/svg+xml;base64,{b64(waves_svg(True))}") right bottom / 560px auto no-repeat,'
        "radial-gradient(circle at 0% 0%, rgba(120,170,255,.20), transparent 26%),"
        "radial-gradient(circle at 100% 100%, rgba(150,130,255,.16), transparent 28%),"
        "linear-gradient(135deg,#FBFBFF 0%,#F6F7FF 55%,#F9F8FF 100%);"
        "background-attachment:fixed;}"
    )
)

_home_mode_css = (
    """
    section[data-testid="stSidebar"] .menu-slogan-bar {
        background: linear-gradient(90deg, rgba(79,142,232,.22) 0%, rgba(139,124,246,.24) 100%) !important;
        border-color: #3B356B !important;
        color: #C4B8FF !important;
    }
    section[data-testid="stSidebar"] div.stButton > button:hover {
        background: #1E2942 !important;
    }
    .welcome-ico-chip {
        background: linear-gradient(135deg,#1C2740 0%,#262347 100%) !important;
        border-color: #334566 !important;
    }
    .st-key-home_system_search div[data-testid="stTextInput"] input {
        background: #172033 !important;
        color: #F1F5FF !important;
        border-color: #2B3A55 !important;
    }
    .st-key-home_system_search div[data-testid="stTextInput"] input::placeholder {
        color: #94A3B8 !important;
    }
    .st-key-home_start_grades div.stButton > button,
    .st-key-home_start_finances div.stButton > button {
        background: #231E46 !important;
        color: #C4B8FF !important;
        border: 1px solid #3B346E !important;
    }
    .st-key-home_start_grades div.stButton > button *,
    .st-key-home_start_finances div.stButton > button * {
        color: #C4B8FF !important;
    }
    .st-key-home_view_all_activities div.stButton > button,
    div[class*="st-key-home_act_detail_"] div.stButton > button {
        background: #26214A !important;
        color: #C9BDFF !important;
        border: 1px solid #3E3675 !important;
    }
    .st-key-home_view_all_activities div.stButton > button *,
    div[class*="st-key-home_act_detail_"] div.stButton > button * {
        color: #C9BDFF !important;
    }
    .bcol.purple .bval {
        background: rgba(224,69,101,.18) !important;
        color: #F8FAFC !important;
    }
    .tag-red {
        background: rgba(224,69,101,.18) !important;
        color: #FF8AA2 !important;
    }
    """
    if _is_dark_theme
    else ""
)

st.markdown(
    "<style>"
    + _app_bg_rule
    + _nav_icon_css
    + _home_mode_css
    + "</style>",
    unsafe_allow_html=True
)


# تمييز الصفحة الحالية في القائمة الجانبية
_NAV_KEYS = {
    "home": "nav_home",
    "grades": "nav_grades",
    "finances": "nav_finances",
    "files": "nav_files",
    "storage": "nav_files",
    "camera": "nav_camera",
    "settings": "nav_settings",
}

_active_nav = _NAV_KEYS.get(st.session_state.page)

if _active_nav:
    _active_bg = (
        "linear-gradient(90deg,#252248,#1E2D4A) !important"
        if _is_dark_theme
        else "linear-gradient(90deg,#EFEDFF,#E6EEFF) !important"
    )
    _active_border = "#433D7A !important" if _is_dark_theme else "#D9D4FF !important"
    _active_color = "#C4B8FF !important" if _is_dark_theme else "#5B4BD6 !important"
    st.markdown(
        f"""
        <style>
        section[data-testid="stSidebar"] .st-key-{_active_nav} div.stButton > button {{
            background:{_active_bg};
            border:1px solid {_active_border};
            color:{_active_color};
        }}
        section[data-testid="stSidebar"] .st-key-{_active_nav} div.stButton > button * {{
            color:{_active_color};
            font-weight:900 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True
    )


# ============================================
# تطبيق الإعدادات
# ============================================

apply_app_settings()
st.markdown("""
<style>
/* زر فتح القائمة */
html body .stApp [data-testid="stHeader"],
html body .stApp [data-testid="stToolbar"] {
    visibility: visible !important;
}
html body .stApp [data-testid="stExpandSidebarButton"],
html body .stApp [data-testid="collapsedControl"] {
    display: flex !important;
    visibility: visible !important;
    align-items: center !important;
    justify-content: center !important;
    position: fixed !important;
    top: 12px !important;
    right: 12px !important;
    left: auto !important;
    width: 42px !important;
    height: 42px !important;
    overflow: hidden !important;
    z-index: 999999 !important;
    background: #6D5BD0 !important;
    border-radius: 12px !important;
}
html body .stApp [data-testid="stExpandSidebarButton"] *,
html body .stApp [data-testid="collapsedControl"] * {
    display: none !important;
}
html body .stApp [data-testid="stExpandSidebarButton"]::after,
html body .stApp [data-testid="collapsedControl"]::after {
    content: "❮";
    color: white;
    font-size: 20px;
    font-weight: bold;
}
/* إخفاء القائمة المقفلة تماماً */
html body .stApp section[data-testid="stSidebar"][aria-expanded="false"],
html body .stApp section[data-testid="stSidebar"][aria-expanded="false"] * {
    visibility: hidden !important;
    border: none !important;
    box-shadow: none !important;
}
html body .stApp section[data-testid="stSidebar"][aria-expanded="false"] {
    width: 0 !important;
    min-width: 0 !important;
    max-width: 0 !important;
    overflow: hidden !important;
    background: transparent !important;
}
</style>
""", unsafe_allow_html=True)


# ============================================
# تسجيل الدخول وإنشاء الحساب
# ============================================

if not st.session_state.logged_in:

    st.markdown(
        '<style>section[data-testid="stSidebar"] {display:none;}</style>',
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="login-wrap"><div class="login-card">{logo_html()}<div class="login-title">{t("login")}</div><div class="login-sub">{t("login_sub")}</div></div></div>',
        unsafe_allow_html=True
    )

    account_mode = st.radio(
        _at("account_label"),
        [_at("mode_login"), _at("mode_register")],
        horizontal=True,
        key="account_mode"
    )

    registering = account_mode == _at("mode_register")

    with st.form("account_form"):

        login_name = st.text_input(
            t("username"),
            placeholder=t("username_ph")
        )

        login_password = st.text_input(
            t("password"),
            type="password",
            placeholder=t("password_ph")
        )

        if registering:
            confirm_password = st.text_input(
                _at("confirm_password"),
                type="password"
            )

        submitted = st.form_submit_button(
            _at("create_account_btn") if registering else t("enter"),
            use_container_width=True
        )

    if submitted:

        if not login_name.strip() or not login_password:
            st.warning(t("login_warn"))

        elif registering:

            if login_password != confirm_password:
                st.error(_at("pw_mismatch"))

            else:
                ok, message = create_user(
                    login_name,
                    login_password
                )

                if ok:
                    st.success(_at("account_created"))
                else:
                    st.error(message)

        else:

            user = authenticate_user(
                login_name,
                login_password
            )

            if user:

                token = create_login_session(user["id"])

                cookies["login_token"] = token
                cookies.save()
                st.session_state["login_just_saved"] = True

                st.session_state.username = user["username"]
                st.session_state.user_id = user["id"]
                st.session_state.logged_in = True
                st.session_state.page = "home"

                st.success(_at("login_success"))

            else:
                st.error(_at("invalid_creds"))

    st.stop()


# ============================================
# القائمة الجانبية
# ============================================

with st.sidebar:

    st.markdown(
        logo_html(),
        unsafe_allow_html=True
    )

    st.markdown(
        f'<div class="menu-slogan-bar">{_at("banner_slogan")}</div>',
        unsafe_allow_html=True
    )

    if st.button(
        _at("nav_home"),
        use_container_width=True,
        key="nav_home"
    ):
        go_to("home")

    if st.button(
        _at("nav_grades"),
        use_container_width=True,
        key="nav_grades"
    ):
        go_to("grades")

    if st.button(
        _at("nav_finances"),
        use_container_width=True,
        key="nav_finances"
    ):
        go_to("finances")

    if st.button(
        _at("nav_files"),
        use_container_width=True,
        key="nav_files"
    ):
        go_to("files")

    if st.button(
        _at("nav_camera"),
        use_container_width=True,
        key="nav_camera"
    ):
        go_to("camera")

    if st.button(
        _at("nav_settings"),
        use_container_width=True,
        key="nav_settings"
    ):
        go_to("settings")

    st.markdown(
        '<div class="side-divider"></div>',
        unsafe_allow_html=True
    )

    active_username = get_active_username()

    if st.button(
        active_username,
        use_container_width=True,
        key="nav_user"
    ):
        go_to("home")

    if st.button(
        t("logout"),
        use_container_width=True,
        key="logout"
    ):

        current_token = cookies.get("login_token")

        if current_token:
            revoke_login_session(current_token)

        cookies["login_token"] = ""
        cookies.save()

        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.user_id = None
        st.session_state.page = "login"

        st.rerun()


# ============================================
# صفحة تحليل الدرجات
# ============================================

if st.session_state.page == "grades":

    if st.button(
        t("back"),
        key="back_grades"
    ):
        go_to("home")

    show_grades_page()

    st.stop()


# ============================================
# صفحة التحليل المالي
# ============================================

if st.session_state.page == "finances":

    if st.button(
        t("back"),
        key="back_finances"
    ):
        go_to("home")

    show_finances_view()

    st.stop()


# ============================================
# صفحة الإعدادات
# ============================================

if st.session_state.page == "settings":

    if st.button(
        t("back"),
        key="back_settings"
    ):
        go_to("home")

    show_settings_page()

    st.stop()


# ============================================
# صفحة الملفات والتخزين
# ============================================

if st.session_state.page in ("files", "storage"):

    if st.button(
        t("back"),
        key="back_files"
    ):
        go_to("home")

    show_files_page()

    st.stop()


# ============================================
# صفحة الراصد الذكي والرصد الإلكتروني
# ============================================

if st.session_state.page == "camera":

    if st.button(
        t("back"),
        key="back_camera"
    ):
        go_to("home")

    show_electronic_grading_page()

    st.stop()


# ============================================
# الصفحة الرئيسية (لوحة التحكم)
# ============================================

_AR_MONTHS = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]
_now = datetime.now()
_date_text = (
    f"{_now.day} {_AR_MONTHS[_now.month - 1]}"
    if get_lang() == "ar"
    else _now.strftime("%d %b")
)

# 1) عنوان لوحة التحكم في الأعلى
md_html(
    f"""
    <div class="dash-title-row">
        {icon_img("bars", "#3E5BC0", 46, "ico", 2.2)}
        <span class="dash-title">{t("dash_title")}</span>
    </div>
    <div class="dash-sub">{t("dash_sub")}</div>
    """
)

# 2) شريط الترحيب، البحث الفعلي، والتاريخ
top_col_welcome, top_col_search, top_col_date = st.columns(
    [2.0, 5.2, 1.5], vertical_alignment="center"
)

with top_col_welcome:
    md_html(welcome_badge_html(t("welcome_back")))

with top_col_search:
    home_search_query = st.text_input(
        t("search_ph"),
        placeholder=t("search_ph"),
        label_visibility="collapsed",
        key="home_system_search",
    )

with top_col_date:
    md_html(
        f'<div class="date-pill">{icon_img("calendar", "#4A5B93", 20)}<span>{_date_text}</span></div>'
    )

# نتائج البحث الفعلي عند الكتابة في شريط البحث
if home_search_query and home_search_query.strip():
    matched_items = search_system_items(home_search_query)
    with st.container(border=True):
        res_heading = (
            f"نتائج البحث عن «{home_search_query.strip()}» ({len(matched_items)})"
            if get_lang() == "ar"
            else f'Search results for "{home_search_query.strip()}" ({len(matched_items)})'
        )
        md_html(f'<div class="search-results-head">{res_heading}</div>')
        if not matched_items:
            empty_msg = (
                "لم يتم العثور على أقسام أو ملفات مطابقة لهذا البحث."
                if get_lang() == "ar"
                else "No matching sections or files found."
            )
            st.caption(empty_msg)
        else:
            for idx, item in enumerate(matched_items):
                r_c1, r_c2, r_c3 = st.columns([3.5, 1.5, 1.4], vertical_alignment="center")
                with r_c1:
                    md_html(f'<span class="search-res-title">{item["title"]}</span>')
                with r_c2:
                    md_html(f'<span class="pill grades">{item["badge"]}</span>')
                with r_c3:
                    if st.button(
                        item["action_label"],
                        key=f"home_search_go_{idx}_{item['target']}",
                        use_container_width=True,
                    ):
                        if "folder_path" in item:
                            st.session_state["mirqam_files_current_path"] = item["folder_path"]
                        go_to(item["target"])


# ============================================
# بطاقات المؤشرات (أرقام تجريبية ثابتة)
# ============================================

md_html(
    f"""
    <div class="kpi-grid">
        <div class="kpi">
            <div class="kpi-top">
                <div class="kpi-label">{t("kpi_students")}</div>
                {icon_img("users", "#2BB5BE", 44, "ico", 1.8)}
            </div>
            <div class="kpi-value">1,248</div>
            <div class="kpi-foot">
                <span class="kpi-delta">↑ +2.3%</span>
                {sparkline([4, 6, 5, 8, 7, 10, 12], "#35C2C1")}
            </div>
        </div>
        <div class="kpi">
            <div class="kpi-top">
                <div class="kpi-label">{t("kpi_ops")}</div>
                {icon_img("bars", "#4F7FD8", 44, "ico", 1.8)}
            </div>
            <div class="kpi-value">86</div>
            <div class="kpi-foot">
                <span class="kpi-delta">↑ +8.1%</span>
                {sparkline([3, 5, 4, 7, 6, 9, 11], "#4F8EE8")}
            </div>
        </div>
        <div class="kpi">
            <div class="kpi-top">
                <div class="kpi-label">{t("outliers")}</div>
                {icon_img("warning", "#7C5CE6", 44, "ico", 1.8)}
            </div>
            <div class="kpi-value">24</div>
            <div class="kpi-foot">
                <span class="kpi-delta">↓ -12.5%</span>
                {sparkline([9, 8, 10, 7, 8, 6, 6], "#7C5CE6")}
            </div>
        </div>
        <div class="kpi">
            <div class="kpi-top">
                <div class="kpi-label">{t("accuracy")}</div>
                {icon_img("target", "#2BB5BE", 44, "ico", 1.8)}
            </div>
            <div class="kpi-value">98.4%</div>
            <div class="kpi-foot">
                <span class="kpi-delta">↗ +0.2%</span>
                {sparkline([5, 6, 6, 7, 7, 8, 9], "#35C2C1")}
            </div>
        </div>
    </div>
    """
)


# ============================================
# بطاقات التحليل الرئيسية
# ============================================

st.write("")

grades_col, finance_col = st.columns(2, gap="medium")


with grades_col:

    with st.container(border=True):

        md_html(
            f"""
            <div class="card-head">
                {icon_img("bars", "#3E5BC0", 26, "ico", 2.2)}
                <div class="card-title">{t("grade_dist")}</div>
            </div>
            {bar_chart_html([180, 320, 520, 280, 210], _at("ranges"), t("possible_outlier"))}
            """
        )

        if st.button(
            t("start_grades"),
            use_container_width=True,
            key="home_start_grades"
        ):
            go_to("grades")


with finance_col:

    with st.container(border=True):

        md_html(
            f"""
            <div class="card-head">
                {icon_img("trend", "#3E5BC0", 26, "ico", 2.2)}
                <div class="card-title">{t("finance_trend")}</div>
            </div>
            {line_chart_html(_at("months"))}
            """
        )

        if st.button(
            _at("start_finances"),
            use_container_width=True,
            key="home_start_finances"
        ):
            go_to("finances")


# ============================================
# آخر الأنشطة (أزرار فعلية تعمل مباشرة)
# ============================================

st.write("")

recent_items = get_real_recent_activities(limit=5)

with st.container(border=True):
    head_l, head_r = st.columns([4.5, 1.3], vertical_alignment="center")
    with head_l:
        md_html(
            f'<div class="activity-title">{icon_img("history", "#4A5B93", 26)} {t("recent")}</div>'
        )
    with head_r:
        if st.button(t("view_all"), key="home_view_all_activities", use_container_width=True):
            st.session_state.selected_activity_idx = None
            go_to("files")

    if not recent_items:
        md_html(f'<div class="activity-empty">{_at("no_recent")}</div>')
    else:
        col_widths = [3.0, 1.1, 1.5, 1.1, 1.4]
        h_cols = st.columns(col_widths)
        for col, h_label in zip(
            h_cols,
            [
                _at("col_file"),
                _at("col_type"),
                _at("col_date"),
                _at("col_status"),
                _at("col_action"),
            ],
        ):
            with col:
                md_html(
                    f'<div style="padding:10px 12px;border-radius:10px;'
                    f'background:{"#1D2942" if _is_dark_theme else "#F3F5FC"};'
                    f'color:{"#F8FAFC" if _is_dark_theme else "#1B2A6B"};'
                    f'font-weight:900;font-size:14px;">{h_label}</div>'
                )

        for idx, item in enumerate(recent_items):
            r_cols = st.columns(col_widths, vertical_alignment="center")
            with r_cols[0]:
                md_html(f'<bdi style="font-weight:700;">{item["name"]}</bdi>')
            with r_cols[1]:
                md_html(f'<span class="pill {item["pill_cls"]}">{item["type"]}</span>')
            with r_cols[2]:
                md_html(f'<bdi dir="ltr" style="font-size:13.5px;">{item["date"]}</bdi>')
            with r_cols[3]:
                md_html(
                    f'<span class="pill {item["status_cls"]}">'
                    f'{icon_img("check", "#1E9C6B", 16)} {item["status"]}</span>'
                )
            with r_cols[4]:
                is_selected = st.session_state.selected_activity_idx == idx
                btn_lbl = _at("detail_close") if is_selected else _at("view_details")
                if st.button(
                    btn_lbl,
                    key=f"home_act_detail_{idx}",
                    use_container_width=True,
                ):
                    st.session_state.selected_activity_idx = None if is_selected else idx
                    st.rerun()

        if (
            st.session_state.selected_activity_idx is not None
            and 0 <= st.session_state.selected_activity_idx < len(recent_items)
        ):
            sel = recent_items[st.session_state.selected_activity_idx]
            st.divider()
            md_html(
                f'<div style="font-size:16px;font-weight:900;margin-bottom:8px;">'
                f'{_at("detail_title")}: <bdi>{sel["name"]}</bdi></div>'
            )
            info_c1, info_c2, info_c3 = st.columns(3)
            info_c1.caption(f'{_at("col_type")}: {sel["type"]}')
            info_c2.caption(f'{_at("detail_size")}: {sel["size_str"]}')
            info_c3.caption(f'{_at("col_date")}: {sel["date"]}')
            st.caption(f'{_at("detail_path")}: {sel["full_path"]}')

            act_b1, act_b2 = st.columns([1.4, 1.4])
            with act_b1:
                if st.button(
                    _at("detail_open_files"),
                    key="home_detail_open_files_btn",
                    use_container_width=True,
                ):
                    if sel.get("folder_rel"):
                        st.session_state["mirqam_files_current_path"] = sel["folder_rel"]
                    go_to("files")
            with act_b2:
                if st.button(
                    _at("detail_open_grades"),
                    key="home_detail_open_grades_btn",
                    use_container_width=True,
                ):
                    go_to("grades")


# ============================================
# نهاية التطبيق
# ============================================