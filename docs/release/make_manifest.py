import re, hashlib, json, datetime, os, subprocess, zlib

def model_from_header(p):
    src = open(p, encoding='utf-8', errors='ignore').read()
    m = re.search(r'model_data\[\][^=]*=\s*\{(.*?)\};', src, re.S)
    raw = bytes(int(h, 16) for h in re.findall(r'0x([0-9a-fA-F]{2})', m.group(1)))
    return raw

def cfg(p):
    s = open(p, encoding='utf-8', errors='ignore').read()
    out = {}
    for k in ('AI_PLATT_A','AI_PLATT_B','AI_WHEEZE_T_ALERT','AI_WHEEZE_T_CONFIRM',
              'AI_Q_MIN_RMS','AI_VAD_THRESH','AI_UNCERTAIN_THR'):
        m = re.search(rf'#define\s+{k}\s+(-?[\d.]+)f?', s)
        out[k] = float(m.group(1)) if m else None
    return out

def sha_file(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20), b''): h.update(c)
    return h.hexdigest()

build_hdr = 'Train_last/esp32_headers'
dep_hdr   = 'Final_Project_NCKH/AI_Model'

raw_build = model_from_header(f'{build_hdr}/Asthma_Model.h')
raw_dep   = model_from_header(f'{dep_hdr}/Asthma_Model.h')
raw_v9tfl = open('trainV9/asthma_v9_f32.tflite','rb').read()

manifest = {
  "_comment": "Nguon chan ly DUY NHAT cua firmware Asthma AIoT. Sinh tu file that, khong nhap tay.",
  "generated_at": datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
  "generator": "docs/release/make_manifest.py",
  "build": {
    "platformio_env": "env:esp32dev",
    "platformio_ini": "Final_Project_NCKH/Patient_Node/platformio.ini",
    "include_path": "/home/nht/Downloads/AI_Train/Train_last/esp32_headers",
    "board": "esp32-s3-devkitc-1",
    "memory_type": "qio_opi",
    "flags": ["-DAI_USE_FLOAT_MODEL=1"],
    "model_header": f"{build_hdr}/Asthma_Model.h",
    "config_header": f"{build_hdr}/ai_config.h",
    "model_name": "v9",
    "model_bytes": len(raw_build),
  "model_crc32": format(zlib.crc32(raw_build) & 0xFFFFFFFF, '08x'),
    "model_sha256": hashlib.sha256(raw_build).hexdigest(),
    "platt": {"a": cfg(f'{build_hdr}/ai_config.h')['AI_PLATT_A'],
              "b": cfg(f'{build_hdr}/ai_config.h')['AI_PLATT_B']},
    "thresholds": {"T_ALERT": cfg(f'{build_hdr}/ai_config.h')['AI_WHEEZE_T_ALERT'],
                   "T_CONFIRM": cfg(f'{build_hdr}/ai_config.h')['AI_WHEEZE_T_CONFIRM']},
    "threshold_fit_date": "2026-11-04",
    "quality_gate": {"Q_MIN_RMS": cfg(f'{build_hdr}/ai_config.h')['AI_Q_MIN_RMS']},
    "vad_trigger": {"VAD_THRESH": cfg(f'{build_hdr}/ai_config.h')['AI_VAD_THRESH']},
  },
  "deprecated": [
    {
      "path": dep_hdr,
      "reason": "Ban sao 31/10/2026: model v8.1 + Platt v8.3 + nguong cu. KHONG duoc build.",
      "model_bytes": len(raw_dep),
      "model_sha256": hashlib.sha256(raw_dep).hexdigest(),
      "platt": {"a": cfg(f'{dep_hdr}/ai_config.h')['AI_PLATT_A'],
                "b": cfg(f'{dep_hdr}/ai_config.h')['AI_PLATT_B']},
      "thresholds": {"T_ALERT": cfg(f'{dep_hdr}/ai_config.h')['AI_WHEEZE_T_ALERT'],
                     "T_CONFIRM": cfg(f'{dep_hdr}/ai_config.h')['AI_WHEEZE_T_CONFIRM']},
      "marked_on": "2026-11-05",
    },
    {
      "path": "AI_REVIEW_PACKAGE_ASTHMA_AI/00_PROMPT*.md .. 05_*.md + metrics/v9_metrics.json",
      "reason": "Goi gui AI review: dung Platt v9 nhung nguong CU (0.1665/0.3132). Khong mo ta firmware dang nap.",
      "marked_on": "2026-11-05",
    },
  ],
  "reference_artifact": {
    "path": "trainV9/asthma_v9_f32.tflite",
    "bytes": len(raw_v9tfl),
    "sha256": hashlib.sha256(raw_v9tfl).hexdigest(),
    "matches_build_model": hashlib.sha256(raw_v9tfl).hexdigest() == hashlib.sha256(raw_build).hexdigest(),
  },
  "metrics": {
    "source": "bin/replay_v9_metrics.json (tai lap bang bin/replay_v9_metrics.py)",
    "note": "So cuoi cung phai khop voi file JSON nay; KHONG trich comment trong code.",
  },
}
os.makedirs('docs/release', exist_ok=True)
json.dump(manifest, open('docs/release/model_manifest.json','w'), indent=1, ensure_ascii=False)
print(json.dumps(manifest, indent=1, ensure_ascii=False))
