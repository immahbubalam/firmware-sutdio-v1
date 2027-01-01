import os
import re
import sys
import json
import glob
import base64
import socket
import shutil
import zipfile
import datetime
import subprocess
import streamlit as st
import streamlit.components.v1 as components
from pydantic import BaseModel
from google import genai
from google.genai import types

st.set_page_config(
    page_title='AI Firmware Studio Pro',
    page_icon='⚡',
    layout='wide',
    initial_sidebar_state='collapsed'
)

st.markdown("""
<style>
    @import url('https://googleapis.com');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    .stApp {
        background: radial-gradient(circle at top right, #0F1E36 0%, #060913 45%, #090D16 100%);
        color: #F8FAFC;
    }
    .pro-header {
        background: linear-gradient(120deg, rgba(14, 165, 233, 0.14) 0%, rgba(99, 102, 241, 0.14) 50%, rgba(236, 72, 153, 0.12) 100%);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 18px;
        padding: 20px 26px;
        margin-bottom: 22px;
        box-shadow: 0 10px 35px rgba(0, 0, 0, 0.45);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
    }
    .pro-title {
        font-size: 1.85rem;
        font-weight: 800;
        letter-spacing: -0.5px;
        background: linear-gradient(90deg, #00E5FF, #6366F1, #F472B6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    .pro-badge {
        background: rgba(0, 229, 255, 0.12);
        border: 1px solid rgba(0, 229, 255, 0.4);
        color: #00E5FF;
        padding: 5px 14px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.4px;
    }
    .pro-sub {
        color: #94A3B8;
        font-size: 0.9rem;
        margin-top: 6px;
        width: 100%;
    }
    .key-pill {
        background: linear-gradient(90deg, rgba(16, 185, 129, 0.15), rgba(6, 182, 212, 0.15));
        border: 1px solid rgba(16, 185, 129, 0.4);
        border-radius: 20px;
        padding: 5px 12px;
        font-size: 0.8rem;
        font-family: 'JetBrains Mono', monospace;
        color: #6EE7B7;
        display: inline-block;
        margin-top: 4px;
    }
    .stButton > button, .stFormSubmitButton > button {
        border-radius: 12px !important;
        font-weight: 600 !important;
        padding: 0.55rem 1.1rem !important;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
        border: 1px solid rgba(148, 163, 184, 0.2) !important;
        background-color: rgba(30, 41, 59, 0.7) !important;
        color: #F8FAFC !important;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        border-color: #00E5FF !important;
        transform: translateY(-1px);
        box-shadow: 0 6px 20px rgba(0, 229, 255, 0.2) !important;
    }
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(90deg, #0284C7 0%, #4F46E5 100%) !important;
        color: #FFFFFF !important;
        border: none !important;
        box-shadow: 0 6px 22px rgba(79, 70, 229, 0.45) !important;
    }
    .stDownloadButton > button {
        background: linear-gradient(90deg, #059669 0%, #0D9488 100%) !important;
        color: #FFFFFF !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        border: none !important;
        box-shadow: 0 4px 15px rgba(16, 185, 129, 0.35) !important;
    }
    .stTextArea textarea, .stTextInput input, .stSelectbox > div > div {
        background-color: rgba(15, 23, 42, 0.85) !important;
        color: #F8FAFC !important;
        border-radius: 12px !important;
        border: 1px solid rgba(148, 163, 184, 0.25) !important;
    }
    code {
        font-family: 'JetBrains Mono', monospace !important;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="pro-header">
    <div>
        <div class="pro-title">⚡ AI Firmware Studio Pro</div>
        <div class="pro-sub">Developed by <b>LittleboyredHat</b> • Bengali Voice • USB OTG Flasher • Crash-Safe Cloud IDE</div>
    </div>
    <div class="pro-badge">2GB UPLOAD • USB OTG FLASH • AUTO-RESUME</div>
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
HISTORY_FILE = os.path.join(WORKSPACE_DIR, 'project_history.json')
KEYS_STORE_FILE = os.path.join(WORKSPACE_DIR, 'saved_api_keys.json')
CHECKPOINT_FILE = os.path.join(WORKSPACE_DIR, 'crash_recovery_checkpoint.json')

def check_internet_connection():
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=3)
        return True
    except OSError:
        return False

def save_checkpoint(prompt, project_dict, stage="code_ready"):
    try:
        with open(CHECKPOINT_FILE, 'w', encoding='utf-8') as f:
            json.dump({
                'timestamp': datetime.datetime.now().strftime("%I:%M %p, %d %b"),
                'prompt': prompt,
                'stage': stage,
                'project_data': project_dict
            }, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        try:
            with open(CHECKPOINT_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None
    return None

def clear_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        try:
            os.remove(CHECKPOINT_FILE)
        except Exception:
            pass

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
        'prompt': prompt or "File Upload Build",
        'project_data': project_data_dict
    }
    history.insert(0, entry)
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history[:30], f, ensure_ascii=False, indent=2)

def delete_history_item(index):
    history = load_history()
    if 0 <= index < len(history):
        history.pop(index)
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)

if 'api_keys' not in st.session_state:
    st.session_state['api_keys'] = load_saved_keys()

if 'prompt_text' not in st.session_state:
    st.session_state['prompt_text'] = ""

if 'uploaded_files_list' not in st.session_state:
    st.session_state['uploaded_files_list'] = []

@st.dialog("📂 প্রজেক্ট ফাইল আপলোড (সর্বোচ্চ ২ জিবি)", width="large")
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
    st.header('⚙️ কন্ট্রোল ও সেফটি প্যানেল')
    if check_internet_connection():
        st.success('🌐 সার্ভার ইন্টারনেট: সচল (Online)')
    else:
        st.error('📵 ইন্টারনেট সংযোগ বিচ্ছিন্ন (Offline)')

    st.subheader('🔑 API Key ম্যানেজার')
    new_key = st.text_input('নতুন Gemini API Key যোগ করুন:', type='password', placeholder='AIzaSy...')
    if st.button('➕ Key পয়েন্ট হিসেবে সেভ করুন', use_container_width=True):
        clean_k = new_key.strip()
        if clean_k and clean_k not in st.session_state['api_keys']:
            st.session_state['api_keys'].append(clean_k)
            save_keys_list(st.session_state['api_keys'])
            st.session_state.pop('live_models', None)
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
                    st.session_state.pop('live_models', None)
                    st.rerun()
    else:
        st.info("কোনো API Key সেভ করা নেই।")

    st.divider()
    default_models = ['gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-3.5-pro']
    if st.session_state['api_keys'] and 'live_models' not in st.session_state:
        fetched_models = []
        for k_try in st.session_state['api_keys']:
            try:
                t_client = genai.Client(api_key=k_try)
                for m in t_client.models.list():
                    m_name = m.name.replace('models/', '')
                    if 'gemini' in m_name.lower() and not any(x in m_name.lower() for x in ['embedding', 'imagen', 'veo', 'aqa', 'tts']):
                        fetched_models.append(m_name)
                if fetched_models:
                    break
            except Exception:
                continue
        if fetched_models:
            combined = list(dict.fromkeys(default_models + sorted(fetched_models, reverse=True)))
            st.session_state['live_models'] = combined
        else:
            st.session_state['live_models'] = default_models

    avail_models = st.session_state.get('live_models', default_models)
    model_choice = st.selectbox('🧠 প্রাইমারি AI মডেল (Auto-Switch)', avail_models)
    
    if st.button('🔄 Google থেকে লেটেস্ট মডেল রিফ্রেশ করুন', use_container_width=True):
        st.session_state.pop('live_models', None)
        st.rerun()

    max_retries = st.slider('🔄 অটো-ফিক্স লিমিট', 1, 5, 3)

    st.divider()
    history_list = load_history()
    st.subheader(f'📜 প্রজেক্ট হিস্ট্রি ({len(history_list)}টি)')
    if history_list:
        hist_options = ["প্রজেক্ট নির্বাচন করুন..."] + [
            f"{h['time']} | {h['project_data']['board_id']} - {h['prompt'][:18]}..."
            for h in history_list
        ]
        sel_h = st.selectbox('আগের কাজ:', hist_options, label_visibility="collapsed")
        if sel_h != "প্রজেক্ট নির্বাচন করুন...":
            idx = hist_options.index(sel_h) - 1
            hc1, hc2 = st.columns(2)
            with hc1:
                if st.button('📂 লোড করুন', use_container_width=True):
                    st.session_state['prompt_text'] = history_list[idx]['prompt']
                    st.session_state['data'] = FirmwareProject(**history_list[idx]['project_data'])
                    st.session_state['ok'] = True
                    st.session_state['dir'] = ""
                    st.rerun()
            with hc2:
                if st.button('❌ এটি মুছুন', use_container_width=True):
                    delete_history_item(idx)
                    st.rerun()

        if st.button('🗑️ সব হিস্ট্রি একসাথে মুছুন', use_container_width=True):
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
            st.rerun()
    else:
        st.caption("কোনো হিস্ট্রি জমা নেই।")

    st.divider()
    st.subheader('🛡️ সেফটি ও ক্যাশ ক্লিনার')
    if st.button('🧹 নষ্ট ক্যাশ ও টেম্পোরারি ফাইল মুছুন', use_container_width=True):
        shutil.rmtree(os.path.join(WORKSPACE_DIR, '.pio', 'build'), ignore_errors=True)
        shutil.rmtree(os.path.join(WORKSPACE_DIR, 'uploaded_sources'), ignore_errors=True)
        clear_checkpoint()
        pio_home = os.path.join(os.path.expanduser('~'), '.platformio')
        shutil.rmtree(os.path.join(pio_home, 'packages'), ignore_errors=True)
        shutil.rmtree(os.path.join(pio_home, 'platforms'), ignore_errors=True)
        st.session_state.pop('ok', None)
        st.session_state.pop('live_models', None)
        st.success('নিরাপদে সব নষ্ট ক্যাশ ও টেম্পোরারি ফাইল পরিষ্কার হয়েছে!')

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

def call_ai_auto_switch(keys_list, primary_model, all_models, payload, sys_inst=None, is_json=True):
    priority_fallbacks = ['gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-3.5-pro']
    models_queue = list(dict.fromkeys([primary_model] + priority_fallbacks + all_models))
    
    last_err = None
    for current_model in models_queue:
        for k_idx, current_key in enumerate(keys_list):
            try:
                client = genai.Client(api_key=current_key)
                if is_json:
                    res = client.models.generate_content(
                        model=current_model,
                        contents=payload,
                        config=types.GenerateContentConfig(
                            system_instruction=sys_inst,
                            response_mime_type='application/json',
                            response_schema=FirmwareProject,
                            temperature=0.15
                        )
                    )
                    return FirmwareProject.model_validate_json(res.text), current_model, k_idx + 1
                else:
                    res = client.models.generate_content(
                        model=current_model,
                        contents=payload
                    )
                    return res.text.strip(), current_model, k_idx + 1
            except Exception as e:
                last_err = e
                continue
    raise Exception(f"সবগুলো API Key ({len(keys_list)}টি) এবং মডেল চেষ্টা করেও ব্যর্থ হয়েছে। সর্বশেষ এরর: {last_err}")

def process_files(uploaded_files):
    extract_dir = os.path.join(WORKSPACE_DIR, 'uploaded_sources')
    shutil.rmtree(extract_dir, ignore_errors=True)
    os.makedirs(extract_dir, exist_ok=True)
    text_out = ""
    media_out = []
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

def render_web_serial_flasher(bin_path, board_id):
    """পিসি বা Android Chrome (USB OTG) থেকে সরাসরি ESP32 বোর্ডে ফ্ল্যাশ করার উইজেট"""
    if not bin_path or not os.path.exists(bin_path):
        return
    with open(bin_path, 'rb') as f:
        b64_bin = base64.b64encode(f.read()).decode('utf-8')
    
    flasher_html = f"""
    <div style="background: rgba(15, 23, 42, 0.9); border: 1px solid #0284C7; border-radius: 14px; padding: 14px; margin-top: 8px; color: #F8FAFC; font-family: sans-serif;">
        <div style="font-weight: 700; font-size: 0.95rem; color: #38BDF8; margin-bottom: 6px;">⚡ সরাসরি USB / OTG বোর্ড ফ্ল্যাশার (ESP32 Web Serial)</div>
        <div style="font-size: 0.8rem; color: #94A3B8; margin-bottom: 10px;">পিসি বা Android ফোনে USB OTG দিয়ে বোর্ড লাগিয়ে নিচের বাটনে চাপুন (Chrome ব্রাউজার প্রয়োজন):</div>
        <script type="module" src="https://unpkg.com"></script>
        <esp-web-install-button manifest="data:application/json;base64,{base64.b64encode(json.dumps({
            "name": board_id,
            "version": "1.0",
            "builds": [{
                "chipFamily": "ESP32-S3" if "s3" in board_id.lower() else ("ESP32-C3" if "c3" in board_id.lower() else ("ESP32-C6" if "c6" in board_id.lower() else ("ESP32-S2" if "s2" in board_id.lower() else "ESP32"))),
                "parts": [{"path": f"data:application/octet-stream;base64,{b64_bin}", "offset": 0}]
            }]
        }).encode()).decode()}">
            <button slot="activate" style="background: linear-gradient(90deg, #F59E0B, #EA580C); color: white; border: none; padding: 10px 18px; border-radius: 10px; font-weight: 700; cursor: pointer; width: 100%;">
                🔌 USB পোর্ট কানেক্ট করে সরাসরি বোর্ডে ফ্ল্যাশ করুন
            </button>
        </esp-web-install-button>
    </div>
    """
    components.html(flasher_html, height=155)
api_keys_list = st.session_state.get('api_keys', [])

if not api_keys_list:
    st.warning("🔑 শুরু করতে বাম পাশের মেনু (`>`) খুলে কমপক্ষে একটি **Gemini API Key** পয়েন্ট হিসেবে সেভ করুন!")

# --- ক্র্যাশ রিকভারি / কুপন সেভার ব্যানার ---
saved_cp = load_checkpoint()
resume_triggered = False

if saved_cp and not st.session_state.get('ok'):
    st.warning(f"🛡️ **ক্র্যাশ প্রোটেকশন:** `{saved_cp['timestamp']}`-এর একটি অসম্পূর্ণ কাজ সেভ করা আছে (বোর্ড: `{saved_cp['project_data']['board_id']}`)।")
    rc_col1, rc_col2 = st.columns(2)
    with rc_col1:
        if st.button("♻️ এখান থেকেই রিজিউম করুন (কোনো API কুপন খরচ হবে না)", type="primary", use_container_width=True):
            resume_triggered = True
    with rc_col2:
        if st.button("🗑️ সেভ করা কাজ মুছে নতুন শুরু করুন", use_container_width=True):
            clear_checkpoint()
            st.rerun()

BOARDS_CACHE_FILE = os.path.join(WORKSPACE_DIR, 'all_pio_boards_cache.json')

def load_all_esp32_stm32_boards():
    popular_presets = {
        "🤖 অটো ডিটেক্ট (প্রম্পট থেকে AI নিজেই বোর্ড বেছে নেবে)": "",
        "⭐ [ESP32] ESP32-C3 Super Mini / DevKitM-1 (esp32-c3-devkitm-1)": "esp32-c3-devkitm-1",
        "⭐ [ESP32] ESP32-S3 Super Mini / DevKitC-1 (esp32-s3-devkitc-1)": "esp32-s3-devkitc-1",
        "⭐ [ESP32] ESP32 Standard DevKit V1 (esp32dev)": "esp32dev",
        "⭐ [ESP32] ESP32-C6 DevKitC-1 (esp32-c6-devkitc-1)": "esp32-c6-devkitc-1",
        "⭐ [ESP32] ESP32-H2 DevKitM-1 (esp32-h2-devkitm-1)": "esp32-h2-devkitm-1",
        "⭐ [ESP32] ESP32-S2 Mini (lolin_s2_mini)": "lolin_s2_mini",
        "⭐ [ESP32] AI Thinker ESP32-CAM (esp32cam)": "esp32cam",
        "⭐ [STM32] STM32F103C8T6 Blue Pill (bluepill_f103c8)": "bluepill_f103c8",
        "⭐ [STM32] STM32F411CEU6 Black Pill (blackpill_f411ce)": "blackpill_f411ce",
        "⭐ [STM32] STM32F401CCU6 Black Pill (blackpill_f401cc)": "blackpill_f401cc",
        "⭐ [STM32] STM32F407VET6 / Discovery (disco_f407vg)": "disco_f407vg",
        "⭐ [STM32] STM32H743ZI Nucleo (nucleo_h743zi)": "nucleo_h743zi",
        "⭐ [STM32] STM32G071RB Nucleo (nucleo_g071rb)": "nucleo_g071rb",
        "⭐ [STM32] STM32L476RG Nucleo (nucleo_l476rg)": "nucleo_l476rg"
    }

    if os.path.exists(BOARDS_CACHE_FILE):
        try:
            with open(BOARDS_CACHE_FILE, 'r', encoding='utf-8') as f:
                cached = json.load(f)
                if len(cached) > 20:
                    return {**popular_presets, **cached}
        except Exception:
            pass

    dynamic_boards = {}
    rc, stdout, _ = run_cmd([sys.executable, '-m', 'platformio', 'boards', '--json-output'])
    if rc == 0 and stdout.strip():
        try:
            boards_data = json.loads(stdout)
            for b in boards_data:
                plat = b.get('platform', '')
                if plat in ['espressif32', 'ststm32']:
                    tag = "ESP32" if plat == 'espressif32' else "STM32"
                    b_name = b.get('name', b.get('id', ''))
                    b_id = b.get('id', '')
                    mcu = b.get('mcu', '').upper()
                    label = f"[{tag}] {b_name} [{mcu}] ({b_id})"
                    dynamic_boards[label] = b_id
            if dynamic_boards:
                with open(BOARDS_CACHE_FILE, 'w', encoding='utf-8') as f:
                    json.dump(dynamic_boards, f, ensure_ascii=False)
        except Exception:
            pass

    return {**popular_presets, **dynamic_boards}

if 'all_boards_map' not in st.session_state:
    st.session_state['all_boards_map'] = load_all_esp32_stm32_boards()

ALL_BOARDS = st.session_state['all_boards_map']

b_col1, b_col2 = st.columns([2, 1])
with b_col1:
    selected_preset = st.selectbox(
        f"🎯 টার্গেট বোর্ড ({len(ALL_BOARDS)-1}টি ESP32 ও STM32 মডেল • টাইপ করে খুঁজুন):",
        list(ALL_BOARDS.keys())
    )
with b_col2:
    fast_build = st.checkbox("⚡ ইনক্রিমেন্টাল ফাস্ট বিল্ড", value=True)

# --- শুদ্ধ বাংলা ও ইংরেজি ভয়েস ইনপুট ---
with st.expander("🎙️ ভয়েস ইনপুট (শুদ্ধ বাংলা বা ইংরেজিতে বলুন)", expanded=False):
    voice_lang = st.radio(
        "ভয়েস আউটপুট ভাষা নির্বাচন করুন:",
        ["বাংলা (Bengali Script)", "English", "Auto-Detect"],
        horizontal=True
    )
    v_col1, v_col2 = st.columns(2)
    with v_col1:
        audio_val = st.audio_input("সরাসরি রেকর্ড করুন (Browser/Chrome)")
    with v_col2:
        audio_file_up = st.file_uploader("অথবা ফোনের রেকর্ড করা অডিও ফাইল দিন", type=['wav', 'mp3', 'm4a', 'ogg'])

    active_audio = audio_val or audio_file_up
    if active_audio is not None:
        if not api_keys_list:
            st.error("আগে বাম পাশের মেনুতে API Key সেভ করুন!")
        else:
            aid = hash(active_audio.getvalue())
            if st.session_state.get('last_aid') != aid:
                with st.spinner("ভয়েস টেক্সটে রূপান্তর হচ্ছে..."):
                    try:
                        if voice_lang == "বাংলা (Bengali Script)":
                            v_prompt = "Listen to this audio carefully. The user is speaking in Bengali (or mixed with technical English terms like ESP32, STM32, Wi-Fi, LED). Transcribe the exact speech strictly in Bengali Unicode script (বাংলা লিপি). Do NOT write Banglish or English translation. Output ONLY the Bengali text."
                        elif voice_lang == "English":
                            v_prompt = "Transcribe this audio accurately into English text. Output ONLY the text."
                        else:
                            v_prompt = "Transcribe the exact spoken words into text in the same script/language spoken. Output ONLY text."

                        txt, _, _ = call_ai_auto_switch(
                            api_keys_list, 'gemini-3.5-flash-lite', avail_models,
                            [
                                types.Part.from_bytes(data=active_audio.read(), mime_type=active_audio.type or 'audio/wav'),
                                v_prompt
                            ],
                            is_json=False
                        )
                        st.session_state['prompt_text'] = txt
                        st.session_state['last_aid'] = aid
                        st.rerun()
                    except Exception as e:
                        st.error(f"ভয়েস এরর: {e}")

up_col1, up_col2 = st.columns([2, 3])
with up_col1:
    if st.button('📂 ফাইল আপলোড করুন (Pop-up • 2GB Max)', use_container_width=True):
        open_upload_popup()

with up_col2:
    attached = st.session_state.get('uploaded_files_list', [])
    if attached:
        names = ", ".join([f.name for f in attached])
        st.info(f"📎 সংযুক্ত ফাইল ({len(attached)}টি): {names}")
        if st.button("🗑️ ফাইল সরান", key="clear_up"):
            st.session_state['uploaded_files_list'] = []
            st.rerun()

with st.form(key="command_form", clear_on_submit=False):
    default_prompt_val = saved_cp['prompt'] if (saved_cp and not st.session_state['prompt_text']) else st.session_state['prompt_text']
    user_prompt = st.text_area(
        '📝 কমান্ড প্রম্পট এরিয়া (বিস্তারিত লিখুন):',
        value=default_prompt_val,
        height=180,
        placeholder='উদাহরণ: ESP32-C3 Super Mini এর জন্য Wi-Fi AP ও BLE টেস্ট কোড দাও যা বিল্ট-ইন LED ব্লিংক করবে...'
    )
    
    quick_enter_cmd = st.text_input(
        '⚡ কুইক কমান্ড (এখানে লিখে Enter চাপলেই সাথে সাথে প্রসেস শুরু হবে):',
        placeholder='সংক্ষিপ্ত নির্দেশ লিখে Enter চাপুন...'
    )

    modify_old = False
    if st.session_state.get('data'):
        modify_old = st.checkbox(f"♻️ আগের কোডটি (`{st.session_state['data'].board_id}`) পরিবর্তন করুন", value=False)

    f_col1, f_col2 = st.columns([3, 1])
    with f_col1:
        compile_btn = st.form_submit_button('🚀 ফার্মওয়্যার তৈরি ও কম্পাইল করুন (.bin / .elf)', type='primary', use_container_width=True)
    with f_col2:
        code_only_btn = st.form_submit_button('⚡ শুধু কোড লিখুন', use_container_width=True)
final_prompt_text = quick_enter_cmd.strip() if quick_enter_cmd.strip() else user_prompt.strip()
st.session_state['prompt_text'] = final_prompt_text

if compile_btn or code_only_btn or resume_triggered:
    if not resume_triggered and not check_internet_connection():
        st.error("📵 সার্ভারের ইন্টারনেট সংযোগ বিচ্ছিন্ন! সংযোগ ফিরে এলে আবার চেষ্টা করুন।")
        st.stop()
    if not api_keys_list and not resume_triggered:
        st.error('বাম পাশের মেনুতে Gemini API Key সেভ করুন!')
        st.stop()
    if not final_prompt_text and not st.session_state['uploaded_files_list'] and not resume_triggered:
        st.warning('বোর্ডের বিবরণ লিখুন অথবা পপ-আপ থেকে ফাইল আপলোড করুন!')
        st.stop()

    status = st.status('🤖 এজেন্ট কাজ করছে (Crash-Safe Mode)...', expanded=True)
    data = None
    err = None

    # --- যদি ক্র্যাশ/ইন্টারনেট বিচ্ছিন্ন হওয়ার পর রিজিউম করা হয় (কুপন সাশ্রয়ী মোড) ---
    if resume_triggered and saved_cp:
        data = FirmwareProject(**saved_cp['project_data'])
        with open(os.path.join(WORKSPACE_DIR, 'platformio.ini'), 'w', encoding='utf-8') as f:
            f.write(data.platformio_ini)
        with open(os.path.join(WORKSPACE_DIR, 'src', 'main.cpp'), 'w', encoding='utf-8') as f:
            f.write(data.main_cpp)
        status.write(f"♻️ পূর্বের সেভ করা কোড লোড হয়েছে (`{data.board_id}`)। কোনো AI কুপন খরচ না করেই কম্পাইল শুরু হচ্ছে...")
        
        rc, out, stderr = run_cmd(['pio', 'run'])
        if rc == 0:
            bdirs = glob.glob(os.path.join(WORKSPACE_DIR, '.pio', 'build', '*'))
            adir = bdirs[0] if bdirs else ''
            mbin = merge_esp32(adir, data.board_id) if (data.chip_family.upper() == 'ESP32' and adir) else None
            st.session_state.update({'ok': True, 'data': data, 'dir': adir, 'mbin': mbin})
            save_to_history(saved_cp['prompt'], data.model_dump())
            clear_checkpoint()
            status.update(label='✅ রিজিউম বিল্ড সফল হয়েছে!', state='complete', expanded=False)
            st.rerun()
        else:
            err = stderr + '\n' + out
            status.update(label='⚠️ রিজিউম কম্পাইলে এরর পাওয়া গেছে!', state='error')
            st.code(err[-2000:])
    else:
        if not fast_build:
            shutil.rmtree(os.path.join(WORKSPACE_DIR, '.pio', 'build'), ignore_errors=True)
            
        attached_files = st.session_state.get('uploaded_files_list', [])
        ftxt, mparts = process_files(attached_files) if attached_files else ("", [])
        
        preset_id = ALL_BOARDS.get(selected_preset, "")
        board_hint = f"\nMandatory Target PlatformIO Board ID: {preset_id}" if preset_id else ""
        req = f"Instruction: {final_prompt_text}{board_hint}\nFiles:\n{ftxt[:35000]}" if ftxt else f"{final_prompt_text}{board_hint}"
        
        prev_data = st.session_state.get('data')
        if modify_old and prev_data:
            req = f"Modify existing code.\nRequest: {req}\nIni:\n{prev_data.platformio_ini}\nCode:\n{prev_data.main_cpp}"

        loops = 1 if code_only_btn else max_retries

        for i in range(1, loops + 1):
            status.write(f'🧠 ধাপ {i}: AI কোড জেনারেট করছে (Auto-Switch সক্রিয়)...')
            sys_p = 'Expert Embedded Engineer for ALL ESP32 & STM32 series (Developed by LittleboyredHat). Generate valid platformio.ini and src/main.cpp. chip_family: ESP32 or STM32. Add USB CDC flags for C3/S3 if Serial used. Explanation in Bengali.'
            payload = f"Fix errors:\n{err[-3000:]}\nCode:\n{data.main_cpp}\nIni:\n{data.platformio_ini}" if err else (mparts + [req] if mparts else req)
            
            try:
                data, used_model, used_key_num = call_ai_auto_switch(api_keys_list, model_choice, avail_models, payload, sys_p, is_json=True)
                status.write(f'✨ কোড তৈরি হয়েছে (ব্যবহৃত Key #{used_key_num} • মডেল: `{used_model}`)')
                # AI কুপন খরচ হওয়ার সাথে সাথেই চেকপয়েন্ট সেভ করা যাতে ক্র্যাশ করলে আর কুপন খরচ না হয়
                save_checkpoint(final_prompt_text, data.model_dump(), stage="ai_code_generated")
            except Exception as e:
                status.update(label='❌ API এরর!', state='error')
                st.error(str(e))
                break

            if code_only_btn:
                st.session_state.update({'ok': True, 'data': data, 'dir': '', 'mbin': None})
                save_to_history(final_prompt_text, data.model_dump())
                clear_checkpoint()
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
                save_to_history(final_prompt_text, data.model_dump())
                clear_checkpoint()
                status.update(label='✅ ফার্মওয়্যার তৈরি সফল!', state='complete', expanded=False)
                break
            err = stderr + '\n' + out
            if i == loops:
                status.update(label='❌ কম্পাইল ব্যর্থ!', state='error')
                st.code(err[-2000:])

# --- ডাউনলোড বাটন, সরাসরি USB OTG ফ্ল্যাশার এবং সোর্স কোড এরিয়া ---
if st.session_state.get('ok'):
    d = st.session_state['data']
    adir = st.session_state['dir']
    mbin = st.session_state.get('mbin')
    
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
                    st.download_button('🔥 Merged .bin (0x0)', f, os.path.basename(mbin), use_container_width=True)

        # সরাসরি বোর্ডে ফ্ল্যাশ করার অপশন
        if d.chip_family.upper() == 'ESP32' and mbin and os.path.exists(mbin):
            render_web_serial_flasher(mbin, d.board_id)
        elif d.chip_family.upper() == 'STM32':
            st.info("💡 **STM32 বোর্ডে ফ্ল্যাশ করার নির্দেশিকা:** ওপরের **📥 .bin ডাউনলোড** বাটনে ক্লিক করে ফাইলটি নামিয়ে নিন এবং পিসিতে **STM32CubeProgrammer** অথবা ফোনে USB OTG দিয়ে **ZFlasher STM32** অ্যাপ ব্যবহার করে বোর্ডে ফ্ল্যাশ করুন।")

    st.markdown("### 💻 জেনারেট হওয়া সোর্স কোড (ডান কোণায় ক্লিক করে কপি করুন)")
    t1, t2 = st.tabs(['📄 src/main.cpp (Source Code)', '⚙️ platformio.ini (Configuration)'])
    with t1:
        st.code(d.main_cpp, language='cpp')
    with t2:
        st.code(d.platformio_ini, language='ini')
