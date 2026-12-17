import streamlit as st


TRANSLATIONS = {
    "ar": {
        # عام والتنقل
        "app_name": "MetricA",
        "app_sub": "التقييم الأكاديمي وتحليل النتائج",
        "home": "الرئيسية",
        "grades": "تحليل الدرجات",
        "files": "الملفات والبيانات",
        "camera": "التصوير والباركود",
        "settings": "الإعدادات",
        "logout": "تسجيل الخروج",
        "back": "← العودة إلى الرئيسية",
        "save": "حفظ",
        "cancel": "إلغاء",

        # تسجيل الدخول والحساب
        "login": "تسجيل الدخول",
        "login_sub": "مرحبًا بك في MetricA",
        "username": "اسم المستخدم",
        "username_ph": "اكتبي اسمك",
        "password": "كلمة المرور",
        "password_ph": "اكتبي كلمة المرور",
        "enter": "دخول",
        "login_warn": "اكتبي اسم المستخدم وكلمة المرور.",
        "welcome_back": "مرحباً بعودتك",

        # لوحة التحكم
        "dash_title": "لوحة التحكم",
        "dash_sub": "نظرة شاملة على أداء الطلاب ونتائج التحليل",
        "kpi_students": "إجمالي الطلاب",
        "kpi_ops": "عمليات التحليل",
        "outliers": "القيم الشاذة",
        "accuracy": "دقة التحليل",
        "start_grades": "ابدأ تحليل الدرجات ←",
        "grade_dist": "توزيع درجات الطلاب",
        "finance_trend": "الاتجاه العام للأداء المالي",
        "possible_outlier": "قيمة شاذة محتملة",
        "recent": "آخر الأنشطة",
        "search_ph": "البحث في النظام...",
        "view_all": "عرض الكل ←",

        # الملفات والتخزين
        "files_title": "📁 الملفات والتخزين",
        "files_sub": "حفظ، تنظيم، استعراض، ومتابعة سعة التخزين لجميع ملفات ومجلدات المنصة",
        "storage_status": "📊 حالة التخزين",
        "storage_desc": "المساحة المستخدمة من السعة المخصصة",
        "storage_usage": "{used:.3f} GB مستخدمة من 10 GB",
        "new_folder": "📁 مجلد جديد",
        "new_folder_desc": "إنشاء مجلد داخل المسار الحالي",
        "create_folder_btn": "➕ إنشاء مجلد",
        "new_folder_label": "اسم المجلد الجديد",
        "confirm_create": "تأكيد الإنشاء",
        "folder_created": "تم إنشاء المجلد '{name}' بنجاح!",
        "enter_folder_name": "الرجاء إدخال اسم المجلد أولاً!",
        "upload_file": "⬆️ رفع ملف جديد",
        "upload_desc": "إضافة ملف إلى المجلد النشط حالياً",
        "choose_file": "اختر ملف",
        "upload_confirm": "رفع الملف وتأكيد",
        "file_uploaded": "✅ تم رفع '{name}' بنجاح!",
        "choose_file_first": "الرجاء اختيار ملف أولاً!",
        "current_path": "📍 المسار الحالي:",
        "root_path": "الرئيسية",
        "go_back": "⬅️ رجوع للخلف",
        "search_label": "بحث",
        "search_files_ph": "🔍 ابحث عن ملف أو مجلد في هذا المسار...",
        "folder_type": "مجلد",
        "file_type": "ملف",
        "my_files": "📂 ملفاتي ومجلداتي",
        "my_files_desc": "استعراض الملفات والمجلدات، التحميل، إعادة التسمية، والحذف",
        "col_name": "اسم العنصر",
        "col_type": "النوع",
        "col_date": "تاريخ التعديل",
        "col_size": "الحجم",
        "col_actions": "الإجراءات",
        "empty_dir": "📂 هذا المجلد فارغ. استخدم خيارات الرفع أو الإنشاء بالأعلى لإضافة محتوى!",

        # الرصد الإلكتروني
        "eg_title": "📝 الرصد الإلكتروني للاختبارات",
        "eg_sub": "ارفعي نموذج توزيع الدرجات، واختاري الدرجات بالنقر لتُضاف تلقائيًا في الجدول وتُصدَّر إلى Excel",
        "exam_type": "نوع الاختبار",
        "student_name": "اسم الطالبة (اختياري)",
        "student_id": "الرقم الجامعي (اختياري)",
        "marked_total": "المجموع المرصود",
        "percentage": "النسبة المئوية",
        "completed_questions": "الأسئلة المرصودة",

        # تحليل القيم الشاذة
        "grades_page_title": "📊 تحليل القيم الشاذة",
        "grades_page_sub": "تحليل إحصائي دقيق للدرجات الأكاديمية باستخدام طريقتي IQR و Z-Score",
        "run_analysis": "تنفيذ التحليل",
        "export_report": "⬇️ تحميل التقرير الإحصائي Excel",

        # الإعدادات
        "settings_title": "الإعدادات",
        "settings_sub": "خصّصي النظام بالطريقة المناسبة لك (تنطبق على جميع صفحات المنصة)",
        "account": "الحساب",
        "appearance": "المظهر",
        "language": "اللغة",
        "light_mode": "☀️ الوضع الفاتح (Light Mode)",
        "dark_mode": "🌙 الوضع الداكن (Dark Mode)",
        "arabic_lang": "🇸🇦 العربية",
        "english_lang": "🇬🇧 English",
    },
    "en": {
        # General & Navigation
        "app_name": "MetricA",
        "app_sub": "Academic Assessment & Outcome Analysis",
        "home": "Home",
        "grades": "Grade Analysis",
        "files": "Files & Data",
        "camera": "Camera & Barcode",
        "settings": "Settings",
        "logout": "Log Out",
        "back": "← Back to Home",
        "save": "Save",
        "cancel": "Cancel",

        # Login & Account
        "login": "Log In",
        "login_sub": "Welcome to MetricA",
        "username": "Username",
        "username_ph": "Enter your name",
        "password": "Password",
        "password_ph": "Enter your password",
        "enter": "Log In",
        "login_warn": "Enter username and password.",
        "welcome_back": "Welcome back",

        # Dashboard
        "dash_title": "Dashboard",
        "dash_sub": "A complete view of student performance and analysis results",
        "kpi_students": "Total students",
        "kpi_ops": "Analysis runs",
        "outliers": "Outliers",
        "accuracy": "Analysis accuracy",
        "start_grades": "Start Grade Analysis ←",
        "grade_dist": "Student grade distribution",
        "finance_trend": "Overall financial performance",
        "possible_outlier": "Possible outlier",
        "recent": "Recent activity",
        "search_ph": "Search the system...",
        "view_all": "← View all",

        # Files & Storage
        "files_title": "📁 Files & Storage",
        "files_sub": "Save, organize, browse, and monitor storage capacity for platform files and folders",
        "storage_status": "📊 Storage Status",
        "storage_desc": "Used space out of allocated capacity",
        "storage_usage": "{used:.3f} GB used of 10 GB",
        "new_folder": "📁 New Folder",
        "new_folder_desc": "Create a folder inside the current path",
        "create_folder_btn": "➕ Create Folder",
        "new_folder_label": "New folder name",
        "confirm_create": "Confirm Create",
        "folder_created": "Folder '{name}' created successfully!",
        "enter_folder_name": "Please enter a folder name first!",
        "upload_file": "⬆️ Upload New File",
        "upload_desc": "Add a file to the active folder",
        "choose_file": "Choose file",
        "upload_confirm": "Upload & Confirm",
        "file_uploaded": "✅ Uploaded '{name}' successfully!",
        "choose_file_first": "Please choose a file first!",
        "current_path": "📍 Current Path:",
        "root_path": "Home",
        "go_back": "⬅️ Go Back",
        "search_label": "Search",
        "search_files_ph": "🔍 Search for a file or folder in this path...",
        "folder_type": "Folder",
        "file_type": "File",
        "my_files": "📂 My Files & Folders",
        "my_files_desc": "Browse files and folders, download, rename, and delete",
        "col_name": "Item Name",
        "col_type": "Type",
        "col_date": "Modified Date",
        "col_size": "Size",
        "col_actions": "Actions",
        "empty_dir": "📂 This folder is empty. Use the upload or create options above to add items!",

        # Electronic Grading
        "eg_title": "📝 Electronic Exam Grading",
        "eg_sub": "Upload the grading scheme, pick marks by click to update the table automatically and export to Excel",
        "exam_type": "Exam Type",
        "student_name": "Student Name (Optional)",
        "student_id": "Student ID (Optional)",
        "marked_total": "Marked Total",
        "percentage": "Percentage",
        "completed_questions": "Graded Questions",

        # Outlier Analysis
        "grades_page_title": "📊 Outlier Analysis",
        "grades_page_sub": "Statistical analysis of academic grades using IQR and Z-Score",
        "run_analysis": "Run Analysis",
        "export_report": "⬇️ Download Statistical Excel Report",

        # Settings
        "settings_title": "Settings",
        "settings_sub": "Customize the system across all pages of the platform",
        "account": "Account",
        "appearance": "Appearance",
        "language": "Language",
        "light_mode": "☀️ Light Mode",
        "dark_mode": "🌙 Dark Mode",
        "arabic_lang": "🇸🇦 العربية",
        "english_lang": "🇬🇧 English",
    },
}


def get_lang() -> str:
    lang = st.session_state.get("language", "ar") if hasattr(st, "session_state") else "ar"
    return "en" if lang == "en" else "ar"


def set_lang(lang: str, rerun: bool = True) -> None:
    st.session_state["language"] = "en" if lang == "en" else "ar"
    if rerun:
        st.rerun()


def t(key: str, **kwargs) -> str:
    lang = get_lang()
    value = TRANSLATIONS.get(lang, {}).get(key)
    if value is None:
        value = TRANSLATIONS["ar"].get(key, key)
    return value.format(**kwargs) if kwargs else value