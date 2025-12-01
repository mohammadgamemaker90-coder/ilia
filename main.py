# main_kivy.py - گالری فرش ایلیا (به‌روزرسانی: نمایش دقیق خصوصیات هر فرش، بدون آدرس عکس، نوشته‌ها سیاه)
from kivy import require
require("2.0.0")

import os
import json
import shutil
from pathlib import Path
from datetime import datetime
import unicodedata

from kivy.app import App
from kivy.lang import Builder
from kivy.core.text import LabelBase
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.filechooser import FileChooserListView
# <--- تغییر: Spinner حذف و ToggleButton اضافه شد
from kivy.uix.togglebutton import ToggleButton
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.properties import DictProperty, StringProperty
from kivy.clock import Clock
from kivy.core.window import Window

# مسیرها
BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "inventory.json"
IMAGES_DIR = BASE_DIR / "images"
ASSETS_DIR = BASE_DIR / "assets"

IMAGES_DIR.mkdir(exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)

# ثبت فونت فارسی (Vazir.ttf را کنار فایل قرار دهید)
if (BASE_DIR / "Vazir.ttf").exists():
    LabelBase.register(name="Vazir", fn_regular=str(BASE_DIR / "Vazir.ttf"))
else:
    print("[warning] Vazir.ttf در پوشهٔ فعلی یافت نشد. لطفاً این فونت را کنار این فایل قرار دهید.")

# تلاش برای وارد کردن ابزارهای شکل‌دهی فارسی
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_SHAPERS = True
except Exception:
    arabic_reshaper = None
    get_display = None
    HAS_SHAPERS = False
    print("[info] بسته‌های شکل‌دهی فارسی نصب نیستند. برای نمایش صحیح فارسی نصب کنید:")
    print("  pip install arabic-reshaper python-bidi")


def reshape_and_bidi(text: str) -> str:
    """اگر بسته‌ها نصب باشند متن را شکل‌دهی و bidi می‌کند؛ در غیر این صورت متنِ خام را برمی‌گرداند."""
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    if HAS_SHAPERS:
        try:
            return get_display(arabic_reshaper.reshape(text))
        except Exception:
            return text
    return text

def normalize_persian_text(text: str) -> str:
    """نرمال‌سازی متن فارسی برای جستجوی دقیق‌تر"""
    if not text:
        return text
    
    # حذف اعراب و نشانه‌های اضافی
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    
    # تبدیل به فرم نرمال‌سازی شده NFKC
    text = unicodedata.normalize('NFKC', text)
    
    # تبدیل ی و ک عربی به فارسی
    text = text.replace('ي', 'ی').replace('ك', 'ک')
    
    # حذف فاصله‌های اضافی
    text = ' '.join(text.split())
    
    return text.lower()

def convert_persian_numbers(text: str) -> str:
    """تبدیل اعداد فارسی به انگلیسی"""
    if not text:
        return text
    
    # تصحیح: اضافه کردن عدد ۸ فارسی که در نسخه قبلی کم بود
    persian_numbers = '۰۱۲۳۴۵۶۷۸۹'
    english_numbers = '0123456789'
    
    # تبدیل اعداد فارسی به انگلیسی
    translation_table = str.maketrans(persian_numbers, english_numbers)
    return text.translate(translation_table)

# ---------------- KV ----------------
KV = '''
<Header@BoxLayout>:
    size_hint_y: None
    height: dp(56)
    padding: dp(8)
    spacing: dp(8)

<MainUI>:
    orientation: 'vertical'
    padding: dp(8)
    spacing: dp(8)

    Header:
        Button:
            id: btn_delete_all
            text: ''
            font_name: 'Vazir'
            size_hint_x: None
            width: dp(100)
            on_release: root.delete_all()

        Label:
            id: lbl_title
            text: ''
            font_name: 'Vazir'
            color: (0, 0, 0, 1)
            bold: True
            halign: 'center'
            valign: 'middle'

        Button:
            id: btn_add
            text: ''
            font_name: 'Vazir'
            size_hint_x: None
            width: dp(100)
            on_release: root.open_add_dialog()

    BoxLayout:
        size_hint_y: None
        height: dp(48)
        spacing: dp(8)

        PersianTextInput:
            id: search_field
            hint_text: ''
            multiline: False
            on_text: root.filter_carpets(self)

        # <--- تغییر: Spinner با ToggleButtons جایگزین شد
        BoxLayout:
            size_hint_x: None
            width: dp(250) # عرض کافی برای سه دکمه
            spacing: dp(2)
            ToggleButton:
                id: btn_filter_name
                text: 'نام'
                font_name: 'Vazir'
                state: 'down' # فعال به طور پیش‌فرض
                # <--- تغییر: این خط برای راست‌چین کردن متن اضافه شد
                halign: 'center'
                size_hint_x: None
                width: dp(80)
            ToggleButton:
                id: btn_filter_price
                text: 'قیمت'
                font_name: 'Vazir'
                state: 'down' # فعال به طور پیش‌فرض
                # <--- تغییر: این خط برای راست‌چین کردن متن اضافه شد
                halign: 'center'
                size_hint_x: None
                width: dp(80)
            ToggleButton:
                id: btn_filter_stock
                text: 'موجودی'
                font_name: 'Vazir'
                state: 'down' # فعال به طور پیش‌فرض
                # <--- تغییر: این خط برای راست‌چین کردن متن اضافه شد
                halign: 'center'
                size_hint_x: None
                width: dp(80)

    ScrollView:
        do_scroll_x: False
        GridLayout:
            id: carpet_list
            cols: 1
            size_hint_y: None
            height: self.minimum_height
            row_default_height: dp(140)
            spacing: dp(8)
            padding: dp(4)
'''

Builder.load_string(KV)

# ---------------- PersianTextInput ----------------
class PersianTextInput(TextInput):
    def __init__(self, logical_text="", **kwargs):
        # اطمینان از اینکه halign راست است و فونت اگر موجود باشد اعمال شود
        kwargs.setdefault('halign', 'right')
        if (BASE_DIR / "Vazir.ttf").exists():
            kwargs.setdefault('font_name', 'Vazir')
        super().__init__(**kwargs)

        # نگهداری متن منطقی (بدون reshape)؛ متن نمایش داده‌شده بعداً تنظیم می‌شود
        self.logical_text = logical_text or ""

        # اگر hint_text دارید آن را شکل‌دهی کنید
        if getattr(self, 'hint_text', None):
            self.hint_text = reshape_and_bidi(self.hint_text)

        # به‌جای تنظیم مستقیم، بعد از یک فریم update_display را صدا می‌زنیم
        # تا از مشکلات زمان‌بندی Kivy جلوگیری شود
        Clock.schedule_once(lambda dt: self.update_display(), 0)

    def update_display(self):
        # متن نمایش داده‌شده را با reshape و bidi تنظیم کن
        self.text = reshape_and_bidi(self.logical_text)
        # نشانگر را در انتها قرار بده
        try:
            self.cursor = (len(self.text), 0)
        except Exception:
            pass

    def insert_text(self, substring, from_undo=False):
        # هنگام وارد کردن کاربر، متن منطقی را به‌روز کن و نمایش را بازسازی کن
        self.logical_text = (self.logical_text or "") + substring
        self.update_display()
        # جلوگیری از رفتار پیش‌فرض TextInput که دوباره متن را اضافه کند
        return

    def do_backspace(self, from_undo=False, mode='bksp'):
        if getattr(self, 'logical_text', ''):
            self.logical_text = self.logical_text[:-1]
            self.update_display()
        return

# ---------------- CarpetCardWidget (چیدمان عمودی برای موبایل) ----------------
class CarpetCardWidget(BoxLayout):
    data = DictProperty()
    image_source = StringProperty('')

    def __init__(self, data, **kwargs):
        # <--- تغییر: چیدمان اصلی عمودی می‌شود
        super().__init__(orientation='vertical', spacing=dp(8), padding=dp(8), **kwargs)
        self.data = data or {}
        # تصویر (موجود یا default)
        path = self.data.get('image_path', '')
        if path and os.path.exists(path):
            self.image_source = path
        else:
            no_img = ASSETS_DIR / 'no_image.png'
            self.image_source = str(no_img) if no_img.exists() else ''
        # <--- تغییر: ارتفاع داینامیک بر اساس محتوا
        self.size_hint_y = None
        self.bind(minimum_height=self.setter('height'))
        self.build_ui()

    def build_ui(self):
        # پس‌زمینهٔ کارت
        self.canvas.before.clear()
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self.bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[10]) # <--- تغییر: شعاع کمتر
        self.bind(pos=self._update_rect, size=self._update_rect)

        # ردیف بالا: تصویر و مشخصات
        top_row = BoxLayout(orientation='horizontal', spacing=dp(10), size_hint_y=None, height=dp(120))

        # تصویر سمت چپ
        img = Image(source=self.image_source, allow_stretch=True, keep_ratio=True, size_hint_x=None, width=dp(100)) # <--- تغییر: عرض کمتر
        top_row.add_widget(img)

        # ستون مشخصات (وسط)
        details = GridLayout(cols=1, spacing=dp(4), size_hint_x=1)

        # ترتیب ترجیحی نمایش فیلدها
        preferred = ['name', 'price', 'stock', 'size', 'tifrangi','taracom','shane','madecity','gens']
        # <--- تغییر: فیلد id را نیز از نمایش مستثنی کنید
        keys_present = [k for k in list(self.data.keys()) if k not in ['image_path', 'id']]
        keys_order = []
        for k in preferred:
            if k in keys_present:
                keys_order.append(k)
        for k in keys_present:
            if k not in keys_order:
                keys_order.append(k)

        labels_map = {
            'name': 'نام', 'price': 'قیمت', 'stock': 'موجودی', 'size': 'اندازه',
            'tifrangi': 'تیف رنگی', 'taracom':'تراکم', 'shane':'شانه',
            'madecity':'شهر ساخت', 'gens':'جنس نخ'
        }

        for key in keys_order:
            raw_val = self.data.get(key, "")
            if key == 'price':
                val = self.format_price(raw_val)
            elif key in ['tifrangi', 'taracom', 'shane', 'madecity', 'gens']:
                val = reshape_and_bidi(str(raw_val))
            else:
                val = str(raw_val) if raw_val not in (None, '') else '-'
            
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(10))
            key_text = labels_map.get(key, key)

            val_lbl = Label(text=reshape_and_bidi(val), font_name='Vazir', size_hint_x=7,
                            halign='right', valign='middle', color=(0,0,0,1), font_size='12sp') # <--- تغییر: فونت کوچکتر
            val_lbl.bind(size=lambda inst, val, lbl=val_lbl: setattr(lbl, 'text_size', (inst.width, None)))
            key_lbl = Label(text=reshape_and_bidi(f"{key_text}:"), font_name='Vazir', size_hint_x=3,
                            halign='right', valign='middle', color=(0,0,0,1), font_size='12sp') # <--- تغییر: فونت کوچکتر
            key_lbl.bind(size=lambda inst, val, lbl=key_lbl: setattr(lbl, 'text_size', (inst.width, None)))

            row.add_widget(val_lbl)
            row.add_widget(key_lbl)
            details.add_widget(row)

        top_row.add_widget(details)
        self.add_widget(top_row)

        # ردیف پایین: دکمه‌ها
        btn_box = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(40), spacing=dp(5)) # <--- تغییر: چیدمان افقی دکمه‌ها
        btn_box.add_widget(Button(text=reshape_and_bidi('ویرایش'), font_name='Vazir', size_hint_x=1,
                                 on_release=lambda x: App.get_running_app().open_edit_dialog(self.data)))
        btn_box.add_widget(Button(text=reshape_and_bidi('حذف'), font_name='Vazir', size_hint_x=1,
                                 on_release=lambda x: App.get_running_app().request_delete_carpet(self.data)))
        btn_box.add_widget(Button(text=reshape_and_bidi('نمایش'), font_name='Vazir', size_hint_x=1,
                                 on_release=lambda x: App.get_running_app().show_full_image(self.data.get('image_path'))))
        self.add_widget(btn_box)

    def _update_rect(self, *args):
        if hasattr(self, 'bg'):
            self.bg.pos = self.pos
            self.bg.size = self.size

    def format_price(self, price_str):
        try:
            num = int(''.join(filter(str.isdigit, str(price_str))))
            return f"{num:,}".replace(',', '٬') + ' تومان'
        except Exception:
            return str(price_str)

# ---------------- Utility: make_rtl_popup ----------------
def make_rtl_popup(content_widget, title_text="", size_hint=(0.6, 0.18)):
    header = Label(text=reshape_and_bidi(title_text), font_name='Vazir', halign='right', valign='middle', size_hint_y=None, height=dp(40))
    header.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width - dp(8), None)))

    root = BoxLayout(orientation='vertical', spacing=dp(6))
    if title_text:
        root.add_widget(header)

    if isinstance(content_widget, Label):
        content_widget.text = reshape_and_bidi(content_widget.text)
        content_widget.font_name = 'Vazir'
        content_widget.halign = 'right'
        content_widget.valign = 'top'
        content_widget.size_hint_y = None
        content_widget.bind(texture_size=lambda inst, ts: setattr(inst, 'height', ts[1]))
        sv = ScrollView(size_hint=(1, 1))
        def _set_text_size(lbl, width):
            lbl.text_size = (max(width - dp(16), dp(10)), None)
        sv.bind(width=lambda s, w: _set_text_size(content_widget, w))
        sv.add_widget(content_widget)
        root.add_widget(sv)
    else:
        root.add_widget(content_widget)

    p = Popup(title='', content=root, size_hint=size_hint)
    p.open()
    return p

# ---------------- App ----------------
# <--- تغییر: متد __init__ به کلاس MainUI اضافه شد برای تنظیم پس‌زمینه
class MainUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # <--- تغییر: مسیر عکس پس‌زمینه
        background_path = ASSETS_DIR / 'background.png'
        if background_path.exists():
            with self.canvas.before:
                # تصویر پس‌زمینه را رسم کن
                self.bg_rect = Rectangle(source=str(background_path), pos=self.pos, size=self.size)
            # هر زمان که اندازه یا موقعیت ویجت اصلی تغییر کرد، پس‌زمینه را به‌روز کن
            self.bind(pos=self.update_bg_rect, size=self.update_bg_rect)
        else:
            print(f"[warning] Background image not found at {background_path}")

    def update_bg_rect(self, instance, value):
        # این متد پس‌زمینه را مطابق با اندازه ویجت اصلی به‌روز می‌کند
        if hasattr(self, 'bg_rect'):
            self.bg_rect.pos = instance.pos
            self.bg_rect.size = instance.size

    def delete_all(self): App.get_running_app().delete_all()
    def open_add_dialog(self): App.get_running_app().open_add_dialog()
    def filter_carpets(self, widget_or_text): App.get_running_app().filter_carpets(widget_or_text)

class GalleryElyaApp(App):
    def build(self):
        # <--- تغییر: این خط برنامه را تمام صفحه می‌کند
        Window.fullscreen = 'auto'
        
        self.title = 'گالری فرش ایلیا'
        # <--- تغییر: دیکشنری field_mapping دیگر لازم نیست
        return MainUI()

    def on_start(self):
        try:
            self.root.ids.lbl_title.text = reshape_and_bidi('گالری فرش ایلیا')
            self.root.ids.btn_add.text = reshape_and_bidi('افزودن')
            self.root.ids.btn_delete_all.text = reshape_and_bidi('حذف همه')
            
            # <--- تغییر: تنظیم دکمه‌های فیلتر به جای Spinner
            self.root.ids.btn_filter_name.text = reshape_and_bidi('نام')
            self.root.ids.btn_filter_price.text = reshape_and_bidi('قیمت')
            self.root.ids.btn_filter_stock.text = reshape_and_bidi('موجودی')
            self.root.ids.btn_filter_name.state = 'down'
            self.root.ids.btn_filter_price.state = 'down'
            self.root.ids.btn_filter_stock.state = 'down'

            if hasattr(self.root.ids.search_field, 'hint_text'):
                self.root.ids.search_field.hint_text = reshape_and_bidi('جستجو...')
        except Exception:
            pass

        self.load_data()
        self.refresh_list()

    # ذخیره / بارگذاری
    def load_data(self):
        if DATA_FILE.exists():
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self.carpets = data
                elif isinstance(data, dict):
                    self.carpets = data.get('carpets', [])
                else:
                    self.carpets = []
                for c in self.carpets:
                    if isinstance(c, dict) and 'id' not in c:
                        c['id'] = str(datetime.now().timestamp())
            except Exception as e:
                print('Error loading data:', e)
                self.carpets = []
        else:
            self.carpets = []
            self.save_data()

    def save_data(self):
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump({'carpets': self.carpets}, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print('Error saving data:', e)

    # لیست
    def refresh_list(self, filtered=None):
        try:
            container = self.root.ids.carpet_list
        except Exception:
            container = getattr(self.root, 'ids', {}).get('carpet_list', None)
        if container is None:
            print('[warning] carpet_list widget not found')
            return
        container.clear_widgets()
        items_to_show = filtered if filtered is not None else self.carpets
        for carpet in items_to_show:
            if not isinstance(carpet, dict):
                continue
            container.add_widget(CarpetCardWidget(carpet))

    # <--- تغییر: متد فیلتر کردن برای کار با ToggleButtons بازنویسی شد
    def filter_carpets(self, widget_or_text):
        term = ""
        try:
            if hasattr(widget_or_text, 'logical_text'):
                term = widget_or_text.logical_text
            elif hasattr(widget_or_text, 'text'):
                term = widget_or_text.text
            else:
                term = str(widget_or_text)
        except Exception:
            term = str(widget_or_text)

        term = (term or '').strip()
        if not term:
            self.refresh_list(); return
            
        # دریافت لیست فیلدهای فعال از دکمه‌ها
        active_fields = []
        if self.root.ids.btn_filter_name.state == 'down':
            active_fields.append('name')
        if self.root.ids.btn_filter_price.state == 'down':
            active_fields.append('price')
        if self.root.ids.btn_filter_stock.state == 'down':
            active_fields.append('stock')

        if not active_fields:
            self.refresh_list([]) # اگر هیچ فیلتری فعال نبود، چیزی نشان نده
            return
            
        filtered = []
        for c in self.carpets:
            if not isinstance(c, dict):
                continue
            
            is_match = False
            for field_name in active_fields:
                field_value = str(c.get(field_name, ''))
                
                if field_name in ['price', 'stock']:
                    search_term = convert_persian_numbers(term)
                    field_value = convert_persian_numbers(field_value)
                else:
                    search_term = normalize_persian_text(term)
                    field_value = normalize_persian_text(field_value)
                
                if search_term in field_value:
                    is_match = True
                    break # اگر در یک فیلد پیدا شد، به سراغ آیتم بعدی برو
                    
            if is_match:
                filtered.append(c)
                
        self.refresh_list(filtered)

    # اعلان‌ها و نمایش تصویر
    def show_message(self, text, title=''):
        lbl = Label(text=text)
        return make_rtl_popup(lbl, title_text=title, size_hint=(0.7, 0.2))

    def show_full_image(self, path):
        if not path or not os.path.exists(path):
            return self.show_message('تصویری موجود نیست', title='هشدار')
        img = Image(source=path, allow_stretch=True, keep_ratio=True)
        return make_rtl_popup(img, title_text='تصویر فرش', size_hint=(0.95, 0.9))

    # افزودن / ویرایش
    def open_add_dialog(self):
        self._open_edit_popup({})

    def open_edit_dialog(self, carpet):
        self._open_edit_popup(carpet)

    def _open_edit_popup(self, carpet):
        is_edit = bool(carpet)
        title_raw = 'ویرایش فرش' if is_edit else 'افزودن فرش جدید'

        layout = BoxLayout(orientation='vertical', spacing=dp(1), padding=dp(1))

        ti_name = PersianTextInput(logical_text=carpet.get('name',''), hint_text=('نام فرش *'), font_name='Vazir', multiline=False)
        ti_price = PersianTextInput(text=str(carpet.get('price','')), hint_text=('قیمت (تومان) *'), font_name='Vazir', multiline=False, input_filter='int')
        ti_stock = PersianTextInput(text=str(carpet.get('stock','')), hint_text=('موجودی *'), font_name='Vazir', multiline=False, input_filter='int')
        ti_size = PersianTextInput(logical_text=carpet.get('tifrangi',''), hint_text=('اندازه (مثلاً ۱۲ متری) *'), font_name='Vazir', multiline=False)
        ti_tifrangi = PersianTextInput(logical_text=carpet.get('size',''), hint_text=('تیف رنگی*'), font_name='Vazir', multiline=False)
        ti_image = PersianTextInput(text=carpet.get('image_path',''), hint_text=('مسیر عکس'), font_name='Vazir', readonly=True)
        ti_taracom = PersianTextInput(logical_text=carpet.get('taracom',''), hint_text=('تراکم'), font_name='Vazir', multiline=False)
        ti_shane = PersianTextInput(logical_text=carpet.get('shane',''), hint_text=('شانه'), font_name='Vazir', multiline=False)
        ti_madecity = PersianTextInput(logical_text=carpet.get('madecity',''), hint_text=('شهر ساخت'), font_name='Vazir', multiline=False)
        ti_gens = PersianTextInput(logical_text=carpet.get('gens',''), hint_text=('جنس نخ'), font_name='Vazir', multiline=False)

        layout.add_widget(ti_name)
        layout.add_widget(ti_price)
        layout.add_widget(ti_stock)
        layout.add_widget(ti_size)
        layout.add_widget(ti_tifrangi)
        layout.add_widget(ti_image)
        layout.add_widget(ti_taracom)
        layout.add_widget(ti_shane)
        layout.add_widget(ti_madecity)
        layout.add_widget(ti_gens)


        btn_box = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_choose = Button(text=reshape_and_bidi('انتخاب عکس'), font_name='Vazir', on_release=lambda x: self._open_filechooser(ti_image))
        btn_cancel = Button(text=reshape_and_bidi('لغو'), font_name='Vazir')
        btn_save = Button(text=reshape_and_bidi('ذخیره'), font_name='Vazir')
        btn_box.add_widget(btn_choose)
        btn_box.add_widget(btn_cancel)
        btn_box.add_widget(btn_save)
        layout.add_widget(btn_box)

        popup = make_rtl_popup(layout, title_text=title_raw, size_hint=(0.9, 0.8))

        def on_cancel(_):
            popup.dismiss()

        def on_save(_):
            name_val = getattr(ti_name, 'logical_text', ti_name.text)
            size_val = getattr(ti_size, 'logical_text', ti_size.text)
            if not name_val.strip():
                self.show_message('نام فرش الزامی است', title='خطا'); return
            if not ti_price.text.strip():
                self.show_message('قیمت الزامی است', title='خطا'); return
            if not ti_stock.text.strip():
                self.show_message('موجودی الزامی است', title='خطا'); return
            # <--- تغییر: رفع اشتباه در اعتبارسنجی
            if not ti_tifrangi.text.strip():
                self.show_message('تیف رنگی الزامی است', title='خطا'); return
            try:
                stock_val = int(ti_stock.text.strip())
            except Exception:
                self.show_message('مقدار موجودی باید عدد باشد', title='خطا'); return

            data = {
                'name': name_val.strip(),
                'price': ti_price.text.strip(),
                'stock': stock_val,
                'size': size_val.strip(),
                'tifrangi':ti_tifrangi.text.strip(),
                'taracom':ti_taracom.text.strip(),
                'shane' :ti_shane.text.strip(),
                'madecity' :ti_madecity.text.strip(),
                'gens' :ti_gens.text.strip(),
                'image_path': ti_image.text.strip() or ''
            }
            if not is_edit:
                data['id'] = str(datetime.now().timestamp())
                self.carpets.append(data)
                self.show_message('فرش با موفقیت اضافه شد', title='موفق')
            else:
                for c in self.carpets:
                    if c.get('id') == carpet.get('id'):
                        c.update(data); break
                self.show_message('فرش با موفقیت ویرایش شد', title='موفق')

            self.save_data()
            self.refresh_list()
            popup.dismiss()

        btn_cancel.bind(on_release=on_cancel)
        btn_save.bind(on_release=on_save)

    def _open_filechooser(self, target_textinput):
        fc = FileChooserListView(path=str(BASE_DIR), filters=['*.png','*.jpg','*.jpeg'])
        box = BoxLayout(orientation='vertical')
        box.add_widget(fc)
        btn_box = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        btn_select = Button(text=reshape_and_bidi('انتخاب'), font_name='Vazir')
        btn_cancel = Button(text=reshape_and_bidi('لغو'), font_name='Vazir')
        btn_box.add_widget(btn_select)
        btn_box.add_widget(btn_cancel)
        box.add_widget(btn_box)

        popup = make_rtl_popup(box, title_text='انتخاب عکس', size_hint=(0.9, 0.9))

        def on_cancel(_):
            popup.dismiss()

        def on_select(_):
            if fc.selection:
                src = fc.selection[0]
                ext = Path(src).suffix.lower()
                dst = IMAGES_DIR / f"carpet_{datetime.now().timestamp()}{ext}"
                try:
                    shutil.copy(src, dst)
                    target_textinput.text = str(dst)
                    self.show_message('عکس انتخاب شد', title='موفق')
                except Exception as e:
                    print('Error copying image:', e)
                    self.show_message('خطا در کپی عکس', title='خطا')
            popup.dismiss()

        btn_cancel.bind(on_release=on_cancel)
        btn_select.bind(on_release=on_select)

    def request_delete_carpet(self, carpet):
        try:
            stock = int(carpet.get('stock', 0))
        except Exception:
            try:
                stock = int(str(carpet.get('stock','0')).strip())
            except Exception:
                stock = 0

        if stock <= 1:
            content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(8))
            content.add_widget(Label(text=reshape_and_bidi('آیا مطمئن هستید که می‌خواهید این فرش را حذف کنید؟'), font_name='Vazir', halign='right'))
            btns = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            btn_yes = Button(text=reshape_and_bidi('بله'), font_name='Vazir')
            btn_no = Button(text=reshape_and_bidi('خیر'), font_name='Vazir')
            btns.add_widget(btn_no)
            btns.add_widget(btn_yes)
            content.add_widget(btns)
            p = Popup(title='', content=content, size_hint=(0.7, 0.25))
            def _do_no(_): p.dismiss()
            def _do_yes(_):
                p.dismiss()
                self.delete_carpet(carpet)
            btn_no.bind(on_release=_do_no)
            btn_yes.bind(on_release=_do_yes)
            p.open()
            return

        layout = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(8))
        layout.add_widget(Label(text=reshape_and_bidi(f"تعداد موجود است: {stock}\nلطفاً تعداد موردنظر برای کم کردن وارد کنید:"), font_name='Vazir', halign='right'))
        ti_amount = PersianTextInput(text='1', hint_text='تعداد (عدد)', font_name='Vazir', multiline=False, input_filter='int')
        layout.add_widget(ti_amount)
        btns = BoxLayout(size_hint_y=None, height=dp(35), spacing=dp(2))
        btn_cancel = Button(text=reshape_and_bidi('لغو'), font_name='Vazir')
        btn_remove = Button(text=reshape_and_bidi('کسر/حذف'), font_name='Vazir')
        btns.add_widget(btn_cancel)
        btns.add_widget(btn_remove)
        layout.add_widget(btns)
        
        popup = make_rtl_popup(layout, title_text='کاهش موجودی', size_hint=(0.8, 0.35))

        def _on_cancel(_):
            popup.dismiss()

        def _on_remove(_):
            amt_str = getattr(ti_amount, 'logical_text', ti_amount.text).strip()
            try:
                amt = int(amt_str) if amt_str else 0
            except Exception:
                self.show_message('عدد نامعتبر است', title='خطا')
                return
            if amt <= 0:
                self.show_message('لطفاً عددی بزرگتر از صفر وارد کنید', title='خطا')
                return
            if amt >= stock:
                self.delete_carpet(carpet)
                popup.dismiss()
                return
            for c in self.carpets:
                if c.get('id') == carpet.get('id'):
                    try:
                        c['stock'] = int(c.get('stock', 0)) - amt
                    except Exception:
                        c['stock'] = max(0, stock - amt)
                    break
            self.save_data()
            self.refresh_list()
            self.show_message(f'موجودی به‌روزرسانی شد. تعداد باقی‌مانده: {max(0, stock-amt)}', title='موفق')
            popup.dismiss()

        btn_cancel.bind(on_release=_on_cancel)
        btn_remove.bind(on_release=_on_remove)

    def delete_carpet(self, carpet):
        cid = carpet.get('id') if isinstance(carpet, dict) else None
        if cid is None:
            self.show_message('خطا در حذف فرش', title='خطا'); return
        
        # حذف عکس مرتبط اگر وجود داشته باشد
        for c in self.carpets:
            if c.get('id') == cid:
                image_path = c.get('image_path')
                if image_path and os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except Exception as e:
                        print(f'Error deleting image: {e}')
                break
        
        self.carpets = [c for c in self.carpets if c.get('id') != cid]
        self.save_data()
        self.refresh_list()
        self.show_message('فرش حذف شد', title='موفق')

    def delete_all(self):
        # حذف تمام عکس‌های مرتبط
        for c in self.carpets:
            image_path = c.get('image_path')
            if image_path and os.path.exists(image_path):
                try:
                    os.remove(image_path)
                except Exception as e:
                    print(f'Error deleting image: {e}')
        
        self.carpets = []
        self.save_data()
        self.refresh_list()
        self.show_message('همه فرش‌ها حذف شدند', title='موفق')

if __name__ == "__main__":
    GalleryElyaApp().run()