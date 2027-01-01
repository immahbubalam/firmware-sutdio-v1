import os
import re
import sys
import json
import glob
import shutil
import zipfile
import datetime
import subprocess
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types

# --- পেজ কনফিগারেশন ---
st.set_page_config(
    page_title='AI Firmware Studio',
    page_icon='⚡',
    layout='wide',
    initial_sidebar_state='collapsed'
)

# --- প্রিমিয়াম কাস্টম CSS ---
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #090D16 0%, #111827 50%, #0B132B 100%);
        color: #F8FAFC;
    }
    .hero-card {
        background: linear-gradient(90deg, rgba(56, 189, 248, 0.15) 0%, rgba(168, 85, 247, 0.15) 100%);
        border: 1px solid rgba(56, 189, 248, 0.3);
        border-radius: 16px;
        padding: 16px 20px;
        margin-bottom: 16px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    }
    .hero-title {
        font-size: 1.6rem;
        font-weight: 800;
        background: -webkit-linear-gradient(45deg, #38BDF8, #818CF8, #F472B6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.85rem;
        margin-top: 4px;
    }
    .key-pill {
        background: rgba(56, 189, 248, 0.15);
        border: 1px solid rgba(56, 189, 248, 0.4);
        border-radius: 20px;
        padding: 4px 12px;
        font-size: 0.82rem;
        color: #7DD3FC;
        display: inline-block;
        margin-top: 4px;
    }
    .stButton > button {
        border-radius: 12px !important;
        font-weight: 600 !important;
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #0284C7 0%, #4F46E5 100%) !important;
        color: white !important;
        box-shadow: 0 4px 15px rgba(2, 132, 199, 0.4) !important;
    }
    .stDownloadButton > button {
        background: linear-gradient(90deg, #059669 0%, #10B981 100%) !important;
        color: white !important;
        border-radius: 12px !important;
        font-weight: 600 !important;
        border: none !important;
    }
    .stTextArea textarea, .stTextInput input {
        background-color: rgba(30, 41, 59, 0.7) !important;
        color: #F1F5F9 !important;
        border-radius: 12px !important;
        border: 1px solid rgba(148, 163, 184, 0.25) !important;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero-card">
    <div class="hero-title">⚡ AI Firmware Studio</div>
    <div class="hero-sub">Developed by <b>LittleboyredHat</b> • Fast Cloud Compiler for STM32 & ESP32</div>
</div>
""", unsafe_allow_html=True)

class FirmwareProject(BaseModel):
    chip_family: str
    board_id: str
    platform: str
    framework: str
    platformio_ini: str
    main_cpp: str
    explanation: str

WORKSPACE_DIR = os.path.abspath('pio_workspace')
os.makedirs(os.path.join(WORKSPACE_DIR, 'src'), exist_ok=True)
HISTORY_FILE = os.path.join(WORKSPACE_DIR, 'cloud_history.json')
KEYS_STORE_FILE = os.path.join(WORKSPACE_DIR, 'saved_api_keys.json')

def load_saved_keys():
    if os.path.exists(KEYS_STORE_FILE):
        try:
            with open(KEYS_STORE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_keys_list(keys):
    with open(KEYS_STORE_FILE, 'w', encoding='utf-8') as f:
        json.dump(keys, f, ensure_ascii=False, indent=2)

if 'api_keys' not in st.session_state:
    st.session_state['api_keys'] = load_saved_keys()

if 'prompt_text' not in st.session_state:
    st.session_state['prompt_text'] = ""

if 'uploaded_files_list' not in st.session_state:
    st.session_state['uploaded_files_list'] = []

def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_to_history(prompt, project_data_dict):
    history = load_history()
    entry = {
        'time': datetime.datetime.now().strftime("%I:%M %p, %d %b"),
        'prompt': prompt,
        'project_data': project_data_dict
    }
    history.insert(0, entry)
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history[:20], f, ensure_ascii=False, indent=2)

@st.dialog("📂 প্রজেক্ট ফাইল আপলোড করুন", width="large")
def open_upload_popup():
    st.caption("যেকোনো সোর্স কোড (.ino, .cpp, .h), .zip প্রজেক্ট, PDF অথবা সার্কিট ডায়াগ্রামের ছবি আপলোড করুন:")
    new_files = st.file_uploader("ফাইল নির্বাচন করুন", accept_multiple_files=True, label_visibility="collapsed")
    c_u1, c_u2 = st.columns(2)
    with c_u1:
        if st.button("✅ ফাইল কনফার্ম করুন", type="primary", use_container_width=True):
            if new_files:
                st.session_state['uploaded_files_list'] = new_files
            st.rerun()
    with c_u2:
        if st.button("❌ বাতিল করুন", use_container_width=True):
            st.rerun()

with st.sidebar:
    st.header('⚙️ অ্যাপ সেটিংস')
    st.subheader('🔑 API Key ম্যানেজার')
    new_key = st.text_input('নতুন Gemini API Key যোগ করুন:', type='password', placeholder='AIzaSy...')
    if st.button('➕ Key পয়েন্ট হিসেবে সেভ করুন', use_container_width=True):
        clean_k = new_key.strip()
        if clean_k and clean_k not in st.session_state['api_keys']:
            st.session_state['api_keys'].append(clean_k)
            save_keys_list(st.session_state['api_keys'])
            st.rerun()

    if st.session_state['api_keys']:
        st.caption(f"সংরক্ষিত API Key ({len(st.session_state['api_keys'])}টি):")
        for idx, k_val in enumerate(st.session_state['api_keys']):
            masked = f"{k_val[:6]}...{k_val[-4:]}" if len(k_val) > 10 else "Saved Key"
            kc1, kc2 = st.columns([4, 1])
            with kc1:
                st.markdown(f"<div class='key-pill'>🟢 Key #{idx+1}: {masked}</div>", unsafe_allow_html=True)
            with kc2:
                if st.button("✖", key=f"del_k_{idx}", help="এই Key মুছুন"):
                    st.session_state['api_keys'].pop(idx)
                    save_keys_list(st.session_state['api_keys'])
                    st.rerun()
    else:
        st.info("কোনো API Key সেভ করা নেই।")

    st.divider()
    model_choice = st.selectbox('🧠 AI মডেল', ['gemini-3.5-flash', 'gemini-3.5-flash-lite'])
    max_retries = st.slider('🔄 অটো-ফিক্স লিমিট', 1, 5, 3)

    st.divider()
    st.subheader(f'📜 প্রজেক্ট হিস্ট্রি ({len(load_history())}টি)')
    history_list = load_history()
    if history_list:
        hist_options = ["নতুন প্রজেক্ট"] + [f"{h['project_data']['board_id']} | {h['prompt'][:20]}..." for h in history_list]
        sel_h = st.selectbox('আগের প্রজেক্ট:', hist_options)
        if sel_h != "নতুন প্রজেক্ট":
            idx = hist_options.index(sel_h) - 1
            hc1, hc2 = st.columns(2)
            with hc1:
                if st.button('📂 লোড', use_container_width=True):
                    st.session_state['prompt_text'] = history_list[idx]['prompt']
                    st.session_state['data'] = FirmwareProject(**history_list[idx]['project_data'])
                    st.session_state['ok'] = True
                    st.session_state['dir'] = ""
                    st.rerun()
            with hc2:
                if st.button('❌ মুছুন', use_container_width=True):
                    history_list.pop(idx)
                    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
                        json.dump(history_list, f, ensure_ascii=False, indent=2)
                    st.rerun()
        if st.button('🗑️ সব হিস্ট্রি ও ক্যাশ মুছুন', use_container_width=True):
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
            shutil.rmtree(os.path.join(WORKSPACE_DIR, '.pio', 'build'), ignore_errors=True)
            st.rerun()

    st.divider()
    st.caption('🚀 Created by **LittleboyredHat**')
def run_cmd(cmd, cwd=WORKSPACE_DIR):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    return p.returncode, p.stdout, p.stderr

def merge_esp32(b_dir, board_id):
    if not b_dir or not os.path.exists(b_dir):
        return None
    bootloader = os.path.join(b_dir, 'bootloader.bin')
    partitions = os.path.join(b_dir, 'partitions.bin')
    firmware = os.path.join(b_dir, 'firmware.bin')
    if not (os.path.exists(bootloader) and os.path.exists(partitions) and os.path.exists(firmware)):
        return None
    out = os.path.join(b_dir, f'{board_id}_MERGED_0x0.bin')
    b = board_id.lower()
    chip = 'esp32s3' if 's3' in b else ('esp32c3' if 'c3' in b else ('esp32c6' if 'c6' in b else ('esp32s2' if 's2' in b else 'esp32')))
    off = '0x0' if chip in ['esp32s3', 'esp32c3', 'esp32c6'] else '0x1000'
    cmd = [sys.executable, '-m', 'esptool', '--chip', chip, 'merge_bin', '-o', out, '--flash_mode', 'dio', '--flash_size', '4MB', off, bootloader, '0x8000', partitions, '0x10000', firmware]
    c, _, _ = run_cmd(cmd, b_dir)
    return out if (c == 0 and os.path.exists(out)) else None

def call_ai(keys_list, primary_model, payload, sys_inst=None, is_json=True):
    models = [primary_model] + [m for m in ['gemini-3.5-flash', 'gemini-3.5-flash-lite'] if m != primary_model]
    last_err = None
    for k in keys_list:
        client = genai.Client(api_key=k)
        for m in models:
            try:
                if is_json:
                    res = client.models.generate_content(
                        model=m, contents=payload,
                        config=types.GenerateContentConfig(
                            system_instruction=sys_inst, response_mime_type='application/json',
                            response_schema=FirmwareProject, temperature=0.15
                        )
                    )
                    return FirmwareProject.model_validate_json(res.text)
                else:
                    res = client.models.generate_content(model=m, contents=payload)
                    return res.text.strip()
            except Exception as e:
                last_err = e
    raise Exception(f"API এরর: {last_err}")

def process_files(uploaded_files):
    extract_dir = os.path.join(WORKSPACE_DIR, 'uploaded_sources')
    shutil.rmtree(extract_dir, ignore_errors=True)
    os.makedirs(extract_dir, exist_ok=True)
    text_out, media_out = "", []
    for f in uploaded_files:
        f.seek(0)
        if f.name.lower().endswith('.zip'):
            zdir = os.path.join(extract_dir, f.name[:-4])
            os.makedirs(zdir, exist_ok=True)
            with zipfile.ZipFile(f, 'r') as zf:
                zf.extractall(zdir)
            for root, _, files in os.walk(zdir):
                for zf_name in files:
                    if zf_name.lower().endswith(('.ino', '.cpp', '.c', '.h', '.txt', 'platformio.ini')):
                        with open(os.path.join(root, zf_name), 'r', encoding='utf-8', errors='ignore') as fp:
                            text_out += f"\n--- {zf_name} ---\n" + fp.read()[:15000]
        elif f.name.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.pdf')):
            media_out.append(types.Part.from_bytes(data=f.read(), mime_type=f.type))
        else:
            text_out += f"\n--- {f.name} ---\n" + f.read().decode('utf-8', errors='ignore')[:20000]
    return text_out, media_out
api_keys_list = st.session_state.get('api_keys', [])

if not api_keys_list:
    st.warning("🔑 শুরু করতে বাম পাশের মেনু (`>`) খুলে কমপক্ষে একটি **Gemini API Key** পয়েন্ট হিসেবে সেভ করুন!")

BOARD_PRESETS = {
    "🤖 অটো ডিটেক্ট (প্রম্পট থেকে বুঝে নেবে)": "",
    "ESP32-C3 Super Mini / DevKitM-1": "esp32-c3-devkitm-1",
    "ESP32-S3 DevKitC-1 / SuperMini": "esp32-s3-devkitc-1",
    "ESP32 DevKit V1 (Standard)": "esp32dev",
    "ESP32-S2 Mini": "lolin_s2_mini",
    "STM32F103C8T6 (Blue Pill)": "bluepill_f103c8",
    "STM32F411CEU6 (Black Pill)": "blackpill_f411ce",
    "STM32F401CCU6 (Black Pill)": "blackpill_f401cc"
}

b_col1, b_col2 = st.columns([2, 1])
with b_col1:
    selected_preset = st.selectbox("🎯 টার্গেট বোর্ড (দ্রুত কম্পাইলের জন্য সিলেক্ট করুন):", list(BOARD_PRESETS.keys()))
with b_col2:
    fast_build = st.checkbox("⚡ ইনক্রিমেন্টাল ফাস্ট বিল্ড", value=True, help="আগের ক্যাশ ব্যবহার করে দ্রুত কম্পাইল করবে")

audio_val = st.audio_input("🎙️ ভয়েস কমান্ড দিন (বাংলা বা ইংরেজিতে বলুন)")
if audio_val is not None:
    if not api_keys_list:
        st.error("আগে বাম পাশের মেনুতে API Key সেভ করুন!")
    else:
        aid = hash(audio_val.getvalue())
        if st.session_state.get('last_aid') != aid:
            with st.spinner("ভয়েস টেক্সটে রূপান্তর হচ্ছে..."):
                try:
                    txt = call_ai(api_keys_list, 'gemini-3.5-flash-lite', [
                        types.Part.from_bytes(data=audio_val.read(), mime_type=audio_val.type or 'audio/wav'),
                        "Transcribe spoken words accurately in the spoken language. Output ONLY text."
                    ], is_json=False)
                    st.session_state['prompt_text'] = txt
                    st.session_state['last_aid'] = aid
                    st.rerun()
                except Exception as e:
                    st.error(f"ভয়েস এরর: {e}")

user_prompt = st.text_area(
    '📝 কমান্ড প্রম্পট এরিয়া (কাজের বিবরণ লিখুন):',
    value=st.session_state['prompt_text'],
    height=110,
    placeholder='উদাহরণ: Wi-Fi AP ও BLE টেস্ট কোড দাও যা বিল্ট-ইন LED ব্লিংক করবে...'
)
st.session_state['prompt_text'] = user_prompt

up_col1, up_col2 = st.columns([2, 3])
with up_col1:
    if st.button('📂 ফাইল আপলোড করুন (Pop-up)', use_container_width=True):
        open_upload_popup()

with up_col2:
    attached = st.session_state.get('uploaded_files_list', [])
    if attached:
        names = ", ".join([f.name for f in attached])
        st.info(f"📎 সংযুক্ত ফাইল ({len(attached)}টি): {names}")
        if st.button("🗑️ ফাইল সরান", key="clear_up"):
            st.session_state['uploaded_files_list'] = []
            st.rerun()

modify_old = False
if st.session_state.get('data'):
    modify_old = st.checkbox(f"♻️ আগের কোডটি (`{st.session_state['data'].board_id}`) পরিবর্তন করুন", value=False)

btn_c1, btn_c2 = st.columns([3, 1])
with btn_c1:
    compile_btn = st.button('🚀 ফার্মওয়্যার তৈরি ও কম্পাইল করুন (.bin / .elf)', type='primary', use_container_width=True)
with btn_c2:
    code_only_btn = st.button('⚡ শুধু কোড লিখুন (২ সেকেন্ড)', use_container_width=True)

if compile_btn or code_only_btn:
    if not api_keys_list:
        st.error('বাম পাশের মেনুতে Gemini API Key সেভ করুন!')
    elif not user_prompt.strip() and not st.session_state['uploaded_files_list']:
        st.warning('বোর্ডের বিবরণ লিখুন অথবা পপ-আপ থেকে ফাইল আপলোড করুন!')
    else:
        if not fast_build:
            shutil.rmtree(os.path.join(WORKSPACE_DIR, '.pio', 'build'), ignore_errors=True)
            
        attached_files = st.session_state.get('uploaded_files_list', [])
        ftxt, mparts = process_files(attached_files) if attached_files else ("", [])
        
        preset_id = BOARD_PRESETS[selected_preset]
        board_hint = f"\nMandatory Target PlatformIO Board ID: {preset_id}" if preset_id else ""
        req = f"Instruction: {user_prompt}{board_hint}\nFiles:\n{ftxt[:35000]}" if ftxt else f"{user_prompt}{board_hint}"
        
        prev_data = st.session_state.get('data')
        if modify_old and prev_data:
            req = f"Modify existing code.\nRequest: {req}\nIni:\n{prev_data.platformio_ini}\nCode:\n{prev_data.main_cpp}"

        status = st.status('🤖 এজেন্ট কাজ করছে...', expanded=True)
        data, err = None, None
        loops = 1 if code_only_btn else max_retries

        for i in range(1, loops + 1):
            status.write(f'🧠 ধাপ {i}: কোড জেনারেট হচ্ছে...')
            sys_p = 'Expert Embedded Engineer for ALL ESP32 & STM32 series (Developed by LittleboyredHat). Generate valid platformio.ini and src/main.cpp. chip_family: ESP32 or STM32. Add USB CDC flags for C3/S3 if Serial used. Explanation in Bengali.'
            payload = f"Fix errors:\n{err[-3000:]}\nCode:\n{data.main_cpp}\nIni:\n{data.platformio_ini}" if err else (mparts + [req] if mparts else req)
            
            try:
                data = call_ai(api_keys_list, model_choice, payload, sys_p, is_json=True)
            except Exception as e:
                status.update(label='❌ API এরর!', state='error')
                st.error(str(e))
                break

            if code_only_btn:
                st.session_state.update({'ok': True, 'data': data, 'dir': '', 'mbin': None})
                save_to_history(user_prompt, data.model_dump())
                status.update(label='✅ সোর্স কোড তৈরি সম্পন্ন!', state='complete', expanded=False)
                break

            with open(os.path.join(WORKSPACE_DIR, 'platformio.ini'), 'w', encoding='utf-8') as f:
                f.write(data.platformio_ini)
            with open(os.path.join(WORKSPACE_DIR, 'src', 'main.cpp'), 'w', encoding='utf-8') as f:
                f.write(data.main_cpp)

            status.write(f'⚙️ ধাপ {i}: কম্পাইল হচ্ছে ({data.board_id})...')
            rc, out, stderr = run_cmd(['pio', 'run'])
            if rc == 0:
                bdirs = glob.glob(os.path.join(WORKSPACE_DIR, '.pio', 'build', '*'))
                adir = bdirs[0] if bdirs else ''
                mbin = merge_esp32(adir, data.board_id) if (data.chip_family.upper() == 'ESP32' and adir) else None
                st.session_state.update({'ok': True, 'data': data, 'dir': adir, 'mbin': mbin})
                save_to_history(user_prompt, data.model_dump())
                status.update(label='✅ ফার্মওয়্যার তৈরি সফল!', state='complete', expanded=False)
                break
            err = stderr + '\n' + out
            if i == loops:
                status.update(label='❌ কম্পাইল ব্যর্থ!', state='error')
                st.code(err[-2000:])

if st.session_state.get('ok'):
    d, adir, mbin = st.session_state['data'], st.session_state['dir'], st.session_state.get('mbin')
    st.divider()
    st.subheader(f"🎯 বোর্ড: `{d.board_id}` ({d.chip_family})")
    st.info(d.explanation)

    if adir:
        c1, c2, c3 = st.columns(3)
        with c1:
            if os.path.exists(os.path.join(adir, 'firmware.bin')):
                with open(os.path.join(adir, 'firmware.bin'), 'rb') as f:
                    st.download_button('📥 .bin ডাউনলোড', f, f'{d.board_id}.bin', use_container_width=True)
        with c2:
            if os.path.exists(os.path.join(adir, 'firmware.elf')):
                with open(os.path.join(adir, 'firmware.elf'), 'rb') as f:
                    st.download_button('📥 .elf ডাউনলোড', f, f'{d.board_id}.elf', use_container_width=True)
        with c3:
            if mbin and os.path.exists(mbin):
                with open(mbin, 'rb') as f:
                    st.download_button('🔥 Merged .bin', f, os.path.basename(mbin), use_container_width=True)

    st.markdown("### 💻 জেনারেট হওয়া সোর্স কোড (ডান কোণায় ক্লিক করে কপি করুন)")
    t1, t2 = st.tabs(['📄 src/main.cpp (Source Code)', '⚙️ platformio.ini (Configuration)'])
    with t1:
        st.code(d.main_cpp, language='cpp')
    with t2:
        st.code(d.platformio_ini, language='ini')

