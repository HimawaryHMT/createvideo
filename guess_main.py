import argparse
import io
import json
import os
import re
import shutil
import sys
import time
from generator import assemble, audio_assets, background, render_guess, tts

# Dam bao terminal Windows in Unicode khong bi loi cp1252
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

FPS = 30
DEFAULT_VOICE_VI = "vi-VN-HoaiMyNeural"
DEFAULT_VOICE_EN = "en-US-ChristopherNeural"

DEFAULT_SAMPLE = {
    "id": "guess_sample",
    "word_vi": "Kiên trì / Bền chí",
    "word_en": "PERSISTENT",
    "first_letter": "P",
    "word_length": 10,
    "ipa": "/pərˈsɪs.tənt/",
    "part_of_speech": "adjective",
    "example_en": "Be persistent and you will succeed.",
    "example_vi": "Hãy kiên trì và bạn sẽ thành công.",
    "hook_text": "Bạn có thể đoán từ này trong vòng 3 giây?",
    "reveal_voice_vi": "Đáp án chính xác là",
    "outro_text": "Bạn đoán đúng không? Thả tim và comment đáp án nhé!",
    "bg_query": "running motivation mountain sunrise",
    "caption": "Thử thách 3 giây đoán từ tiếng Anh! Bạn đoán được không? #tienganh #doantu #englishquiz",
    "hashtags": "#tienganh #learnontiktok #vocabulary #doantu #hoctienganh"
}


def slug(text):
    text = re.sub(r'[^\w\s-]', '', text.lower())
    return re.sub(r'[-\s]+', '_', text).strip('-_') or 'guess'


def safe_print(msg):
    try:
        print(msg)
    except Exception:
        try:
            print(msg.encode('ascii', errors='ignore').decode('ascii'))
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description="Tao video TikTok Doan Tu Tieng Anh 3s (Wordle-style)")
    parser.add_argument("input", nargs="?", default="guess_input.json")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--work-dir", default="work")
    parser.add_argument("--keep-work", action="store_true")
    parser.add_argument("--test", action="store_true", help="Chay thu nghiem voi du lieu mau neu chua co input")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        if args.test or args.input == "guess_input.json":
            safe_print("[Thong bao] Khong tim thay %s, su dung du lieu mau de chay..." % args.input)
            data = DEFAULT_SAMPLE
        else:
            raise SystemExit(f"Khong tim thay file input: {args.input}")
    else:
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)

    os.makedirs(args.work_dir, exist_ok=True)
    os.makedirs(args.output_dir, exist_ok=True)

    voice_vi = data.get("voice_vi", DEFAULT_VOICE_VI)
    voice_en = data.get("voice_en", DEFAULT_VOICE_EN)
    bg_query = data.get("bg_query", "focus study library")

    safe_print("[1/5] Lay video background theo chu de (%s)..." % bg_query)
    bg_seed = "guess|%s|%s" % (data.get("id", "g"), bg_query)
    bg_video_path = background.get_background_video(args.work_dir, query=bg_query, seed=bg_seed)

    safe_print("[2/5] Sinh giong doc song ngu AI (Hook 3s, Reveal, Example, Outro)...")
    # 1. Hook (Tieng Viet, nhanh, day kich tinh trong 3s dau)
    hook_text = data.get("hook_text", "Bạn có thể đoán từ này trong vòng 3 giây?")
    hook_text = hook_text.replace("5 giây", "3 giây")
    hook_mp3 = os.path.join(args.work_dir, "g_hook.mp3")
    tts.synth(hook_text, voice_vi, hook_mp3, rate="+25%")
    hook_wav = assemble.mp3_to_wav(hook_mp3, os.path.join(args.work_dir, "g_hook.wav"))
    dur_hook = assemble.get_duration(hook_wav)

    # 2. Reveal Vi (Chi doc phan tieng Viet thuan de khong bi doc tu tieng Anh theo giong Viet)
    word_en = data.get("word_en", "PERSISTENT").strip().upper()
    raw_reveal_vi = data.get("reveal_voice_vi", "Đáp án chính xác là")
    reveal_vi = re.sub(re.escape(word_en), "", raw_reveal_vi, flags=re.IGNORECASE)
    reveal_vi = re.sub(r'[:!.,?\s]+$', '', reveal_vi).strip() or "Đáp án chính xác là"
    reveal_vi_mp3 = os.path.join(args.work_dir, "g_reveal_vi.mp3")
    tts.synth(reveal_vi, voice_vi, reveal_vi_mp3, rate="+20%")
    reveal_vi_wav = assemble.mp3_to_wav(reveal_vi_mp3, os.path.join(args.work_dir, "g_reveal_vi.wav"))
    dur_reveal_vi = assemble.get_duration(reveal_vi_wav)

    # 3. Reveal En (Tieng Anh ban ngu, phat am chuan)
    reveal_en_mp3 = os.path.join(args.work_dir, "g_reveal_en.mp3")
    tts.synth(word_en, voice_en, reveal_en_mp3, rate="+10%")
    reveal_en_wav = assemble.mp3_to_wav(reveal_en_mp3, os.path.join(args.work_dir, "g_reveal_en.wav"))
    dur_reveal_en = assemble.get_duration(reveal_en_wav)

    # 4. Example En (Tieng Anh)
    example_en = data.get("example_en", "")
    example_en_wav = None
    dur_example_en = 0.0
    if example_en:
        ex_mp3 = os.path.join(args.work_dir, "g_example_en.mp3")
        tts.synth(example_en, voice_en, ex_mp3, rate="+12%")
        example_en_wav = assemble.mp3_to_wav(ex_mp3, os.path.join(args.work_dir, "g_example_en.wav"))
        dur_example_en = assemble.get_duration(example_en_wav)

    # 5. Outro Voice (Tieng Viet)
    outro_text = data.get("outro_text", "Bạn đoán đúng không? Thả tim và comment đáp án nhé!")
    outro_mp3 = os.path.join(args.work_dir, "g_outro.mp3")
    tts.synth(outro_text, voice_vi, outro_mp3, rate="+25%")
    outro_wav = assemble.mp3_to_wav(outro_mp3, os.path.join(args.work_dir, "g_outro.wav"))
    dur_outro = assemble.get_duration(outro_wav)

    # Tinh toan Timeline tong the (Chuan format 3s countdown)
    t_hook_start = 0.0
    t_countdown_start = max(dur_hook + 0.15, 2.5)
    t_countdown_end = t_countdown_start + 3.0    # Dung 3 giay countdown
    t_reveal_start = t_countdown_end

    reveal_en_offset = t_reveal_start + 0.08 + dur_reveal_vi + 0.05
    t_example_start = reveal_en_offset + dur_reveal_en + 0.15
    t_outro_start = t_example_start + (dur_example_en if example_en_wav else 1.8) + 0.18
    calc_dur = t_outro_start + dur_outro + 0.6
    total_dur = round(calc_dur, 2)

    timeline = {
        "t_hook_start": t_hook_start,
        "t_countdown_start": t_countdown_start,
        "t_countdown_end": t_countdown_end,
        "t_reveal_start": t_reveal_start,
        "t_example_start": t_example_start,
        "t_outro_start": t_outro_start,
        "total_dur": total_dur,
    }

    safe_print("    [Timeline] Hook: 0 -> %.2fs | Countdown 3s: %.2f -> %.2fs | Reveal: %.2fs | Example: %.2fs | Outro: %.2fs -> %.2fs" % (
        dur_hook, t_countdown_start, t_countdown_end, t_reveal_start, t_example_start, t_outro_start, total_dur
    ))
    safe_print("    [Tong thoi luong]: %.2f giay (Chuan retention cao)" % total_dur)

    safe_print("[3/5] Render khung hinh Doan Tu Wordle HD 1080x1920...")
    frame_dir = os.path.join(args.work_dir, "frames_guess")
    render_guess.render_all_frames(data, timeline, frame_dir)

    safe_print("[4/5] Mix am thanh da tang (Am thanh Pop em ai, 3 Ticks, Ding Chuong + Lofi BGM)...")
    sfx = audio_assets.ensure_sfx(args.work_dir, force_refresh=True)
    bgm_path = audio_assets.get_lofi_bgm(args.work_dir)

    sfx_items = []
    # Chi su dung tieng chime/pop nhe nhang o dau video, loai bo tieng whoosh gat tai
    if sfx.get("pop"):
        sfx_items.append((sfx["pop"], 0.08))
    if sfx.get("whoosh"):
        sfx_items.append((sfx["whoosh"], max(0.0, t_example_start - 0.12)))
        sfx_items.append((sfx["whoosh"], max(0.0, t_outro_start - 0.12)))

    if sfx.get("tick"):
        # 3 tieng tick don dap ung voi 3 -> 2 -> 1
        for sec in range(3):
            sfx_items.append((sfx["tick"], t_countdown_start + sec * 1.0 + 0.05))
    if sfx.get("ding"):
        sfx_items.append((sfx["ding"], t_reveal_start))

    voice_items = [
        (hook_wav, 0.12),
        (reveal_vi_wav, t_reveal_start + 0.08),
        (reveal_en_wav, reveal_en_offset),
    ]
    if example_en_wav:
        voice_items.append((example_en_wav, t_example_start + 0.15))
    voice_items.append((outro_wav, t_outro_start + 0.12))

    audio_wav = os.path.join(args.work_dir, "guess_audio.wav")
    assemble.build_audio(voice_items, total_dur, audio_wav, sfx_items=sfx_items)

    safe_print("[5/5] Encode MP4 bang FFmpeg (Video Background + Frame PNG Overlay + Audio)...")
    out_file = "guess_%s_%d.mp4" % (slug(data.get("id", "video")), int(time.time()))
    out_path = os.path.join(args.output_dir, out_file)
    assemble.encode_video(
        frame_dir, audio_wav, out_path,
        fps=FPS, bg_video_path=bg_video_path, duration=total_dur, bgm_path=bgm_path
    )

    if not args.keep_work:
        shutil.rmtree(frame_dir, ignore_errors=True)
        for w_file in [hook_wav, reveal_vi_wav, reveal_en_wav, example_en_wav, outro_wav, audio_wav]:
            if w_file and os.path.exists(w_file):
                try:
                    os.remove(w_file)
                except Exception:
                    pass

    safe_print("")
    safe_print("=====================================================================")
    safe_print("[THANH CONG] VIDEO DOAN TU 3S DA TAO XONG: %s" % out_path)
    safe_print("[THONG SO] Thoi luong: %.1f giay | 1080x1920 (9:16) | 30fps" % total_dur)
    safe_print("=====================================================================")
    caption = data.get("caption", "").replace("5 giây", "3 giây")
    hashtags = data.get("hashtags", "")
    full_caption = " ".join(x for x in [caption, hashtags] if x)
    if full_caption:
        safe_print("[CAPTION DANG TIKTOK/REELS]:")
        safe_print(full_caption)
        safe_print("=====================================================================")


if __name__ == "__main__":
    main()
