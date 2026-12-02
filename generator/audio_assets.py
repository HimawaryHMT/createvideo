import os
import math
import wave
import struct
import random
import urllib.request

SR = 48000
CH = 2
SW = 2

LOFI_MUSIC_URLS = [
    "https://cdn.pixabay.com/download/audio/2022/05/27/audio_1808fbf07a.mp3?filename=lofi-study-112191.mp3",
    "https://cdn.pixabay.com/download/audio/2022/01/18/audio_d0a13f69d2.mp3?filename=chill-abstract-intention-12099.mp3",
]


def ensure_sfx(work_dir: str, force_refresh: bool = False) -> dict:
    """Tao hoac lay file hieu ung am thanh (SFX) chuan 44.1kHz stereo."""
    os.makedirs(work_dir, exist_ok=True)
    whoosh_path = os.path.join(work_dir, "sfx_whoosh.wav")
    pop_path = os.path.join(work_dir, "sfx_pop.wav")
    tick_path = os.path.join(work_dir, "sfx_tick.wav")
    ding_path = os.path.join(work_dir, "sfx_ding.wav")

    if force_refresh or not os.path.exists(whoosh_path) or os.path.getsize(whoosh_path) == 0:
        _generate_whoosh(whoosh_path)
    if force_refresh or not os.path.exists(pop_path) or os.path.getsize(pop_path) == 0:
        _generate_pop(pop_path)
    if force_refresh or not os.path.exists(tick_path) or os.path.getsize(tick_path) == 0:
        _generate_clock_tick(tick_path)
    if force_refresh or not os.path.exists(ding_path) or os.path.getsize(ding_path) == 0:
        _generate_correct_ding(ding_path)

    return {
        "whoosh": whoosh_path,
        "pop": pop_path,
        "tick": tick_path,
        "ding": ding_path,
    }


def _generate_whoosh(filename: str, dur: float = 0.28):
    """Tao am thanh luot gio Whoosh cuc em diu, mem mai, khong bi choi tai."""
    n_samples = int(dur * SR)
    with wave.open(filename, "wb") as w:
        w.setnchannels(CH)
        w.setsampwidth(SW)
        w.setframerate(SR)
        frames = bytearray()
        phase = 0.0
        last_noise = 0.0
        for i in range(n_samples):
            t = i / SR
            p = i / n_samples
            env = math.sin(math.pi * p) ** 3
            # Tang tan so nhe nhang trong dai tram - trung (160Hz - 340Hz)
            freq = 160.0 + 180.0 * math.sin(math.pi * p)
            phase += 2.0 * math.pi * freq / SR
            # Loc low-pass tieng gio (~350Hz) de loai bo hoan toan tap am trang gat tai
            raw_noise = (random.random() * 2.0 - 1.0)
            last_noise += 0.08 * (raw_noise - last_noise)
            sig = (math.sin(phase) * 0.50 + last_noise * 0.50) * env * 0.16
            val = int(max(-1.0, min(1.0, sig)) * 32767)
            frames.extend(struct.pack("<hh", val, val))
        w.writeframes(frames)


def _generate_pop(filename: str, dur: float = 0.22):
    """Tao am thanh Pop / Chime thuy tinh nhe nhang, trong treo va em ai khi bat dau video."""
    n_samples = int(dur * SR)
    with wave.open(filename, "wb") as w:
        w.setnchannels(CH)
        w.setsampwidth(SW)
        w.setframerate(SR)
        frames = bytearray()
        phase1 = 0.0
        phase2 = 0.0
        f1 = 587.33   # D5 - am sac am ap, vui tuoi
        f2 = 1174.66  # D6 - hoa am thanh thoat, trong treo
        for i in range(n_samples):
            t = i / SR
            # Smooth attack 6ms de bo hoan toan tieng click gai tai
            attack = min(1.0, t / 0.006)
            decay = math.exp(-16.0 * t)
            env = attack * decay
            phase1 += 2.0 * math.pi * f1 / SR
            phase2 += 2.0 * math.pi * f2 / SR
            sig = (math.sin(phase1) * 0.70 + math.sin(phase2) * 0.25) * env * 0.25
            val = int(max(-1.0, min(1.0, sig)) * 32767)
            frames.extend(struct.pack("<hh", val, val))
        w.writeframes(frames)



def _generate_clock_tick(filename: str, dur: float = 0.08):
    """Tao am thanh tick dong ho co hoc cho 3s countdown."""
    n_samples = int(dur * SR)
    with wave.open(filename, "wb") as w:
        w.setnchannels(CH)
        w.setsampwidth(SW)
        w.setframerate(SR)
        frames = bytearray()
        for i in range(n_samples):
            t = i / SR
            env = math.exp(-65.0 * t)
            noise = (random.random() * 2.0 - 1.0)
            tone = math.sin(2.0 * math.pi * 1400.0 * t)
            sig = (tone * 0.6 + noise * 0.4) * env * 0.55
            val = int(max(-1.0, min(1.0, sig)) * 32767)
            frames.extend(struct.pack("<hh", val, val))
        w.writeframes(frames)


def _generate_correct_ding(filename: str, dur: float = 0.65):
    """Tao am thanh chuong reo Ding vui tuoi khi tiet lo dap an dung."""
    n_samples = int(dur * SR)
    with wave.open(filename, "wb") as w:
        w.setnchannels(CH)
        w.setsampwidth(SW)
        w.setframerate(SR)
        frames = bytearray()
        for i in range(n_samples):
            t = i / SR
            env = math.exp(-7.0 * t)
            # Am thanh chuong ket hop harmonic C6 (1046Hz) va C7 (2093Hz)
            f1 = 1046.5
            f2 = 2093.0
            f3 = 1318.5  # E6 tao hop am vui tuoi Major
            tone = (
                math.sin(2.0 * math.pi * f1 * t) * 0.50 +
                math.sin(2.0 * math.pi * f2 * t) * 0.28 +
                math.sin(2.0 * math.pi * f3 * t) * 0.22
            )
            sig = tone * env * 0.60
            val = int(max(-1.0, min(1.0, sig)) * 32767)
            frames.extend(struct.pack("<hh", val, val))
        w.writeframes(frames)


def get_lofi_bgm(work_dir: str) -> str:
    """Tai va luu cache 1 track nhac Lofi chill nhe nhang."""
    os.makedirs(work_dir, exist_ok=True)
    bgm_path = os.path.join(work_dir, "lofi_bgm.mp3")
    if os.path.exists(bgm_path) and os.path.getsize(bgm_path) > 100000:
        return bgm_path

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }
    for url in LOFI_MUSIC_URLS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp, open(bgm_path, "wb") as f:
                f.write(resp.read())
            if os.path.exists(bgm_path) and os.path.getsize(bgm_path) > 100000:
                print("    [BGM] Tai thanh cong nhac nen Lofi: %s" % bgm_path)
                return bgm_path
        except Exception as e:
            print("    [BGM] Khong tai duoc %s (%s), thu link tiep theo..." % (url, e))

    return ""
