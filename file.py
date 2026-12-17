import base64
from datetime import datetime
import io
from pathlib import Path
import re
import shutil
import zipfile

import pandas as pd
import streamlit as st

try:
  from i18n import get_lang, t
except Exception:

  def get_lang() -> str:
    lang = (
        st.session_state.get("language", "ar")
        if hasattr(st, "session_state")
        else "ar"
    )
    return "en" if lang == "en" else "ar"

  _FALLBACK_AR = {
      "files_title": "الملفات والبيانات",
      "files_sub": (
          "حفظ، تنظيم، استعراض، ومتابعة سعة التخزين لجميع ملفات ومجلدات المنصة"
      ),
      "storage_status": "سعة التخزين",
      "storage_desc": "المساحة المستخدمة من السعة المخصصة",
      "storage_usage": "{used:.3f} GB مستخدمة من 10 GB",
      "new_folder": "مجلد جديد",
      "new_folder_desc": "إنشاء مجلد داخل المسار الحالي",
      "create_folder_btn": "إنشاء مجلد",
      "new_folder_label": "اسم المجلد الجديد",
      "confirm_create": "تأكيد الإنشاء",
      "upload_file": "رفع ملف جديد",
      "upload_desc": "إضافة ملف إلى المجلد النشط حالياً",
      "choose_file": "اختر ملف",
      "upload_confirm": "رفع الملف وتأكيد",
      "current_path": "المسار الحالي:",
      "root_path": "الرئيسية",
      "go_back": "رجوع للخلف",
      "search_label": "بحث",
      "search_files_ph": "ابحث عن ملف أو مجلد في هذا المسار...",
      "folder_type": "مجلد",
      "file_type": "ملف",
      "my_files": "ملفاتي ومجلداتي",
      "my_files_desc": "استعراض الملفات والمجلدات، التحميل، إعادة التسمية، والحذف",
      "col_name": "اسم العنصر",
      "col_type": "النوع",
      "col_date": "تاريخ التعديل",
      "col_size": "الحجم",
      "col_actions": "الإجراءات",
      "empty_dir": (
          "هذا المجلد فارغ. استخدم خيارات الرفع أو الإنشاء بالأعلى لإضافة"
          " محتوى!"
      ),
      "save": "حفظ",
  }

  _FALLBACK_EN = {
      "files_title": "Files & Data",
      "files_sub": (
          "Save, organize, browse, and monitor storage capacity for platform"
          " files and folders"
      ),
      "storage_status": "Storage Capacity",
      "storage_desc": "Used space out of allocated capacity",
      "storage_usage": "{used:.3f} GB of 10 GB",
      "new_folder": "New Folder",
      "new_folder_desc": "Create a folder inside the current path",
      "create_folder_btn": "Create Folder",
      "new_folder_label": "New folder name",
      "confirm_create": "Confirm Create",
      "upload_file": "Upload New File",
      "upload_desc": "Add a file to the active folder",
      "choose_file": "Choose file",
      "upload_confirm": "Upload & Confirm",
      "current_path": "Current Path:",
      "root_path": "Home",
      "go_back": "Go Back",
      "search_label": "Search",
      "search_files_ph": "Search for a file or folder in this path...",
      "folder_type": "Folder",
      "file_type": "File",
      "my_files": "My Files & Folders",
      "my_files_desc": "Browse files and folders, download, rename, and delete",
      "col_name": "Item Name",
      "col_type": "Type",
      "col_date": "Modified Date",
      "col_size": "Size",
      "col_actions": "Actions",
      "empty_dir": (
          "This folder is empty. Use the upload or create options above to add"
          " items!"
      ),
      "save": "Save",
  }

  def t(key: str, **kwargs) -> str:
    table = _FALLBACK_EN if get_lang() == "en" else _FALLBACK_AR
    val = table.get(key, key)
    return val.format(**kwargs) if kwargs else val


BASE_STORAGE_DIR = Path(__file__).resolve().parent / "user_files"


def _ft(key: str, **kwargs) -> str:
  lang = get_lang()
  extra = {
      "ar": {
          "default_item": "عنصر",
          "default_file": "ملف_مصدر.xlsx",
          "default_folder": "مجلد_جديد",
          "uploaded_fallback": "ملف_مرفوع",
          "tag": "MetricA • إدارة البيانات والتخزين",
          "storage_heading": "سعة التخزين",
          "storage_used_fmt": "{used_str} مستخدمة من 10 GB",
          "folder_created": "تم إنشاء المجلد '{name}' بنجاح!",
          "enter_folder_name": "الرجاء إدخال اسم المجلد أولاً!",
          "file_uploaded": "تم رفع '{name}' بنجاح!",
          "choose_file_first": "الرجاء اختيار ملف أولاً!",
          "open_dl_help": "انقر لفتح وتحميل الملف",
          "zip_help": "تحميل المجلد كاملاً مع محتوياته",
          "rename_folder_help": "إعادة تسمية المجلد",
          "del_folder_help": "حذف المجلد",
          "folder_deleted": "تم حذف المجلد {name}!",
          "folder_del_err": "تعذر حذف المجلد!",
          "dl_help": "تحميل",
          "rename_help": "إعادة تسمية",
          "del_help": "حذف",
          "file_deleted": "تم حذف {name}!",
          "new_name_for": "اسم جديد لـ {name}",
          "folder_renamed": "تم إعادة تسمية المجلد بنجاح!",
          "item_renamed": "تم التعديل بنجاح!",
      },
      "en": {
          "default_item": "item",
          "default_file": "exported_file.xlsx",
          "default_folder": "new_folder",
          "uploaded_fallback": "uploaded_file",
          "tag": "MetricA • Data & Storage Management",
          "storage_heading": "Storage Capacity",
          "storage_used_fmt": "{used_str} used of 10 GB",
          "folder_created": "Folder '{name}' created successfully!",
          "enter_folder_name": "Please enter a folder name first!",
          "file_uploaded": "Uploaded '{name}' successfully!",
          "choose_file_first": "Please choose a file first!",
          "open_dl_help": "Click to open and download file",
          "zip_help": "Download entire folder with its contents",
          "rename_folder_help": "Rename folder",
          "del_folder_help": "Delete folder",
          "folder_deleted": "Deleted folder {name}!",
          "folder_del_err": "Could not delete folder!",
          "dl_help": "Download",
          "rename_help": "Rename",
          "del_help": "Delete",
          "file_deleted": "Deleted {name}!",
          "new_name_for": "New name for {name}",
          "folder_renamed": "Folder renamed successfully!",
          "item_renamed": "Updated successfully!",
      },
  }
  if key in extra[lang]:
    tpl = extra[lang][key]
    return tpl.format(**kwargs) if kwargs else tpl
  return t(key, **kwargs)


def _sanitize_name(name: str, fallback: str | None = None) -> str:
  fb = fallback if fallback is not None else _ft("default_item")
  cleaned = re.sub(r'[\\/:*?"<>|]+', "_", str(name or "").strip())
  return cleaned if cleaned else fb


def get_storage_root_dir() -> Path:
  BASE_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
  user_id = (
      st.session_state.get("user_id") if hasattr(st, "session_state") else None
  )
  if user_id is not None:
    user_dir = BASE_STORAGE_DIR / f"u_{user_id}"
    if user_dir.exists() or any(BASE_STORAGE_DIR.iterdir()):
      user_dir.mkdir(parents=True, exist_ok=True)
      return user_dir
  return BASE_STORAGE_DIR


def save_file_to_storage(
    file_bytes: bytes,
    file_name: str,
    subfolder: str = "",
    overwrite: bool = True,
) -> Path:
  root_dir = get_storage_root_dir()
  target_dir = root_dir
  if subfolder:
    for part in str(subfolder).replace("\\", "/").split("/"):
      safe_part = _sanitize_name(part, "")
      if safe_part:
        target_dir = target_dir / safe_part
  target_dir.mkdir(parents=True, exist_ok=True)

  safe_file = _sanitize_name(Path(str(file_name)).name, _ft("default_file"))
  dest_path = target_dir / safe_file

  if not overwrite and dest_path.exists():
    stem = dest_path.stem
    suffix = dest_path.suffix
    idx = 1
    while dest_path.exists():
      dest_path = target_dir / f"{stem}_{idx}{suffix}"
      idx += 1

  dest_path.write_bytes(file_bytes)
  return dest_path


def create_folder_in_storage(
    folder_name: str, parent_subfolder: str = ""
) -> Path:
  root_dir = get_storage_root_dir()
  parent_dir = root_dir
  if parent_subfolder:
    for part in str(parent_subfolder).replace("\\", "/").split("/"):
      safe_part = _sanitize_name(part, "")
      if safe_part:
        parent_dir = parent_dir / safe_part
  parent_dir.mkdir(parents=True, exist_ok=True)

  safe_folder = _sanitize_name(folder_name, _ft("default_folder"))
  folder_path = parent_dir / safe_folder
  folder_path.mkdir(parents=True, exist_ok=True)
  return folder_path


def _format_storage_size(total_bytes: int) -> str:
  if total_bytes <= 0:
    return "0.00 MB"
  if total_bytes < 1024 * 1024:
    return f"{total_bytes / 1024:.2f} KB"
  if total_bytes < 1024 * 1024 * 1024:
    return f"{total_bytes / (1024 * 1024):.2f} MB"
  return f"{total_bytes / (1024 * 1024 * 1024):.3f} GB"


# ============================================
# الأيقونات المعتمدة والمنسقة
# ============================================


def _md_html(html_str: str) -> None:
  st.markdown(" ".join(html_str.split()), unsafe_allow_html=True)


def _svg_uri(svg: str) -> str:
  return f"data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}"


def _upload_cloud_svg_uri(size: int = 19, color: str = "#FFFFFF") -> str:
  svg = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}"'
      f' height="{size}" viewBox="0 0 24 24" fill="none">'
      f'<path d="M7 18h10a4 4 0 0 0 .6-7.96A5.5 5.5 0 0 0 6.8 9.2 3.5 3.5 0 0 0'
      f' 7 18Z" stroke="{color}" stroke-width="2.1" stroke-linecap="round"'
      ' stroke-linejoin="round"/>'
      f'<path d="M12 15v-5m0 0-2.5 2.5M12 10l2.5 2.5" stroke="{color}"'
      ' stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>'
      "</svg>"
  )
  return _svg_uri(svg)


def _folder_line_svg_uri(size: int = 19, color: str = "#FFFFFF") -> str:
  svg = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}"'
      f' height="{size}" viewBox="0 0 24 24" fill="none">'
      '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5h4.1l1.8 2h7.1A2.5 2.5 0 0 1 21'
      ' 9.5v7A2.5 2.5 0 0 1 18.5 19h-13A2.5 2.5 0 0 1 3 16.5v-9Z"'
      f' stroke="{color}" stroke-width="2.1" stroke-linecap="round"'
      ' stroke-linejoin="round"/>'
      "</svg>"
  )
  return _svg_uri(svg)


def _current_path_svg_uri(size: int = 18) -> str:
  svg = (
      f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}"'
      f' height="{size}" viewBox="0 0 24 24" fill="none">'
      "<defs>"
      '<linearGradient id="cpg" x1="0" y1="0" x2="1" y2="1">'
      '<stop offset="0%" stop-color="#4F8EE8"/>'
      '<stop offset="100%" stop-color="#6D5BD0"/>'
      "</linearGradient>"
      "</defs>"
      '<circle cx="12" cy="12" r="8" stroke="url(#cpg)" stroke-width="2.2"/>'
      '<circle cx="12" cy="12" r="3.2" fill="url(#cpg)"/>'
      "</svg>"
  )
  return _svg_uri(svg)


def _search_svg_uri(color: str = "#4F8EE8") -> str:
  svg = (
      '<svg xmlns="http://www.w3.org/2000/svg" width="17" height="17"'
      f' viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.2"'
      ' stroke-linecap="round" stroke-linejoin="round">'
      '<circle cx="11" cy="11" r="7"/>'
      '<path d="m20 20-3.5-3.5"/>'
      "</svg>"
  )
  return _svg_uri(svg)


def _clean_text(raw_text: str) -> str:
  return re.sub(
      r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", str(raw_text)
  ).strip()


def _apply_files_theme() -> None:
  is_ar = get_lang() == "ar"
  dark = (
      st.session_state.get("theme", "light") == "dark"
      if hasattr(st, "session_state")
      else False
  )
  direction = "rtl" if is_ar else "ltr"
  text_align = "right" if is_ar else "left"

  card_bg = "#151E32" if dark else "#FFFFFF"
  card_line = "#2B3B58" if dark else "#E6EAF6"
  navy_col = "#F8FAFC" if dark else "#1B2A6B"
  muted_col = "#94A3B8" if dark else "#7C89AB"
  tbl_head_bg = "#1D2942" if dark else "#F3F5FC"
  search_bg = "#1B253B" if dark else "#F4F6FC"
  list_bg = "#172136" if dark else "#F8F9FE"
  chip_bg = "#253454" if dark else "#E4EEFF"
  chip_text = "#F1F5FF" if dark else "#1B2A6B"
  tag_bg = "#28224A" if dark else "#EFEBFF"
  tag_text = "#C8BCFF" if dark else "#6D5BD0"
  sec_btn_bg = "#202E4A" if dark else "#F5F7FF"
  sec_btn_hover_bg = "#2B3D61" if dark else "#EAEFFF"
  sec_btn_text = "#F8FAFC" if dark else "#1B2A6B"
  sec_btn_border = "#394E75" if dark else "#DCE3F6"
  del_btn_bg = "#381E2C" if dark else "#FFF0F3"
  del_btn_text = "#FF9EB2" if dark else "#D63354"
  del_btn_border = "#6B2E46" if dark else "#F9C8D2"

  app_bg = (
      "radial-gradient(circle at 10% 10%, rgba(59,130,246,.16), transparent"
      " 26%),"
      "radial-gradient(circle at 90% 15%, rgba(139,92,246,.16), transparent"
      " 26%),"
      "linear-gradient(135deg,#0B1120,#0F172A,#162036)"
      if dark
      else (
          "radial-gradient(circle at 0% 0%, rgba(79,142,232,.18), transparent"
          " 26%),"
          "radial-gradient(circle at 100% 100%, rgba(109,91,208,.15),"
          " transparent 28%),"
          "linear-gradient(135deg,#FBFBFF 0%,#F6F7FF 55%,#F9F8FF 100%)"
      )
  )

  search_uri = _search_svg_uri("#93A6CC" if dark else "#4F8EE8")
  folder_white_uri = _folder_line_svg_uri(18, "#FFFFFF")
  upload_white_uri = _upload_cloud_svg_uri(18, "#FFFFFF")
  folder_item_uri = _folder_line_svg_uri(18, "#7AA8F8" if dark else "#4F8EE8")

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

        .stApp {{
            direction: {direction};
            text-align: {text_align};
            font-family: 'Tajawal', 'Segoe UI', sans-serif;
            background: {app_bg};
            background-attachment: fixed;
        }}

        span[data-testid="stIconMaterial"] {{
            display: none !important;
        }}

        button, input, textarea, label, p, span, div {{
            font-family: 'Tajawal', 'Segoe UI', sans-serif !important;
        }}

        .files-header-card {{
            position: relative;
            padding: 26px 32px 24px;
            border-radius: 22px;
            background: {card_bg};
            border: 1px solid {card_line};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
            margin-bottom: 18px;
            text-align: center;
        }}

        .files-top-tag {{
            position: absolute;
            top: 18px;
            {"left" if is_ar else "right"}: 20px;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 6px 14px;
            border-radius: 50px;
            background: {tag_bg};
            color: {tag_text};
            font-size: 12.5px;
            font-weight: 800;
        }}

        .files-title-row {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 12px;
            margin: 14px 0 8px;
        }}

        .files-title-icon {{
            width: 34px;
            height: 34px;
            flex: none;
        }}

        .files-title {{
            font-size: 36px;
            font-weight: 900;
            color: {navy_col};
            margin: 0;
            line-height: 1.25;
        }}

        .files-sub {{
            font-size: 15.5px;
            color: {muted_col};
            margin: 0;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 20px !important;
            border: 1px solid {card_line} !important;
            background: {card_bg};
            box-shadow: 0 10px 28px rgba(60,75,150,.06);
            padding: 14px 16px !important;
        }}

        .files-path-bar {{
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
            font-size: 15.5px;
            font-weight: 800;
            color: {navy_col};
        }}

        .files-path-icon {{
            width: 18px;
            height: 18px;
            flex: none;
        }}

        .files-path-chip {{
            padding: 5px 15px;
            border-radius: 50px;
            background: {chip_bg};
            color: {chip_text};
            font-size: 13.5px;
            font-weight: 800;
        }}

        div[data-testid="stTextInput"] input {{
            background-color: {search_bg} !important;
            background-image: url("{search_uri}") !important;
            background-repeat: no-repeat !important;
            background-position: {"right 14px center" if is_ar else "left 14px center"} !important;
            background-size: 16px 16px !important;
            {"padding-right" if is_ar else "padding-left"}: 40px !important;
            border: 1px solid {card_line} !important;
            border-radius: 14px !important;
            color: {navy_col} !important;
            font-weight: 700 !important;
            min-height: 44px !important;
        }}

        div[data-testid="stTextInput"] input::placeholder {{
            color: {muted_col} !important;
            opacity: 1 !important;
        }}

        .files-list-card {{
            margin-top: 14px;
            padding: 16px 18px;
            border-radius: 16px;
            background: {list_bg};
            border: 1px solid {card_line};
            color: {navy_col};
        }}

        .files-tbl-head {{
            padding: 10px 12px;
            border-radius: 12px;
            background: {tbl_head_bg};
            border: 1px solid {card_line};
            color: {navy_col};
            font-size: 14px;
            font-weight: 900;
            margin-bottom: 10px;
        }}

        .files-type-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 50px;
            background: {tag_bg};
            color: {tag_text};
            font-size: 12px;
            font-weight: 800;
        }}

        .files-type-badge.folder {{
            background: {chip_bg};
            color: {"#7AA8F8" if dark else "#4F8EE8"};
        }}

        .files-storage-inline {{
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
            margin-bottom: 10px;
        }}

        .files-storage-title {{
            font-size: 16.5px;
            font-weight: 900;
            color: {navy_col};
            margin: 0;
        }}

        .files-storage-pill {{
            font-size: 13.5px;
            font-weight: 800;
            color: {chip_text};
            background: {chip_bg};
            padding: 5px 15px;
            border-radius: 50px;
        }}

        /* تنسيق أزرار إنشاء مجلد ورفع الملف بأسلوب كبسولة دائرية متدرجة متناسقة مع هوية MetricA */
        div[data-testid="stPopover"] > button,
        div[data-testid="stPopover"] button[kind],
        div[data-testid="stPopover"] button {{
            min-height: 44px !important;
            border-radius: 50px !important;
            border: none !important;
            color: #FFFFFF !important;
            font-size: 14px !important;
            font-weight: 800 !important;
            background-color: #5B73DC !important;
            background-image: linear-gradient(90deg, #4F8EE8 0%, #6D5BD0 100%) !important;
            box-shadow: 0 8px 20px rgba(79, 142, 232, .25) !important;
            padding: 0 22px !important;
            transition: .2s ease !important;
        }}

        div[data-testid="stPopover"] > button:hover,
        div[data-testid="stPopover"] button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 10px 24px rgba(109, 91, 208, .32) !important;
            background-image: linear-gradient(90deg, #4382DF 0%, #5E4CC3 100%) !important;
        }}

        div[data-testid="stPopover"] > button *,
        div[data-testid="stPopover"] button * {{
            color: #FFFFFF !important;
            font-weight: 800 !important;
        }}

        div[data-testid="stPopover"] > button[aria-label*="ICO_FOLDER"],
        div[data-testid="stPopover"] button[aria-label*="ICO_FOLDER"] {{
            background-image: url("{folder_white_uri}"), linear-gradient(90deg, #4F8EE8 0%, #6D5BD0 100%) !important;
            background-repeat: no-repeat, no-repeat !important;
            background-position: {"right 15px center" if is_ar else "left 15px center"}, center !important;
            background-size: 18px 18px, 100% 100% !important;
            padding-inline-start: 38px !important;
        }}

        div[data-testid="stPopover"] > button[aria-label*="ICO_UPLOAD"],
        div[data-testid="stPopover"] button[aria-label*="ICO_UPLOAD"] {{
            background-image: url("{upload_white_uri}"), linear-gradient(90deg, #4F8EE8 0%, #6D5BD0 100%) !important;
            background-repeat: no-repeat, no-repeat !important;
            background-position: {"right 15px center" if is_ar else "left 15px center"}, center !important;
            background-size: 18px 18px, 100% 100% !important;
            padding-inline-start: 38px !important;
        }}

        div.stButton > button,
        div.stDownloadButton > button,
        div[data-testid="stFormSubmitButton"] > button {{
            min-height: 40px;
            border-radius: 50px !important;
            font-size: 13.5px !important;
            font-weight: 800 !important;
            transition: .2s !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            gap: 6px !important;
            white-space: nowrap !important;
        }}

        div.stButton > button[kind="primary"],
        div.stDownloadButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button {{
            border: none !important;
            color: #FFFFFF !important;
            background-color: #556FD6 !important;
            background-image: linear-gradient(90deg,#4F8EE8 0%,#6D5BD0 100%) !important;
            box-shadow: 0 8px 20px rgba(79,142,232,.22) !important;
        }}

        div.stButton > button[kind="primary"] *,
        div.stDownloadButton > button[kind="primary"] *,
        div[data-testid="stFormSubmitButton"] > button * {{
            color: #FFFFFF !important;
        }}

        /* أزرار الملفات والمجلدات والإجراءات: واضحة ومقروءة دائماً بدون الحاجة لتمرير المؤشر */
        div.stButton > button:not([kind="primary"]),
        div.stDownloadButton > button:not([kind="primary"]) {{
            background-color: {sec_btn_bg} !important;
            background-image: none !important;
            color: {sec_btn_text} !important;
            border: 1px solid {sec_btn_border} !important;
            border-radius: 12px !important;
            box-shadow: none !important;
            opacity: 1 !important;
        }}

        div.stButton > button:not([kind="primary"]) *,
        div.stButton > button:not([kind="primary"]) span,
        div.stButton > button:not([kind="primary"]) p,
        div.stDownloadButton > button:not([kind="primary"]) *,
        div.stDownloadButton > button:not([kind="primary"]) span,
        div.stDownloadButton > button:not([kind="primary"]) p {{
            color: {sec_btn_text} !important;
            opacity: 1 !important;
        }}

        div.stButton > button:not([kind="primary"]):hover,
        div.stDownloadButton > button:not([kind="primary"]):hover {{
            background-color: {sec_btn_hover_bg} !important;
            transform: translateY(-1px);
        }}

        /* تمييز زر الحذف (×) بلون واضح */
        div[class*="st-key-mirqam_dir_del_"] button,
        div[class*="st-key-mirqam_file_del_"] button {{
            background-color: {del_btn_bg} !important;
            border-color: {del_btn_border} !important;
            color: {del_btn_text} !important;
        }}

        div[class*="st-key-mirqam_dir_del_"] button *,
        div[class*="st-key-mirqam_file_del_"] button * {{
            color: {del_btn_text} !important;
        }}

        button[aria-label^="ICO_FOLDER_ITEM:"] {{
            background-image: url("{folder_item_uri}") !important;
            background-repeat: no-repeat !important;
            background-position: {"right 12px center" if is_ar else "left 12px center"} !important;
            background-size: 18px 18px !important;
            padding-inline-start: 34px !important;
        }}

        div.stButton > button:hover,
        div.stDownloadButton > button:hover,
        div[data-testid="stFormSubmitButton"] > button:hover {{
            transform: translateY(-1px);
            filter: brightness(0.98);
        }}

        div[data-testid="stProgress"] > div > div > div > div {{
            background: linear-gradient(90deg,#4F8EE8 0%,#6D5BD0 55%,#35C2C1 100%) !important;
        }}
        </style>
        """,
      unsafe_allow_html=True,
  )


def show_files_page():
  _apply_files_theme()

  # ============================================
  # ترويسة الصفحة الفرعية
  # ============================================
  header_folder_src = _folder_line_svg_uri(34, "#4F8EE8")
  title_text = _clean_text(t("files_title"))
  _md_html(
      f"""
        <div class="files-header-card">
            <div class="files-top-tag">{_ft("tag")}</div>
            <div class="files-title-row">
                <img class="files-title-icon" src="{header_folder_src}" alt="">
                <h1 class="files-title">{title_text}</h1>
            </div>
            <p class="files-sub">{_clean_text(t("files_sub"))}</p>
        </div>
        """
  )

  # ============================================
  # إنشاء مجلد التخزين وإدارة المسار الحالي
  # ============================================
  upload_dir = get_storage_root_dir()

  if "mirqam_files_current_path" not in st.session_state:
    st.session_state["mirqam_files_current_path"] = ""

  current_dir = upload_dir / st.session_state["mirqam_files_current_path"]
  if not current_dir.exists() or not current_dir.is_dir():
    current_dir = upload_dir
    st.session_state["mirqam_files_current_path"] = ""

  # ============================================
  # بطاقة المسار، الأزرار، البحث، وعرض العناصر
  # ============================================
  with st.container(border=True):
    root_label = _clean_text(t("root_path"))
    if st.session_state["mirqam_files_current_path"] == "":
      display_path = root_label
    else:
      formatted_sub = st.session_state["mirqam_files_current_path"].replace(
          "/", " / "
      )
      display_path = f"{root_label} / {formatted_sub}"

    top_col1, top_col2, top_col3 = st.columns(
        [4.0, 1.5, 1.7], vertical_alignment="center"
    )

    with top_col1:
      path_src = _current_path_svg_uri(18)
      clean_path_label = _clean_text(t("current_path"))
      _md_html(
          f"""
                <div class="files-path-bar">
                    <img class="files-path-icon" src="{path_src}" alt="">
                    <span>{clean_path_label}</span>
                    <span class="files-path-chip">{display_path}</span>
                </div>
                """
      )

    with top_col2:
      with st.popover(
          _clean_text(t("create_folder_btn")),
          use_container_width=True,
          help="ICO_FOLDER: create",
      ):
        with st.form(
            "mirqam_create_folder_form_clean", clear_on_submit=True, border=False
        ):
          new_folder_name = st.text_input(
              _clean_text(t("new_folder_label")),
              key="mirqam_folder_name_input_clean",
          )
          submitted_folder = st.form_submit_button(
              _clean_text(t("confirm_create")),
              use_container_width=True,
              type="primary",
          )
          if submitted_folder:
            if new_folder_name and new_folder_name.strip():
              clean_folder_name = _sanitize_name(new_folder_name)
              target_folder = current_dir / clean_folder_name
              target_folder.mkdir(exist_ok=True)
              st.success(_ft("folder_created", name=clean_folder_name))
              st.rerun()
            else:
              st.warning(_ft("enter_folder_name"))

    with top_col3:
      with st.popover(
          _clean_text(t("upload_confirm")),
          use_container_width=True,
          help="ICO_UPLOAD: upload",
      ):
        with st.form(
            "mirqam_files_upload_form", clear_on_submit=True, border=False
        ):
          uploaded_file = st.file_uploader(
              _clean_text(t("choose_file")),
              label_visibility="collapsed",
              key="mirqam_files_uploader_widget",
          )
          submit_upload = st.form_submit_button(
              _clean_text(t("upload_confirm")),
              use_container_width=True,
              type="primary",
          )

          if submit_upload:
            if uploaded_file is not None:
              safe_uploaded_name = _sanitize_name(
                  uploaded_file.name, _ft("uploaded_fallback")
              )
              file_path = current_dir / safe_uploaded_name
              file_path.write_bytes(uploaded_file.getvalue())
              st.success(_ft("file_uploaded", name=safe_uploaded_name))
              st.rerun()
            else:
              st.warning(_ft("choose_file_first"))

    st.write("")
    search_query = st.text_input(
        _clean_text(t("search_label")),
        placeholder=_clean_text(t("search_files_ph")),
        label_visibility="collapsed",
        key="mirqam_files_search_box",
    )

    if st.session_state["mirqam_files_current_path"] != "":
      if st.button(
          _clean_text(t("go_back")),
          key="mirqam_files_back_button",
          type="primary",
      ):
        parent_path = Path(st.session_state["mirqam_files_current_path"]).parent
        st.session_state["mirqam_files_current_path"] = (
            ""
            if str(parent_path) == "."
            else str(parent_path).replace("\\", "/")
        )
        st.rerun()

    # ============================================
    # قراءة عناصر المسار الحالي
    # ============================================
    items_data = []
    for f in sorted(
        current_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
    ):
      if f.is_file() or f.is_dir():
        stats = f.stat()
        mod_time = datetime.fromtimestamp(stats.st_mtime).strftime("%Y/%m/%d")

        if f.is_dir():
          size_str = "-"
          file_type = _clean_text(t("folder_type"))
        else:
          size_bytes = stats.st_size
          if size_bytes < 1024 * 1024:
            size_str = f"{size_bytes / 1024:.1f} KB"
          else:
            size_str = f"{size_bytes / (1024 * 1024):.1f} MB"
          file_type = f.suffix.replace(".", "").upper() or _clean_text(
              t("file_type")
          )

        items_data.append({
            "الاسم": f.name,
            "النوع": file_type,
            "تاريخ التعديل": mod_time,
            "الحجم": size_str,
            "مسار": f,
            "هو_مجلد": f.is_dir(),
        })

    df = pd.DataFrame(items_data)

    if not df.empty and search_query:
      df = df[df["الاسم"].str.contains(search_query, case=False, na=False)]

    # ============================================
    # عرض العناصر والإجراءات داخل البطاقة
    # ============================================
    if df.empty:
      st.info(_clean_text(t("empty_dir")))
    else:
      _md_html('<div class="files-list-card">')
      header_cols = st.columns([3, 1, 1, 1, 1.5])
      for col, label in zip(
          header_cols,
          [
              _clean_text(t("col_name")),
              _clean_text(t("col_type")),
              _clean_text(t("col_date")),
              _clean_text(t("col_size")),
              _clean_text(t("col_actions")),
          ],
      ):
        with col:
          _md_html(f'<div class="files-tbl-head">{label}</div>')

      for index, row in df.iterrows():
        r_cols = st.columns([3, 1, 1, 1, 1.5], vertical_alignment="center")

        item_path = row["مسار"]
        is_folder = row["هو_مجلد"]

        with r_cols[0]:
          if is_folder:
            if st.button(
                row["الاسم"],
                key=f"mirqam_dir_open_{index}_{item_path.name}",
                use_container_width=True,
                help=f"ICO_FOLDER_ITEM: {row['الاسم']}",
            ):
              new_rel_path = (
                  f"{st.session_state['mirqam_files_current_path']}/{row['الاسم']}"
                  if st.session_state["mirqam_files_current_path"]
                  else row["الاسم"]
              )
              st.session_state["mirqam_files_current_path"] = new_rel_path
              st.rerun()
          else:
            with open(item_path, "rb") as fp:
              file_bytes = fp.read()
              st.download_button(
                  label=row["الاسم"],
                  data=file_bytes,
                  file_name=item_path.name,
                  key=f"mirqam_file_open_dl_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("open_dl_help"),
              )

        with r_cols[1]:
          badge_cls = (
              "files-type-badge folder" if is_folder else "files-type-badge"
          )
          _md_html(f'<span class="{badge_cls}">{row["النوع"]}</span>')

        r_cols[2].caption(row["تاريخ التعديل"])
        r_cols[3].caption(row["الحجم"])

        with r_cols[4]:
          if is_folder:
            fb1, fb2, fb3 = st.columns(3)
            with fb1:
              zip_buffer = io.BytesIO()
              with zipfile.ZipFile(
                  zip_buffer, "w", zipfile.ZIP_DEFLATED
              ) as zip_file:
                for sub_file in item_path.rglob("*"):
                  if sub_file.is_file():
                    zip_file.write(
                        sub_file,
                        sub_file.relative_to(item_path.parent),
                    )
              zip_buffer.seek(0)

              st.download_button(
                  label="↓",
                  data=zip_buffer,
                  file_name=f"{item_path.name}.zip",
                  key=f"mirqam_dir_zip_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("zip_help"),
              )
            with fb2:
              if st.button(
                  "✎",
                  key=f"mirqam_dir_edit_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("rename_folder_help"),
              ):
                state_key = f"mirqam_renaming_dir_{index}_{item_path.name}"
                st.session_state[state_key] = not st.session_state.get(
                    state_key, False
                )
            with fb3:
              if st.button(
                  "×",
                  key=f"mirqam_dir_del_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("del_folder_help"),
              ):
                try:
                  shutil.rmtree(item_path)
                  st.success(_ft("folder_deleted", name=item_path.name))
                  st.rerun()
                except Exception:
                  st.error(_ft("folder_del_err"))
          else:
            b1, b2, b3 = st.columns(3)
            with b1:
              with open(item_path, "rb") as fp:
                st.download_button(
                    "↓",
                    data=fp.read(),
                    file_name=item_path.name,
                    key=f"mirqam_file_dl_{index}_{item_path.name}",
                    use_container_width=True,
                    help=_ft("dl_help"),
                )
            with b2:
              if st.button(
                  "✎",
                  key=f"mirqam_file_edit_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("rename_help"),
              ):
                state_key = f"mirqam_renaming_file_{index}_{item_path.name}"
                st.session_state[state_key] = not st.session_state.get(
                    state_key, False
                )
            with b3:
              if st.button(
                  "×",
                  key=f"mirqam_file_del_{index}_{item_path.name}",
                  use_container_width=True,
                  help=_ft("del_help"),
              ):
                if item_path.exists():
                  item_path.unlink()
                  st.success(_ft("file_deleted", name=item_path.name))
                  st.rerun()

        # خانة إعادة التسمية للمجلدات
        rename_dir_key = f"mirqam_renaming_dir_{index}_{item_path.name}"
        if is_folder and st.session_state.get(rename_dir_key, False):
          col_r1, col_r2 = st.columns([3, 1], vertical_alignment="bottom")
          with col_r1:
            new_folder_name = st.text_input(
                _ft("new_name_for", name=item_path.name),
                value=item_path.name,
                key=f"mirqam_new_dir_val_{index}_{item_path.name}",
            )
          with col_r2:
            if st.button(
                _clean_text(t("save")),
                key=f"mirqam_save_dir_val_{index}_{item_path.name}",
                use_container_width=True,
                type="primary",
            ):
              if new_folder_name and new_folder_name.strip():
                new_folder_path = item_path.with_name(
                    _sanitize_name(new_folder_name)
                )
                item_path.rename(new_folder_path)
                st.session_state[rename_dir_key] = False
                st.success(_ft("folder_renamed"))
                st.rerun()

        # خانة إعادة التسمية للملفات
        rename_file_key = f"mirqam_renaming_file_{index}_{item_path.name}"
        if not is_folder and st.session_state.get(rename_file_key, False):
          col_r1, col_r2 = st.columns([3, 1], vertical_alignment="bottom")
          with col_r1:
            new_name = st.text_input(
                _ft("new_name_for", name=item_path.name),
                value=item_path.stem,
                key=f"mirqam_new_file_val_{index}_{item_path.name}",
            )
          with col_r2:
            if st.button(
                _clean_text(t("save")),
                key=f"mirqam_save_file_val_{index}_{item_path.name}",
                use_container_width=True,
                type="primary",
            ):
              if new_name and new_name.strip():
                new_file_path = item_path.with_name(
                    _sanitize_name(new_name) + item_path.suffix
                )
                item_path.rename(new_file_path)
                st.session_state[rename_file_key] = False
                st.success(_ft("item_renamed"))
                st.rerun()

        st.divider()
      _md_html("</div>")

  st.write("")

  # ============================================
  # حساب سعة التخزين الفعلية وعرضها أسفل الصفحة
  # ============================================
  total_limit_bytes = 10 * 1024 * 1024 * 1024
  used_bytes = sum(
      f.stat().st_size for f in upload_dir.rglob("*") if f.is_file()
  )
  used_str = _format_storage_size(used_bytes)
  progress_val = min(used_bytes / total_limit_bytes, 1.0)
  if used_bytes > 0 and progress_val < 0.005:
    progress_val = 0.005

  with st.container(border=True):
    usage_text = _ft("storage_used_fmt", used_str=used_str)
    _md_html(f"""
        <div class="files-storage-inline">
            <div class="files-storage-title">{_ft("storage_heading")}</div>
            <div class="files-storage-pill">{usage_text}</div>
        </div>
        """)
    st.progress(progress_val)


if __name__ == "__main__":
  show_files_page()