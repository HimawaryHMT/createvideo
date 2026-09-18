import argparse
import io
import json
import os
import re
import shutil
import sys
import time
from generator import assemble, audio_assets, background, render_quiz, tts

# Dam bao terminal Windows in Unicode khong bi loi cp1252
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

FPS = 30
DEFAULT_VOICE_VI = "vi-VN-HoaiMyNeural"
DEFAULT_VOICE_EN = "en-US-ChristopherNeural"


def slug(text):
    text = re.sub(r'[^\w\s-]', '', text.lower())
    return re.sub(r'[-\s]+', '_', text).strip('-_') or 'quiz'


def safe_print(msg):
    try:
        print(msg)
    except Exception:
        try:
            print(msg.encode('ascii', errors='ignore').decode('ascii'))
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description="Tao video TikTok Quiz Tieng Anh 16-18s")
    parser.add_argument("input", nargs="?", default="quiz_input.json")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--work-dir", default="work")
    parser.add_argument("--keep-work", action="store_true")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        raise SystemExit(f"Khong tim thay file: {args.input}")

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    os.makedirs(args.work_dir, exist_ok=True)
    os.makedirs(args.output_dir, exist_ok=True)

    voice_vi = data.get("voice_vi", DEFAULT_VOICE_VI)
    voice_en = data.get("voice_en", DEFAULT_VOICE_EN)
    bg_query = data.get("bg_query", "cozy study library")

    safe_print("[1/5] Lay video background theo chu de (%s)..." % bg_query)
    bg_seed = "quiz|%s|%s" % (data.get("id", "q"), bg_query)
    bg_video_path = background.get_background_video(args.work_dir, query=bg_query, seed=bg_seed)

    safe_print("[2/5] Sinh giong doc song ngu (Viet-Anh) nhip nhanh 16-18s...")
    # 1. Hook / Question (nhanh, gay can)
    hook_text = data.get("hook_text", "3 giây thử tài! Chọn câu đúng:")
    hook_mp3 = os.path.join(args.work_dir, "q_hook.mp3")
    tts.synth(hook_text, voice_vi, hook_mp3, rate="+25%")
    hook_wav = assemble.mp3_to_wav(hook_mp3, os.path.join(args.work_dir, "q_hook.wav"))
    dur_hook = assemble.get_duration(hook_wav)

    # 2. Reveal Vi + En
    correct_k = data.get("correct_key", "B")
    reveal_vi = data.get("reveal_text_vi", f"Đáp án là {correct_k}!")
    reveal_vi_mp3 = os.path.join(args.work_dir, "q_reveal_vi.mp3")
    tts.synth(reveal_vi, voice_vi, reveal_vi_mp3, rate="+25%")
    reveal_vi_wav = assemble.mp3_to_wav(reveal_vi_mp3, os.path.join(args.work_dir, "q_reveal_vi.wav"))
    dur_reveal_vi = assemble.get_duration(reveal_vi_wav)

    reveal_en = data.get("reveal_text_en", "")
    reveal_en_wav = None
    dur_reveal_en = 0.0
    if reveal_en:
        reveal_en_mp3 = os.path.join(args.work_dir, "q_reveal_en.mp3")
        tts.synth(reveal_en, voice_en, reveal_en_mp3, rate="+15%")
        reveal_en_wav = assemble.mp3_to_wav(reveal_en_mp3, os.path.join(args.work_dir, "q_reveal_en.wav"))
        dur_reveal_en = assemble.get_duration(reveal_en_wav)

    # 3. Explanation Voice
    exp = data.get("explanation", {})
    exp_text = exp.get("voice_text", "")
    if not exp_text:
        exp_text = "%s. %s" % (exp.get("main_rule", ""), exp.get("trap_note", ""))
    exp_mp3 = os.path.join(args.work_dir, "q_exp.mp3")
    tts.synth(exp_text, voice_vi, exp_mp3, rate="+25%")
    exp_wav = assemble.mp3_to_wav(exp_mp3, os.path.join(args.work_dir, "q_exp.wav"))
    dur_exp = assemble.get_duration(exp_wav)

    # 4. Outro Voice
    outro_text = data.get("outro_text", "Comment đáp án nhé!")
    outro_mp3 = os.path.join(args.work_dir, "q_outro.mp3")
    tts.synth(outro_text, voice_vi, outro_mp3, rate="+25%")
    outro_wav = assemble.mp3_to_wav(outro_mp3, os.path.join(args.work_dir, "q_outro.wav"))
    dur_outro = assemble.get_duration(outro_wav)

    # Tinh toan Timeline tong the (khoang 16-18s)
    t_question_start = 0.0
    t_countdown_start = max(dur_hook + 0.15, 2.0)
    t_countdown_end = t_countdown_start + 3.0  # Dung 3 giay countdown
    t_reveal_start = t_countdown_end

    reveal_en_offset = t_reveal_start + dur_reveal_vi + 0.08
    t_explain_start = reveal_en_offset + dur_reveal_en + 0.18
    t_outro_start = t_explain_start + dur_exp + 0.18
    # Khoa cung thoi luong trong khoang 16.2s - 17.8s (chuan retention toi da)
    calc_dur = t_outro_start + dur_outro + 0.6
    total_dur = round(min(17.8, max(16.2, calc_dur)), 2)

    timeline = {
        "t_question_start": t_question_start,
        "t_countdown_start": t_countdown_start,
        "t_countdown_end": t_countdown_end,
        "t_reveal_start": t_reveal_start,
        "t_explain_start": t_explain_start,
        "t_outro_start": t_outro_start,
        "total_dur": total_dur,
    }

    safe_print("    [Timeline] Hook: 0 -> %.2fs | Countdown: %.2f -> %.2fs | Reveal: %.2fs | Explain: %.2fs | Outro: %.2fs -> %.2fs" % (
        dur_hook, t_countdown_start, t_countdown_end, t_reveal_start, t_explain_start, t_outro_start, total_dur
    ))
    safe_print("    [Tong thoi luong]: %.2f giay (Chuan muc tieu 16-18s)" % total_dur)

    safe_print("[3/5] Render khung hinh Quiz HD 1080x1920 (Toi uu toc do cao)...")
    frame_dir = os.path.join(args.work_dir, "frames_quiz")
    render_quiz.render_all_frames(data, timeline, frame_dir)

    safe_print("[4/5] Mix am thanh da tang (Voice + SFX Tick 3s, Ding, Pop, Whoosh + Lofi BGM)...")
    sfx = audio_assets.ensure_sfx(args.work_dir)
    bgm_path = audio_assets.get_lofi_bgm(args.work_dir)

    sfx_items = []
    if sfx.get("pop"):
        sfx_items.append((sfx["pop"], 0.06))
    if sfx.get("tick"):
        sfx_items.append((sfx["tick"], t_countdown_start + 0.05))
        sfx_items.append((sfx["tick"], t_countdown_start + 1.05))
        sfx_items.append((sfx["tick"], t_countdown_start + 2.05))
    if sfx.get("ding"):
        sfx_items.append((sfx["ding"], t_reveal_start))
    if sfx.get("whoosh"):
        sfx_items.append((sfx["whoosh"], max(0.0, t_explain_start - 0.12)))
        sfx_items.append((sfx["whoosh"], max(0.0, t_outro_start - 0.12)))

    voice_items = [
        (hook_wav, 0.12),
        (reveal_vi_wav, t_reveal_start + 0.08),
    ]
    if reveal_en_wav:
        voice_items.append((reveal_en_wav, reveal_en_offset))
    voice_items.append((exp_wav, t_explain_start + 0.15))
    voice_items.append((outro_wav, t_outro_start + 0.12))

    audio_wav = os.path.join(args.work_dir, "quiz_audio.wav")
    assemble.build_audio(voice_items, total_dur, audio_wav, sfx_items=sfx_items)

    safe_print("[5/5] Encode MP4 bang FFmpeg (Video Background + Frame PNG Overlay + Audio)...")
    out_file = "quiz_%s_%d.mp4" % (slug(data.get("id", "video")), int(time.time()))
    out_path = os.path.join(args.output_dir, out_file)
    assemble.encode_video(
        frame_dir, audio_wav, out_path,
        fps=FPS, bg_video_path=bg_video_path, duration=total_dur, bgm_path=bgm_path
    )

    if not args.keep_work:
        shutil.rmtree(frame_dir, ignore_errors=True)
        for w_file in [hook_wav, reveal_vi_wav, reveal_en_wav, exp_wav, outro_wav, audio_wav]:
            if w_file and os.path.exists(w_file):
                try:
                    os.remove(w_file)
                except Exception:
                    pass

    safe_print("")
    safe_print("=====================================================================")
    safe_print("[THANH CONG] VIDEO QUIZ DA TAO XONG: %s" % out_path)
    safe_print("[THONG SO] Thoi luong: %.1f giay | 1080x1920 (9:16) | 30fps" % total_dur)
    safe_print("=====================================================================")
    caption = data.get("caption", "")
    hashtags = data.get("hashtags", "")
    full_caption = " ".join(x for x in [caption, hashtags] if x)
    if full_caption:
        safe_print("[CAPTION DANG TIKTOK/REELS]:")
        safe_print(full_caption)
        safe_print("=====================================================================")


if __name__ == "__main__":
    main()
