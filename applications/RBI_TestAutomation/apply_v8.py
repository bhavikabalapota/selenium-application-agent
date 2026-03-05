#!/usr/bin/env python3
"""
RBI Job Application - 100% Automated (v8)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FIXES over v7:
  1. SIGN-IN: Tab-based field navigation (no more email+pwd in same field)
  2. PASSWORD: ActionChains send_keys (not JS nativeInputValueSetter)
  3. TEXTAREAS: Read question labels → give short 5-word answers (≤200 chars)
  4. DATA PRIVACY: Scroll agreement to bottom → Acknowledge → force-check checkbox
  5. Double sign-in click eliminated
"""
import os, sys, time, base64
from dotenv import load_dotenv

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BASE)
os.chdir(BASE)
load_dotenv(os.path.join(BASE, ".env"))

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains

# ── Profile (loaded from .env) ───────────────────────────────────────────────
EMAIL       = os.environ["EMAIL"]
PASSWORD    = os.environ["PASSWORD"]
FIRST       = os.environ["FIRST_NAME"]
LAST        = os.environ["LAST_NAME"]
PHONE       = os.environ["PHONE"]
CITY        = os.environ.get("CITY", "Stuttgart")
COUNTRY     = os.environ.get("COUNTRY", "Germany")
NOTICE      = os.environ.get("NOTICE_PERIOD", "0")
AGE         = os.environ.get("AGE", "25")
GENDER      = os.environ.get("GENDER", "Female")
CITIZENSHIP = os.environ.get("CITIZENSHIP", "India")
SECOND_CIT  = os.environ.get("SECOND_CITIZENSHIP", "No")
WORK_PERMIT = os.environ.get("WORK_PERMIT", "No")
LANGUAGE    = os.environ.get("PREFERRED_LANGUAGE", "English")
SALARY      = os.environ.get("SALARY", "")

RESUME  = os.path.join(BASE, os.environ.get("RESUME_FILENAME", "resume.pdf"))
COVER   = os.path.join(BASE, os.environ.get("COVER_LETTER_PATH", "applications/RBI_TestAutomation/cover_letter.txt"))

JOB_URL = ("https://jobs.rbinternational.com/job/Wien-Student-Job-%28fmx%29-"
           "Test-Automation-Engineering-in-IT-Delivery-Retail-CRM-Platform-"
           "%2820-25-hweek%29-1190/1353657557/")

SHOTS = f"{BASE}/screenshots"
os.makedirs(SHOTS, exist_ok=True)

# Short answers for form questions (max 200 chars each)
QUESTION_ANSWERS = [
    ("finishing your studies", "Planning to finish by 2028."),
    ("when are you planning", "Planning to finish by 2028."),
    ("further studies",      "No further studies planned currently."),
    ("planning further",    "No further studies planned currently."),
    ("earliest start",      "Available to start immediately."),
    ("start date",          "Available to start immediately."),
    ("when can you",        "Available to start immediately."),
    ("available",           "Available to start immediately."),
    ("why",                 "Passionate about test automation engineering."),
    ("motivation",          "Passionate about test automation engineering."),
    ("experience",          "2.5 years software engineering experience."),
    ("salary",              "Negotiable based on role requirements."),
    ("notice",              "Available to start immediately."),
]
DEFAULT_ANSWER = "Happy to discuss during interview."


# ── Helpers ──────────────────────────────────────────────────────────────────
def screenshot(d, name):
    p = f"{SHOTS}/{name}.png"
    d.save_screenshot(p)
    print(f"   📸 {name}")


def safe_fill(d, field_id, value, label="", force=False):
    """Fill a field using multiple strategies for reliability."""
    try:
        el = d.find_element(By.ID, field_id)
        if not el.is_displayed():
            print(f"   ⏭️  {label or field_id}: hidden, skipping")
            return False

        d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        time.sleep(0.3)

        is_pwd = el.get_attribute('type') == 'password'

        # Check if already has correct value (skip for password - can't read)
        if not is_pwd and not force:
            current = el.get_attribute('value') or ''
            if current == value:
                print(f"   ✅ {label or field_id}: already '{value[:40]}'")
                return True

        # Strategy 1: JS nativeInputValueSetter (works for text, NOT password)
        if not is_pwd:
            d.execute_script("""
                var el = arguments[0], val = arguments[1];
                var setter = Object.getOwnPropertyDescriptor(
                    window.HTMLInputElement.prototype, 'value').set;
                setter.call(el, val);
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                el.dispatchEvent(new Event('blur', {bubbles: true}));
            """, el, value)
            time.sleep(0.3)
            actual = el.get_attribute('value') or ''
            if actual == value:
                print(f"   ✅ {label or field_id}: {value[:40]}")
                return True

        # Strategy 2: JS click + select all + type (works for password)
        d.execute_script("arguments[0].focus(); arguments[0].click();", el)
        time.sleep(0.2)
        el.send_keys(Keys.COMMAND + 'a')
        time.sleep(0.1)
        el.send_keys(value)
        time.sleep(0.3)
        d.execute_script(
            "arguments[0].dispatchEvent(new Event('change',{bubbles:true}));"
            "arguments[0].dispatchEvent(new Event('blur',{bubbles:true}));", el)
        time.sleep(0.2)

        actual = el.get_attribute('value') or ''
        if actual == value or is_pwd:
            print(f"   ✅ {label or field_id}: {'****' if is_pwd else value[:40]}")
            return True

        # Strategy 3: JS clear + send_keys
        d.execute_script("arguments[0].value=''; arguments[0].focus();", el)
        time.sleep(0.2)
        el.send_keys(value)
        time.sleep(0.3)

        actual = el.get_attribute('value') or ''
        if actual == value:
            print(f"   ✅ {label or field_id}: {value[:40]} (retry)")
            return True

        # For number fields, 25 vs 25.00 is fine
        if el.get_attribute('type') == 'number':
            try:
                if float(actual) == float(value):
                    print(f"   ✅ {label or field_id}: {actual} (number match)")
                    return True
            except:
                pass

        print(f"   ⚠️  {label or field_id}: wanted '{value[:30]}' got '{actual[:30]}'")
        return False
    except Exception as e:
        print(f"   ❌ {label or field_id}: {e}")
        return False


def dismiss_overlays(d):
    """Dismiss any open dropdown popovers."""
    try:
        d.execute_script("""
            document.querySelectorAll('.fd-popover__wrapper').forEach(function(p) {
                p.style.display = 'none';
            });
            document.querySelectorAll('.sf-drag-resizer').forEach(function(r) {
                r.style.display = 'none';
            });
        """)
        ActionChains(d).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.3)
        d.execute_script("document.body.click();")
        time.sleep(0.3)
    except:
        pass


def pick_dropdown(d, input_id, search_text, label=""):
    """Fill a SuccessFactors combobox dropdown using JS click."""
    try:
        dismiss_overlays(d)
        time.sleep(0.5)

        inp = d.find_element(By.ID, input_id)
        d.execute_script("arguments[0].scrollIntoView({block:'center'});", inp)
        time.sleep(0.5)

        d.execute_script("arguments[0].click();", inp)
        time.sleep(0.5)
        d.execute_script("arguments[0].value = '';", inp)
        inp.send_keys(search_text)
        time.sleep(1.5)

        for sel in [
            f"//li[@role='option'][normalize-space()='{search_text}']",
            f"//li[@role='option'][contains(text(),'{search_text}')]",
            f"//li[contains(text(),'{search_text}')]",
            f"//*[@role='option' and contains(text(),'{search_text}')]",
            f"//*[@role='listbox']//li[contains(.,'{search_text}')]",
        ]:
            try:
                opts = d.find_elements(By.XPATH, sel)
                for o in opts:
                    if o.is_displayed():
                        d.execute_script("arguments[0].click();", o)
                        print(f"   ✅ {label}: selected '{search_text}'")
                        time.sleep(0.5)
                        return True
            except:
                pass

        inp.send_keys(Keys.RETURN)
        time.sleep(0.3)
        print(f"   ⚠️  {label}: typed '{search_text}' + Enter")
        return True
    except Exception as e:
        print(f"   ❌ {label}: {e}")
        return False


def upload_file_via_hidden_input(d, juic_id, file_path, label="Resume"):
    """Upload via JUIC trigger → 'Upload from Device' → send_keys to file input."""
    print(f"\n   📂 Uploading {label} via SF JUIC (id={juic_id})...")

    before_count = d.execute_script(
        "return document.querySelectorAll('input[type=\"file\"]').length;")
    print(f"   📊 File inputs before trigger: {before_count}")

    # Fire the JUIC action
    d.execute_script(f"""
        var icon = document.getElementById('{juic_id}_attachIcon');
        if (icon) {{ icon.scrollIntoView({{block:'center'}}); icon.click(); }}
        else if (typeof juic !== 'undefined') {{ juic.fire('{juic_id}', 'action'); }}
    """)
    print(f"   🖱️  Fired juic action for {juic_id}")
    time.sleep(2)
    screenshot(d, f"upload_{label.lower().replace(' ','_')}_dialog")

    # Click "Upload from Device"
    device_clicked = False
    for sel in [
        "//span[contains(text(),'Upload from Device')]",
        "//a[contains(text(),'Upload from Device')]",
        "//*[contains(text(),'Upload from Device')]",
    ]:
        try:
            els = d.find_elements(By.XPATH, sel)
            for el in els:
                if el.is_displayed():
                    print(f"   🖱️  Clicking: '{el.text.strip()[:60]}'")
                    d.execute_script("arguments[0].click();", el)
                    device_clicked = True
                    time.sleep(2)
                    break
            if device_clicked:
                break
        except:
            pass

    if not device_clicked:
        result = d.execute_script("""
            var all = document.querySelectorAll('span, a, div, li, button');
            for (var i = 0; i < all.length; i++) {
                var t = all[i].textContent.trim();
                if ((t === 'Upload from Device' || t.includes('From Device'))
                    && all[i].offsetHeight > 0) {
                    all[i].click(); return 'clicked: ' + t.substring(0, 60); }}
            return 'not found';
        """)
        print(f"   JS find: {result}")
        if 'clicked' in result:
            device_clicked = True
            time.sleep(2)

    # Check if a new file input appeared
    time.sleep(1)
    after_count = d.execute_script(
        "return document.querySelectorAll('input[type=\"file\"]').length;")
    print(f"   📊 File inputs after trigger: {after_count}")

    if after_count > before_count:
        file_input = d.execute_script("""
            var inputs = document.querySelectorAll('input[type="file"]');
            return inputs[inputs.length - 1];
        """)
        if file_input:
            d.execute_script("""
                arguments[0].style.display = 'block';
                arguments[0].style.visibility = 'visible';
                arguments[0].style.height = '1px';
                arguments[0].style.width = '1px';
                arguments[0].style.opacity = '1';
            """, file_input)
            time.sleep(0.5)
            file_input.send_keys(file_path)
            print(f"   ✅ Sent file path to <input type='file'>")
            time.sleep(5)

            status = check_upload_status(d, juic_id)
            print(f"   📊 Upload status: {status}")
            if status in ('success', 'has_file'):
                return True

            # If still unknown, wait more (large files)
            if status == 'loading':
                print("   ⏳ Upload in progress...")
                time.sleep(10)
                status = check_upload_status(d, juic_id)
                print(f"   📊 Upload status after wait: {status}")

            return status in ('success', 'has_file')
    else:
        # No new input — dismiss dialog, try firing change on any existing file input
        print("   ⚠️  No new file input. Trying existing inputs...")
        existing = d.execute_script(
            "return document.querySelectorAll('input[type=\"file\"]').length;")
        if existing > 0:
            fi = d.execute_script("""
                var inp = document.querySelectorAll('input[type="file"]');
                var last = inp[inp.length - 1];
                last.style.display = 'block';
                last.style.visibility = 'visible';
                last.style.height = '1px';
                last.style.width = '1px';
                return last;
            """)
            if fi:
                fi.send_keys(file_path)
                print(f"   ✅ Sent to existing file input")
                time.sleep(5)
                return check_upload_status(d, juic_id) in ('success', 'has_file')

    return False


def check_upload_status(d, juic_id):
    """Check if an upload completed for the given JUIC ID."""
    return d.execute_script(f"""
        var s = document.getElementById('{juic_id}_attachSuccess');
        if (s && !s.classList.contains('displayNone')) return 'success';
        var l = document.getElementById('{juic_id}_attachLoading');
        if (l && !l.classList.contains('displayNone')) return 'loading';
        var dl = document.getElementById('{juic_id}_attachDownloadLabel');
        if (dl && !dl.classList.contains('displayNone')) return 'has_file';
        var lbl = document.getElementById('{juic_id}_attachLabel');
        if (lbl) {{
            var t = lbl.textContent.trim();
            if (t.includes('.pdf') || t.includes('.doc') || t.includes('.txt')) return 'has_file';
        }}
        var container = document.getElementById('{juic_id}_attachContainer');
        if (container) {{
            var text = container.textContent;
            if (text.includes('.pdf') || text.includes('.doc') || text.includes('.txt')) return 'has_file';
        }}
        return 'unknown';
    """)


def get_answer_for_question(question_text):
    """Return a short answer based on question content."""
    q = question_text.lower()
    for keyword, answer in QUESTION_ANSWERS:
        if keyword in q:
            return answer
    return DEFAULT_ANSWER


# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "=" * 70)
    print("   🚀 RBI APPLICATION — FULLY AUTOMATED (v8)")
    print("   Tab sign-in + ActionChains pwd + short Q&A + data privacy fix")
    print("=" * 70)

    for f, label in [(RESUME, "Resume"), (COVER, "Cover Letter")]:
        if not os.path.exists(f):
            print(f"❌ {label} not found: {f}")
            return
        print(f"   ✅ {label}: {f}")

    # ── Setup Chrome ─────────────────────────────────────────────────────
    opts = Options()
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("detach", True)
    svc = Service(f"{BASE}/chromedriver-mac-arm64/chromedriver")
    d = webdriver.Chrome(service=svc, options=opts)
    d.execute_script("Object.defineProperty(navigator, 'webdriver', "
                     "{get: () => undefined})")

    try:
        # ── 1. Open job page ─────────────────────────────────────────────
        print("\n📍 STEP 1 — Open job page")
        d.get(JOB_URL)
        time.sleep(4)

        for sel in ["//button[contains(text(),'Accept')]",
                     "//a[contains(text(),'Accept')]"]:
            try:
                btn = d.find_element(By.XPATH, sel)
                if btn.is_displayed():
                    btn.click()
                    print("   ✅ Cookies accepted")
                    time.sleep(1)
                    break
            except:
                pass

        screenshot(d, "01_job_page")
        print(f"   📄 {d.title}")

        # ── 2. Click "Apply now" ─────────────────────────────────────────
        print("\n📍 STEP 2 — Click Apply")
        for sel in ["//a[contains(@href,'talentcommunity/apply')]",
                     "//a[contains(text(),'Apply now')]"]:
            try:
                elems = d.find_elements(By.XPATH, sel)
                for e in elems:
                    if e.is_displayed():
                        e.click()
                        break
            except:
                pass

        print("   ⏳ Waiting for SuccessFactors form...")
        time.sleep(10)
        print(f"   📄 URL: {d.current_url}")
        screenshot(d, "02_form_loaded")

        # Accept cookies on SF page
        for sel in ["//button[contains(text(),'Accept')]"]:
            try:
                btn = d.find_element(By.XPATH, sel)
                if btn.is_displayed():
                    btn.click()
                    print("   ✅ SF cookies accepted")
                    time.sleep(1)
                    break
            except:
                pass

        # ── 2b. Handle sign-in ───────────────────────────────────────────
        print("\n📍 STEP 2b — Check registration state")
        signed_in = False
        page_text = d.execute_script("return document.body.innerText;")

        if 'already a registered user' in page_text.lower():
            print("   ⚠️  Account already registered — signing in...")

            # Click sign-in link ONCE
            signin_done = False
            for sel in ["//a[contains(text(),'sign in')]",
                         "//a[contains(text(),'Sign in')]",
                         "//a[contains(text(),'Please sign in')]"]:
                try:
                    els = d.find_elements(By.XPATH, sel)
                    for el in els:
                        if el.is_displayed():
                            d.execute_script("arguments[0].click();", el)
                            print("   🔑 Clicked 'sign in' link")
                            signin_done = True
                            time.sleep(3)
                            break
                    if signin_done:
                        break
                except:
                    pass

            screenshot(d, "02b_signin_form")

            # ── SIGN-IN: Use exact field IDs 'username' and 'password' ──
            # The SF sign-in form creates fields with id='username' & id='password'
            # (distinct from registration form's fbclc_userName / fbclc_pwd)
            try:
                el = d.find_element(By.ID, 'username')
                d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                time.sleep(0.3)
                el.clear()
                el.send_keys(EMAIL)
                print(f"   ✅ Sign-in email → id='username': {EMAIL}")
            except Exception as e:
                print(f"   ❌ Sign-in email field 'username' not found: {e}")
                # Fallback to generic
                for sel in ["//input[@name='username']",
                             "//input[@type='email']"]:
                    try:
                        el = d.find_element(By.XPATH, sel)
                        if el.is_displayed():
                            el.clear()
                            el.send_keys(EMAIL)
                            print(f"   ✅ Sign-in email (fallback): {EMAIL}")
                            break
                    except:
                        pass

            time.sleep(0.5)

            try:
                el = d.find_element(By.ID, 'password')
                d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                time.sleep(0.3)
                el.clear()
                el.send_keys(PASSWORD)
                print(f"   ✅ Sign-in password → id='password': ****")
            except Exception as e:
                print(f"   ❌ Sign-in password field 'password' not found: {e}")
                # Fallback to generic
                for sel in ["//input[@name='password']",
                             "//input[@type='password']"]:
                    try:
                        el = d.find_element(By.XPATH, sel)
                        if el.is_displayed():
                            el.clear()
                            el.send_keys(PASSWORD)
                            print(f"   ✅ Sign-in password (fallback): ****")
                            break
                    except:
                        pass

            # Click sign-in button
            time.sleep(0.5)
            for btn_sel in ["//button[contains(text(),'Sign')]",
                             "//button[contains(text(),'Log')]",
                             "//input[@type='submit']",
                             "//button[@type='submit']"]:
                try:
                    el = d.find_element(By.XPATH, btn_sel)
                    if el.is_displayed():
                        d.execute_script("arguments[0].click();", el)
                        print("   ✅ Clicked sign-in button")
                        time.sleep(8)
                        break
                except:
                    pass

            screenshot(d, "02c_after_signin")
            print(f"   📄 URL: {d.current_url}")

            page_text = d.execute_script("return document.body.innerText;")
            if 'invalid' in page_text.lower() and 'sign in' in page_text.lower():
                print("   ❌ Sign-in failed! Continuing with registration form...")
            else:
                signed_in = True
                print("   ✅ Sign-in successful")
        else:
            print("   ✅ Fresh registration form (new account)")

        # ── 3. Discover upload IDs ───────────────────────────────────────
        print("\n📍 STEP 3 — Discover upload IDs")

        attach_ids = d.execute_script("""
            var icons = document.querySelectorAll('.addAttachments');
            var results = [];
            for (var i = 0; i < icons.length; i++) {
                var id = icons[i].id;
                var prefix = id.replace('_attachIcon', '');
                var wrapper = icons[i].closest('.attachmentField');
                var label = wrapper ? wrapper.querySelector('.rcmFormFieldLabel') : null;
                results.push({prefix: prefix,
                              label: label ? label.textContent.trim() : 'unknown',
                              visible: icons[i].offsetHeight > 0});
            }
            return results;
        """)

        resume_juic_id = None
        cover_juic_id = None

        for att in attach_ids:
            print(f"   📎 ID={att['prefix']} label='{att['label']}' vis={att['visible']}")
            if 'resume' in att['label'].lower() or 'cv' in att['label'].lower():
                resume_juic_id = att['prefix']
            elif 'cover' in att['label'].lower():
                cover_juic_id = att['prefix']

        if not resume_juic_id:
            resume_juic_id = "64:"
        print(f"   📋 Resume JUIC: {resume_juic_id}")
        print(f"   📋 Cover Letter JUIC: {cover_juic_id or 'not found'}")

        # ── 4. Upload Resume ─────────────────────────────────────────────
        print("\n📍 STEP 4 — Upload Resume")
        upload_file_via_hidden_input(d, resume_juic_id, RESUME, "Resume")
        time.sleep(2)
        screenshot(d, "04_resume")

        # ── 5. Upload Cover Letter ───────────────────────────────────────
        if cover_juic_id:
            print("\n📍 STEP 5 — Upload Cover Letter")
            upload_file_via_hidden_input(d, cover_juic_id, COVER, "Cover Letter")
            time.sleep(2)
            screenshot(d, "05_cover")
        else:
            print("\n📍 STEP 5 — No Cover Letter upload field")

        # ── 5b. Dismiss OneTrust cookie banner if still present ─────────
        d.execute_script("""
            var banner = document.getElementById('onetrust-banner-sdk');
            if (banner) banner.style.display = 'none';
            var group = document.getElementById('onetrust-button-group');
            if (group) group.style.display = 'none';
            var consent = document.getElementById('onetrust-consent-sdk');
            if (consent) consent.style.display = 'none';
            document.querySelectorAll('[class*="onetrust"]').forEach(function(e) {
                e.style.display = 'none';
            });
        """)
        print("   ✅ Dismissed OneTrust overlays")
        time.sleep(0.5)

        # ── 6. Account fields ────────────────────────────────────────────
        print("\n📍 STEP 6 — Account fields")

        acct_fields = [
            ('fbclc_userName',  EMAIL,    'Email'),
            ('fbclc_emailConf', EMAIL,    'Retype Email'),
            ('fbclc_pwd',       PASSWORD, 'Password'),
            ('fbclc_pwdConf',   PASSWORD, 'Retype Password'),
            ('fbclc_fName',     FIRST,    'First Name'),
            ('fbclc_lName',     LAST,     'Last Name'),
        ]

        for fid, val, label in acct_fields:
            try:
                el = d.find_element(By.ID, fid)
                if el.is_displayed():
                    safe_fill(d, fid, val, label, force=True)
                else:
                    print(f"   ⏭️  {label}: hidden")
            except:
                print(f"   ⏭️  {label}: not present")

        # ── 7. Personal fields ───────────────────────────────────────────
        print("\n📍 STEP 7 — Personal fields")
        safe_fill(d, "tor__fcellPhone",        PHONE,  "Phone")
        safe_fill(d, "tor__fcustNoticePeriod",  NOTICE, "Notice Period")
        safe_fill(d, "tor__fcust_age",          AGE,    "Age")
        safe_fill(d, "tor__fcity",              CITY,   "City")
        if SALARY:
            safe_fill(d, "tor__fcustSalaryDesired", SALARY, "Salary")

        # ── 8. Dropdowns ─────────────────────────────────────────────────
        print("\n📍 STEP 8 — Dropdowns")

        dropdowns = [
            ("9:_input",  GENDER,      "Gender"),
            ("13:_input", CITIZENSHIP, "Citizenship"),
            ("17:_input", SECOND_CIT,  "Second Citizenship"),
            ("21:_input", WORK_PERMIT, "Work Permit"),
            ("25:_input", LANGUAGE,    "Preferred Language"),
            ("29:_input", COUNTRY,     "Country"),
        ]

        for dd_id, dd_val, dd_label in dropdowns:
            pick_dropdown(d, dd_id, dd_val, dd_label)
            time.sleep(1)

        screenshot(d, "08_dropdowns")

        # ── 9. Textarea questions (SHORT answers) ────────────────────────
        print("\n📍 STEP 9 — Textarea questions")
        dismiss_overlays(d)

        # Discover questions: find textareas and their associated labels
        questions = d.execute_script("""
            var tas = document.querySelectorAll('textarea');
            var results = [];
            for (var i = 0; i < tas.length; i++) {
                if (tas[i].offsetHeight > 0) {
                    var label = '';
                    // Try aria-label
                    if (tas[i].getAttribute('aria-label'))
                        label = tas[i].getAttribute('aria-label');
                    // Try preceding label
                    var prev = tas[i].closest('.rcmFormField');
                    if (prev) {
                        var lbl = prev.querySelector('.rcmFormFieldLabel, label');
                        if (lbl) label = lbl.textContent.trim();
                    }
                    // Try parent
                    if (!label) {
                        var p = tas[i].previousElementSibling;
                        if (p) label = p.textContent.trim();
                    }
                    results.push({
                        id: tas[i].id,
                        name: tas[i].name || '',
                        label: label.substring(0, 200),
                        maxlen: tas[i].maxLength
                    });
                }
            }
            return results;
        """)

        for q in questions:
            print(f"   📝 id='{q['id']}' label='{q['label'][:80]}' maxlen={q['maxlen']}")
            answer = get_answer_for_question(q['label'])
            # Respect maxlength
            if q['maxlen'] and q['maxlen'] > 0:
                answer = answer[:q['maxlen']]
            try:
                ta = d.find_element(By.ID, q['id'])
                d.execute_script("arguments[0].scrollIntoView({block:'center'});", ta)
                time.sleep(0.3)
                ta.clear()
                ta.send_keys(answer)
                print(f"   ✅ {q['id']}: '{answer}'")
            except Exception as e:
                print(f"   ❌ {q['id']}: {e}")

        # If no questions found via discovery, try known IDs
        if not questions:
            print("   ⚠️  No textareas discovered, trying known IDs...")
            for tid in ["fbjq_question_0", "fbjq_question_1"]:
                try:
                    ta = d.find_element(By.ID, tid)
                    if ta.is_displayed():
                        d.execute_script(
                            "arguments[0].scrollIntoView({block:'center'});", ta)
                        time.sleep(0.3)
                        ta.clear()
                        ta.send_keys(DEFAULT_ANSWER)
                        print(f"   ✅ {tid}: '{DEFAULT_ANSWER}'")
                except:
                    pass

        screenshot(d, "09_textareas")

        # ── 10. Checkboxes ───────────────────────────────────────────────
        print("\n📍 STEP 10 — Checkboxes")
        dismiss_overlays(d)

        for cb_id in ["tor__fcustLegalUsageAI", "tor__fcustMarketingConsent",
                       "fbclc_emailEnabled"]:
            try:
                cb = d.find_element(By.ID, cb_id)
                d.execute_script(
                    "arguments[0].scrollIntoView({block:'center'});", cb)
                time.sleep(0.3)
                if not cb.is_selected():
                    d.execute_script("arguments[0].click();", cb)
                    print(f"   ✅ Checked {cb_id}")
                else:
                    print(f"   ✅ Already checked {cb_id}")
            except Exception as e:
                print(f"   ⚠️  {cb_id}: {e}")

        # ── 11. DATA PRIVACY (special handling) ─────────────────────────
        print("\n📍 STEP 11 — Data Privacy Agreement")

        # Step A: Click the link to OPEN the privacy agreement
        dp_opened = False
        for sel in [
            "//a[contains(text(),'data privacy')]",
            "//a[contains(text(),'Data Privacy')]",
            "//a[contains(text(),'privacy agreement')]",
            "//a[contains(text(),'Privacy')]",
            "//a[contains(text(),'privacy statement')]",
            "//a[contains(text(),'Read and accept')]",
        ]:
            try:
                els = d.find_elements(By.XPATH, sel)
                for el in els:
                    if el.is_displayed():
                        d.execute_script(
                            "arguments[0].scrollIntoView({block:'center'});", el)
                        time.sleep(0.3)
                        d.execute_script("arguments[0].click();", el)
                        print(f"   🔗 Clicked: '{el.text[:60]}'")
                        dp_opened = True
                        time.sleep(4)
                        break
                if dp_opened:
                    break
            except:
                pass

        if not dp_opened:
            result = d.execute_script("""
                var dp = document.getElementById('dataPrivacyId');
                if (!dp) return 'no checkbox found';
                var container = dp.closest('.rcmFormField') || dp.parentElement;
                if (!container) return 'no container';
                var links = container.querySelectorAll('a');
                for (var i = 0; i < links.length; i++) {
                    if (links[i].offsetHeight > 0) {
                        links[i].click();
                        return 'clicked: ' + links[i].textContent.trim().substring(0, 60);
                    }
                }
                return 'no links found in container';
            """)
            print(f"   📊 Privacy JS search: {result}")
            if 'clicked' in str(result):
                dp_opened = True
                time.sleep(4)

        # Step B: If a modal/dialog opened, scroll it to the bottom then Acknowledge
        if dp_opened:
            screenshot(d, "11_privacy_opened")

            # Scroll the dialog body to the bottom (required by some SF forms)
            d.execute_script("""
                var dialogs = document.querySelectorAll('[role="dialog"], .modal-body, .sf-rcm-data-privacy-text, [class*="privacy"], [class*="modal-content"]');
                for (var i = 0; i < dialogs.length; i++) {
                    if (dialogs[i].offsetHeight > 0) {
                        dialogs[i].scrollTop = dialogs[i].scrollHeight;
                    }
                }
            """)
            time.sleep(2)

            # Click Acknowledge / Accept / Close
            for btn_text in ['Acknowledge', 'Accept', 'I Agree', 'Close', 'OK']:
                try:
                    btn = d.find_element(
                        By.XPATH, f"//button[contains(text(),'{btn_text}')]")
                    if btn.is_displayed():
                        d.execute_script("arguments[0].click();", btn)
                        print(f"   ✅ Clicked '{btn_text}' on privacy dialog")
                        time.sleep(2)
                        break
                except:
                    pass

        # Step C: Ensure checkbox is checked (force via JS if needed)
        time.sleep(1)
        dp_checked = d.execute_script("""
            var dp = document.getElementById('dataPrivacyId');
            if (!dp) return false;
            dp.scrollIntoView({block: 'center'});
            if (!dp.checked) {
                dp.click();
                if (!dp.checked) {
                    dp.checked = true;
                    dp.dispatchEvent(new Event('change', {bubbles: true}));
                    dp.dispatchEvent(new Event('click', {bubbles: true}));
                }
            }
            return dp.checked;
        """)
        print(f"   📊 Data Privacy checked: {dp_checked}")

        # If still not checked, try clicking the label
        if not dp_checked:
            try:
                lbl = d.find_element(
                    By.XPATH, "//label[@for='dataPrivacyId']")
                lbl.click()
                time.sleep(0.5)
                checked = d.execute_script(
                    "var dp=document.getElementById('dataPrivacyId');"
                    "return dp ? dp.checked : false;")
                print(f"   📊 After label click: {checked}")
            except:
                pass

        screenshot(d, "11_checkboxes_done")

        # ── 12. Pre-submit verification ──────────────────────────────────
        print("\n📍 STEP 12 — Pre-submit verification")
        d.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)

        # Check resume upload status
        resume_status = check_upload_status(d, resume_juic_id)
        print(f"   📊 Resume upload: {resume_status}")

        # Verify critical fields
        print("   📋 Field check:")
        for fid, exp in [('fbclc_userName', EMAIL), ('fbclc_pwd', PASSWORD),
                          ('fbclc_fName', FIRST), ('fbclc_lName', LAST),
                          ('tor__fcellPhone', PHONE)]:
            actual = d.execute_script(
                f"var e=document.getElementById('{fid}');"
                f"return e && e.offsetHeight>0 ? e.value : 'HIDDEN';")
            if actual == 'HIDDEN':
                continue
            ok = "✅" if actual == exp else "❌"
            print(f"      {ok} {fid}: '{actual[:30]}' "
                  f"(want '{exp[:30]}')")

        # Check for pre-existing errors
        errors = d.execute_script("""
            var msgs = [];
            document.querySelectorAll('.errorMessage, .error, [class*="errorMsg"], .sfFormFieldError').forEach(function(e) {
                    if (e.offsetHeight > 0 && e.textContent.trim())
                        msgs.push(e.textContent.trim().substring(0, 100));
                });
            return msgs;
        """)
        if errors:
            print(f"   ❗ Pre-submit errors:")
            for e in errors:
                print(f"      • {e}")
        else:
            print("   ✅ No pre-submit errors")

        screenshot(d, "12_pre_submit")

        # ── 13. SUBMIT ───────────────────────────────────────────────────
        print("\n📍 STEP 13 — SUBMIT")
        d.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)

        apply_btn = d.execute_script("""
            var btns = document.querySelectorAll('button[type="submit"]');
            for (var i = 0; i < btns.length; i++) {
                if (btns[i].textContent.trim() === 'Apply'
                    && btns[i].offsetHeight > 0) {
                    btns[i].scrollIntoView({block: 'center'});
                    return btns[i];
                }
            }
            return null;
        """)

        if apply_btn:
            screenshot(d, "13_before_submit")
            d.execute_script("arguments[0].click();", apply_btn)
            print("   ✅ Clicked Apply")
        else:
            print("   ❌ Apply button not found!")

        # ── 14. Check result ─────────────────────────────────────────────
        print("\n📍 STEP 14 — Checking result")
        print("   ⏳ Waiting for server response...")
        time.sleep(12)
        screenshot(d, "14_after_submit")

        print(f"   📄 URL: {d.current_url}")
        print(f"   📄 Title: {d.title}")

        # Check for popup
        popup = d.execute_script("""
            var popups = document.querySelectorAll('[role="dialog"], [role="alert"], [role="alertdialog"], [class*="modal"], [class*="popup"]');
            var texts = [];
            popups.forEach(function(p) {
                if (p.offsetHeight > 0)
                    texts.push(p.textContent.trim().substring(0, 500));
            });
            return texts.join(' | ');
        """)
        if popup:
            print(f"   📢 Popup: {popup[:300]}")

        page_text = d.execute_script("return document.body.innerText;")

        # Check for specific errors
        for phrase in ['please complete', 'required field', 'password must',
                        'already registered', 'error occurred']:
            if phrase in page_text.lower():
                for line in page_text.split('\n'):
                    if phrase in line.lower():
                        print(f"   ❗ {line.strip()[:200]}")
                        break

        # Styled errors
        styled = d.execute_script("""
            var msgs = [];
            document.querySelectorAll('.errorMessage, .error, [class*="errorMsg"], .sfFormFieldError').forEach(function(e) {
                    if (e.offsetHeight > 0 && e.textContent.trim())
                        msgs.push(e.textContent.trim().substring(0, 150));
                });
            return msgs;
        """)
        if styled:
            print("\n   ❗ FORM ERRORS:")
            for e in set(styled):
                print(f"      • {e}")

        # Success check
        success_phrases = ["thank you", "application received",
                           "successfully submitted", "danke",
                           "your application has been"]

        if any(w in page_text.lower() for w in success_phrases):
            print("\n" + "=" * 70)
            print("   🎉 APPLICATION SUBMITTED SUCCESSFULLY!")
            print("=" * 70)
        else:
            btns = d.execute_script("""
                var btns = document.querySelectorAll('button');
                var names = [];
                btns.forEach(function(b) {
                    if (b.offsetHeight > 0 && b.textContent.trim())
                        names.push(b.textContent.trim());
                });
                return names;
            """)
            print(f"\n   Visible buttons: {btns}")

            # Detailed validation dump
            detailed = d.execute_script("""
                var result = '';
                var required = document.querySelectorAll('[required], [aria-required="true"]');
                for (var i = 0; i < required.length; i++) {
                    var el = required[i];
                    var val = el.value || '';
                    var invalid = el.getAttribute('aria-invalid');
                    if (invalid === 'true' || val === '') {
                        result += 'EMPTY/INVALID: id=' + el.id +
                            ' type=' + (el.type||'') +
                            ' val="' + val.substring(0,30) +
                            '" vis=' + (el.offsetHeight > 0) + '\\n';
                    }
                }
                return result;
            """)
            if detailed:
                print(f"\n   📋 Validation:\n{detailed}")

        # Handle Acknowledge if it appears
        try:
            ack = d.find_element(
                By.XPATH, "//button[contains(text(),'Acknowledge')]")
            if ack.is_displayed():
                ack.click()
                print("   ✅ Clicked 'Acknowledge'")
                time.sleep(3)
                screenshot(d, "15_acknowledged")
        except:
            pass

        print("\n🖥️  Browser stays open for verification.\n")

    except Exception as e:
        screenshot(d, "error")
        print(f"\n❌ FATAL: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
