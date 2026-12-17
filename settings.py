import base64
import streamlit as st

from i18n import get_lang, set_lang, t

try:
    from auth_db import get_connection
except Exception:
    get_connection = None


def _persist_username_to_db(user_id, new_username: str) -> bool:
    if get_connection is None or user_id is None:
        return False
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET username = ? WHERE id = ?",
            (new_username, user_id),
        )
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False


def _md_html(html_str: str) -> None:
    st.markdown(" ".join(html_str.split()), unsafe_allow_html=True)


def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("utf-8")


def _icon_svg(kind: str, color: str = "#1B2A6B", size: int = 22) -> str:
    paths = {
        "gear": (
            '<circle cx="12" cy="12" r="3"/>'
            '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06'
            'a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09'
            'A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06'
            'A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09'
            'A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06'
            'A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09'
            'a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06'
            'A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09'
            'a1.65 1.65 0 0 0-1.51 1z"/>'
        ),
        "user": (
            '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>'
            '<circle cx="12" cy="7" r="4"/>'
        ),
        "palette": (
            '<circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/>'
            '<circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/>'
            '<circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/>'
            '<circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/>'
            '<path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 '
            '0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996'
            'c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>'
        ),
        "globe": (
            '<circle cx="12" cy="12" r="10"/>'
            '<line x1="2" y1="12" x2="22" y2="12"/>'
            '<path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 '
            '15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>'
        ),
        "sun": (
            '<circle cx="12" cy="12" r="5"/>'
            '<line x1="12" y1="1" x2="12" y2="3"/>'
            '<line x1="12" y1="21" x2="12" y2="23"/>'
            '<line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/>'
            '<line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>'
            '<line x1="1" y1="12" x2="3" y2="12"/>'
            '<line x1="21" y1="12" x2="23" y2="12"/>'
            '<line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/>'
            '<line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>'
        ),
        "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
        "check": '<polyline points="20 6 9 17 4 12"/>',
    }
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{paths[kind]}</svg>'
    )
    return f'<img src="data:image/svg+xml;base64,{_b64(svg)}" width="{size}" height="{size}" style="vertical-align:middle;" alt="">'


def _flag_badge(code: str) -> str:
    if code == "ar":
        return (
            '<span style="display:inline-flex;align-items:center;justify-content:center;'
            'padding:2px 7px;border-radius:6px;background:#166534;color:#FFFFFF;'
            'font-size:11px;font-weight:900;letter-spacing:.3px;line-height:1.3;">SA</span>'
        )
    return (
        '<span style="display:inline-flex;align-items:center;justify-content:center;'
        'padding:2px 7px;border-radius:6px;background:#1E3A8A;color:#FFFFFF;'
        'font-size:11px;font-weight:900;letter-spacing:.3px;line-height:1.3;">GB</span>'
    )


def apply_app_settings():
    if "theme" not in st.session_state:
        st.session_state.theme = "light"

    if "language" not in st.session_state:
        st.session_state.language = "ar"

    dark = st.session_state.theme == "dark"
    is_ar = get_lang() == "ar"
    direction = "rtl" if is_ar else "ltr"
    text_align = "right" if is_ar else "left"

    if dark:
        css = f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800;900&display=swap');

        :root {{
            --navy:#F1F5FF;
            --navy-soft:#CBD5E1;
            --muted:#94A3B8;
            --line:#263449;
            --purple:#8B7CF6;
            --blue:#5FA2F8;
            --teal:#35C2C1;
            --card:#151E32;
        }}

        .stApp {{
            direction:{direction};
            text-align:{text_align};
            font-family:'Tajawal', 'Segoe UI', sans-serif !important;
            background:
                radial-gradient(circle at 10% 10%, rgba(59,130,246,.16), transparent 26%),
                radial-gradient(circle at 90% 15%, rgba(139,92,246,.16), transparent 26%),
                linear-gradient(135deg,#0B1120,#0F172A,#162036) !important;
            color:#F8FAFC !important;
        }}

        button, input, textarea, select, label, p, span, div, h1, h2, h3, h4 {{
            font-family:'Tajawal', 'Segoe UI', sans-serif !important;
        }}

        .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label, .stApp span {{
            color:#F8FAFC;
        }}

        section[data-testid="stSidebar"] {{
            background:linear-gradient(180deg,#0F172A,#151F34) !important;
            border-left:1px solid #263449 !important;
        }}

        section[data-testid="stSidebar"] * {{
            color:#EAF1FF !important;
        }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background:rgba(21,30,50,.92) !important;
            border:1px solid #263449 !important;
            border-radius:18px !important;
            box-shadow:0 12px 30px rgba(0,0,0,.35) !important;
        }}

        div[data-testid="stTextInput"] input,
        div[data-baseweb="select"] > div {{
            background:#172033 !important;
            color:#FFFFFF !important;
            border-color:#334155 !important;
        }}

        /* ضمان وضوح جميع الأزرار والنصوص الداخلية في الوضع الداكن */
        div.stButton > button:not([kind="primary"]),
        div.stDownloadButton > button:not([kind="primary"]) {{
            background-color:#1B263E !important;
            color:#F1F5FF !important;
            border:1px solid #334566 !important;
        }}

        div.stButton > button:not([kind="primary"]) *,
        div.stDownloadButton > button:not([kind="primary"]) * {{
            color:#F1F5FF !important;
        }}

        div.stButton > button[kind="primary"],
        div.stDownloadButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button {{
            background:linear-gradient(90deg,#4F8EE8 0%,#6D5BD0 100%) !important;
            color:#FFFFFF !important;
            border:none !important;
        }}

        div.stButton > button[kind="primary"] *,
        div.stDownloadButton > button[kind="primary"] *,
        div[data-testid="stFormSubmitButton"] > button * {{
            color:#FFFFFF !important;
        }}

        .kpi, .activity-card, .files-header-card, .eg-header-card,
        .eg-step-pill, .eg-kpi-card, .gr-header-card, .gr-kpi-card,
        .login-card {{
            background:#151E32 !important;
            border-color:#263449 !important;
            color:#F8FAFC !important;
        }}

        .dash-title, .dash-hello, .kpi-value, .card-title, .activity-title,
        .files-title, .eg-title, .gr-title, .gr-sec-title, .eg-card-title {{
            color:#F1F5FF !important;
        }}

        .dash-sub, .kpi-label, .files-sub, .eg-sub, .gr-sub,
        .gr-sec-desc, .eg-card-desc, .login-sub {{
            color:#94A3B8 !important;
        }}

        .activity-table th, .files-tbl-head, .eg-tbl-head {{
            background:#1B263E !important;
            color:#E2E8F0 !important;
            border-color:#2B3A55 !important;
        }}

        .activity-table td {{
            color:#CBD5E1 !important;
            border-color:#222F47 !important;
        }}

        .search-box, .date-pill {{
            background:#151E32 !important;
            border-color:#263449 !important;
            color:#E2E8F0 !important;
        }}
        </style>
        """
    else:
        css = f"""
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
            direction:{direction};
            text-align:{text_align};
            font-family:'Tajawal', 'Segoe UI', sans-serif !important;
            background:
                radial-gradient(circle at 7% 8%, rgba(125,211,252,.20), transparent 24%),
                radial-gradient(circle at 86% 9%, rgba(196,181,253,.20), transparent 24%),
                radial-gradient(circle at 75% 87%, rgba(153,246,228,.17), transparent 25%),
                linear-gradient(135deg,#FBFDFF,#F7FAFF,#FCFBFF) !important;
        }}

        button, input, textarea, select, label, p, span, div, h1, h2, h3, h4 {{
            font-family:'Tajawal', 'Segoe UI', sans-serif !important;
        }}

        section[data-testid="stSidebar"] {{
            background:linear-gradient(180deg,#FFFFFF,#FAFCFF) !important;
            border-left:1px solid var(--line) !important;
        }}
        </style>
        """

    st.markdown(css, unsafe_allow_html=True)


def show_settings_page():
    if "theme" not in st.session_state:
        st.session_state.theme = "light"

    if "language" not in st.session_state:
        st.session_state.language = "ar"

    if "username" not in st.session_state:
        st.session_state.username = "المستخدم"

    if "settings_edit_name_open" not in st.session_state:
        st.session_state.settings_edit_name_open = False

    ar = get_lang() == "ar"
    dark = st.session_state.theme == "dark"

    active_text = "الحساب نشط" if ar else "Account active"
    toggle_edit_label = (
        ("— إغلاق تعديل الاسم" if st.session_state.settings_edit_name_open else "+ تعديل الاسم")
        if ar
        else ("— Close name edit" if st.session_state.settings_edit_name_open else "+ Edit name")
    )
    edit_name_label = "تعديل اسم المستخدم" if ar else "Edit username"
    save_name_label = t("save")
    name_saved_msg = "تم تحديث اسم المستخدم بنجاح" if ar else "Username updated successfully"
    light_label = "الوضع الفاتح (Light Mode)" if ar else "Light Mode"
    dark_label = "الوضع الداكن (Dark Mode)" if ar else "Dark Mode"
    ar_label = "العربية" if ar else "Arabic"
    en_label = "English"

    card_bg = "#151E32" if dark else "rgba(255,255,255,0.96)"
    card_line = "#263449" if dark else "#E6EAF6"
    title_col = "#F1F5FF" if dark else "#1B2A6B"
    sub_col = "#94A3B8" if dark else "#7C89AB"
    icon_col = "#A799FF" if dark else "#1B2A6B"
    avatar_bg = "#232B47" if dark else "#EDF0FA"
    avatar_col = "#E2E8F0" if dark else "#1B2A6B"
    drawer_bg = (
        "linear-gradient(135deg, rgba(30,41,68,.78), rgba(37,35,68,.72))"
        if dark
        else "linear-gradient(135deg, #F6F7FF 0%, #F1F4FF 100%)"
    )
    drawer_border = "#334566" if dark else "#DDE3F7"
    input_bg = "#172033" if dark else "#FFFFFF"
    plus_btn_bg = "#1E2942" if dark else "#F2F4FF"
    plus_btn_border = "#3B4D73" if dark else "#D8DDF5"
    inactive_btn_bg = "#172033" if dark else "#FFFFFF"
    active_btn_bg = (
        "linear-gradient(135deg, rgba(109,91,208,.28), rgba(139,124,246,.22))"
        if dark
        else "linear-gradient(135deg, #ECE9FF 0%, #E5E8FF 100%)"
    )
    active_btn_border = "#8B7CF6" if dark else "#C8C3F8"
    check_bg = "#7C5CE6" if dark else "#6D5BD0"
    align_val = "right" if ar else "left"

    light_active = st.session_state.theme == "light"
    dark_active = st.session_state.theme == "dark"
    ar_active = ar
    en_active = not ar

    _md_html(
        f"""
        <style>
        .st-key-settings_account_card div[data-testid="stVerticalBlockBorderWrapper"],
        .st-key-settings_appearance_card div[data-testid="stVerticalBlockBorderWrapper"],
        .st-key-settings_language_card div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: {card_bg} !important;
            border: 1px solid {card_line} !important;
            border-radius: 18px !important;
            padding: 20px 26px 24px !important;
            box-shadow: 0 8px 24px rgba(60,75,150,.05) !important;
        }}

        .st-key-settings_account_card div[data-testid="stVerticalBlockBorderWrapper"] > div,
        .st-key-settings_appearance_card div[data-testid="stVerticalBlockBorderWrapper"] > div,
        .st-key-settings_language_card div[data-testid="stVerticalBlockBorderWrapper"] > div {{
            gap: 12px !important;
        }}

        .st-key-toggle_edit_username_btn {{
            display: flex !important;
            justify-content: center !important;
        }}

        .st-key-toggle_edit_username_btn div.stButton > button {{
            min-height: 34px !important;
            height: 34px !important;
            width: auto !important;
            padding: 0 16px !important;
            border-radius: 999px !important;
            background: {plus_btn_bg} !important;
            color: {title_col} !important;
            border: 1px solid {plus_btn_border} !important;
            font-size: 13px !important;
            font-weight: 800 !important;
            box-shadow: 0 2px 8px rgba(95,100,220,.08) !important;
            transition: .18s !important;
        }}

        .st-key-toggle_edit_username_btn div.stButton > button:hover {{
            transform: translateY(-1px);
            border-color: #8B7CF6 !important;
        }}

        .st-key-username_edit_drawer {{
            max-width: 440px !important;
            margin: 4px auto 0 !important;
        }}

        .st-key-username_edit_drawer div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: {drawer_bg} !important;
            border: 1px solid {drawer_border} !important;
            border-radius: 16px !important;
            padding: 16px 20px !important;
            box-shadow: inset 0 1px 0 rgba(255,255,255,.35) !important;
        }}

        .st-key-settings_username_input label {{
            font-size: 13.5px !important;
            font-weight: 800 !important;
            color: {sub_col} !important;
            margin-bottom: 6px !important;
            display: block !important;
            text-align: center !important;
        }}

        .st-key-settings_username_input div[data-baseweb="input"] > div {{
            background: {input_bg} !important;
            border: 1px solid {card_line} !important;
            border-radius: 11px !important;
            min-height: 42px !important;
        }}

        .st-key-settings_username_input input {{
            color: {title_col} !important;
            font-size: 14px !important;
            font-weight: 700 !important;
            text-align: center !important;
            padding: 8px 12px !important;
        }}

        .st-key-save_username_button {{
            display: flex !important;
            justify-content: center !important;
            margin-top: 6px !important;
        }}

        .st-key-save_username_button div.stButton > button {{
            min-height: 38px !important;
            height: 38px !important;
            width: auto !important;
            min-width: 86px !important;
            padding: 0 24px !important;
            border-radius: 10px !important;
            background: linear-gradient(90deg, #4F8EE8 0%, #6D5BD0 100%) !important;
            color: #FFFFFF !important;
            font-size: 14px !important;
            font-weight: 800 !important;
            border: none !important;
            box-shadow: 0 4px 12px rgba(74,121,220,.24) !important;
            transition: .15s !important;
        }}

        .st-key-save_username_button div.stButton > button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 16px rgba(74,121,220,.32) !important;
        }}

        .gr-option-label {{
            position: relative;
            z-index: 2;
            pointer-events: none;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 9px;
            width: 100%;
            height: 68px;
            margin-bottom: -68px;
            padding: 0 44px;
            text-align: center;
            font-size: 15px;
            font-weight: 800;
            line-height: 1.3;
        }}

        .st-key-theme_light div.stButton > button,
        .st-key-theme_dark div.stButton > button,
        .st-key-language_ar div.stButton > button,
        .st-key-language_en div.stButton > button {{
            position: relative !important;
            z-index: 1 !important;
            width: 100% !important;
            min-height: 68px !important;
            height: 68px !important;
            border-radius: 14px !important;
            background-color: {inactive_btn_bg} !important;
            color: transparent !important;
            border: 1px solid {card_line} !important;
            box-shadow: 0 3px 10px rgba(60,75,150,.03) !important;
            font-size: 0 !important;
            cursor: pointer !important;
            transition: .18s !important;
        }}

        .st-key-theme_light div.stButton > button *,
        .st-key-theme_dark div.stButton > button *,
        .st-key-language_ar div.stButton > button *,
        .st-key-language_en div.stButton > button * {{
            color: transparent !important;
        }}

        .st-key-theme_light div.stButton > button:hover,
        .st-key-theme_dark div.stButton > button:hover,
        .st-key-language_ar div.stButton > button:hover,
        .st-key-language_en div.stButton > button:hover {{
            transform: translateY(-1px);
            border-color: #B5AFE8 !important;
        }}

        {f'''
        .st-key-theme_light div.stButton > button {{
            background-color: transparent !important;
            background: {active_btn_bg} !important;
            border: 1px solid {active_btn_border} !important;
        }}
        .st-key-theme_light div.stButton > button::before {{
            content: "✓";
            position: absolute;
            top: 50%;
            {"left: 16px;" if ar else "right: 16px;"}
            transform: translateY(-50%);
            width: 22px;
            height: 22px;
            border-radius: 50%;
            background: {check_bg};
            color: #FFFFFF !important;
            font-size: 13px;
            font-weight: 900;
            display: flex;
            align-items: center;
            justify-content: center;
            line-height: 1;
            pointer-events: none;
        }}
        ''' if light_active else ''}

        {f'''
        .st-key-theme_dark div.stButton > button {{
            background-color: transparent !important;
            background: {active_btn_bg} !important;
            border: 1px solid {active_btn_border} !important;
        }}
        .st-key-theme_dark div.stButton > button::before {{
            content: "✓";
            position: absolute;
            top: 50%;
            {"left: 16px;" if ar else "right: 16px;"}
            transform: translateY(-50%);
            width: 22px;
            height: 22px;
            border-radius: 50%;
            background: {check_bg};
            color: #FFFFFF !important;
            font-size: 13px;
            font-weight: 900;
            display: flex;
            align-items: center;
            justify-content: center;
            line-height: 1;
            pointer-events: none;
        }}
        ''' if dark_active else ''}

        {f'''
        .st-key-language_ar div.stButton > button {{
            background-color: transparent !important;
            background: {active_btn_bg} !important;
            border: 1px solid {active_btn_border} !important;
        }}
        .st-key-language_ar div.stButton > button::before {{
            content: "✓";
            position: absolute;
            top: 50%;
            {"left: 16px;" if ar else "right: 16px;"}
            transform: translateY(-50%);
            width: 22px;
            height: 22px;
            border-radius: 50%;
            background: {check_bg};
            color: #FFFFFF !important;
            font-size: 13px;
            font-weight: 900;
            display: flex;
            align-items: center;
            justify-content: center;
            line-height: 1;
            pointer-events: none;
        }}
        ''' if ar_active else ''}

        {f'''
        .st-key-language_en div.stButton > button {{
            background-color: transparent !important;
            background: {active_btn_bg} !important;
            border: 1px solid {active_btn_border} !important;
        }}
        .st-key-language_en div.stButton > button::before {{
            content: "✓";
            position: absolute;
            top: 50%;
            {"left: 16px;" if ar else "right: 16px;"}
            transform: translateY(-50%);
            width: 22px;
            height: 22px;
            border-radius: 50%;
            background: {check_bg};
            color: #FFFFFF !important;
            font-size: 13px;
            font-weight: 900;
            display: flex;
            align-items: center;
            justify-content: center;
            line-height: 1;
            pointer-events: none;
        }}
        ''' if en_active else ''}
        </style>
        """
    )

    _md_html(
        f"""
        <div style="margin-bottom:22px;text-align:{align_val};">
            <div style="display:inline-flex;align-items:center;gap:10px;margin-bottom:4px;">
                {_icon_svg("gear", icon_col, 30)}
                <h1 style="font-size:38px;font-weight:900;color:{title_col};margin:0;line-height:1.2;">
                    {t("settings_title")}
                </h1>
            </div>
            <p style="font-size:15px;color:{sub_col};margin:0;font-weight:600;">
                {t("settings_sub")}
            </p>
        </div>
        """
    )

    with st.container(border=True, key="settings_account_card"):
        first_letter = st.session_state.username[:1].lower() if st.session_state.username else "m"

        _md_html(
            f"""
            <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:8px;padding:6px 0 2px;">
                <div style="width:54px;height:54px;flex:none;display:flex;align-items:center;justify-content:center;border-radius:50%;font-size:21px;font-weight:800;color:{avatar_col};background:{avatar_bg};">{first_letter}</div>
                <div style="font-size:18px;font-weight:900;color:{title_col};line-height:1.3;">{st.session_state.username}</div>
                <div style="font-size:13px;color:#3BA676;font-weight:800;">• {active_text}</div>
            </div>
            """
        )

        if st.button(toggle_edit_label, key="toggle_edit_username_btn"):
            st.session_state.settings_edit_name_open = not st.session_state.settings_edit_name_open
            st.rerun()

        if st.session_state.settings_edit_name_open:
            with st.container(border=True, key="username_edit_drawer"):
                new_username = st.text_input(
                    edit_name_label,
                    value=st.session_state.username,
                    key="settings_username_input",
                )

                if st.button(
                    save_name_label,
                    key="save_username_button",
                ):
                    cleaned_name = new_username.strip()
                    if cleaned_name:
                        st.session_state.username = cleaned_name
                        _persist_username_to_db(st.session_state.get("user_id"), cleaned_name)
                        st.session_state.settings_edit_name_open = False
                        st.success(name_saved_msg)
                        st.rerun()

    st.write("")

    with st.container(border=True, key="settings_appearance_card"):
        _md_html(
            f"""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;text-align:{align_val};">
                {_icon_svg("palette", icon_col, 20)}
                <span style="font-size:20px;font-weight:900;color:{title_col};">{t("appearance")}</span>
            </div>
            """
        )

        c1, c2 = st.columns(2, gap="large")
        with c1:
            _md_html(
                f"""
                <div class="gr-option-label" style="color:{title_col};">
                    {_icon_svg("moon", title_col, 18)}
                    <span>{dark_label}</span>
                </div>
                """
            )
            if st.button("", use_container_width=True, key="theme_dark"):
                st.session_state.theme = "dark"
                st.rerun()

        with c2:
            _md_html(
                f"""
                <div class="gr-option-label" style="color:{title_col};">
                    {_icon_svg("sun", title_col, 18)}
                    <span>{light_label}</span>
                </div>
                """
            )
            if st.button("", use_container_width=True, key="theme_light"):
                st.session_state.theme = "light"
                st.rerun()

    st.write("")

    with st.container(border=True, key="settings_language_card"):
        _md_html(
            f"""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;text-align:{align_val};">
                {_icon_svg("globe", icon_col, 20)}
                <span style="font-size:20px;font-weight:900;color:{title_col};">{t("language")}</span>
            </div>
            """
        )

        c1, c2 = st.columns(2, gap="large")
        with c1:
            _md_html(
                f"""
                <div class="gr-option-label" style="color:{title_col};">
                    {_flag_badge("en")}
                    <span>{en_label}</span>
                </div>
                """
            )
            if st.button("", use_container_width=True, key="language_en"):
                set_lang("en")

        with c2:
            _md_html(
                f"""
                <div class="gr-option-label" style="color:{title_col};">
                    {_flag_badge("ar")}
                    <span>{ar_label}</span>
                </div>
                """
            )
            if st.button("", use_container_width=True, key="language_ar"):
                set_lang("ar")


if __name__ == "__main__":
    apply_app_settings()
    show_settings_page()