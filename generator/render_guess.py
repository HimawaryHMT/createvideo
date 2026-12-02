import os
import shutil
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30
FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")


@lru_cache(maxsize=32)
def _font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    path = os.path.join(FONT_DIR, "BeVietnamPro-%s.ttf" % weight)
    if not os.path.exists(path):
        path = os.path.join(FONT_DIR, "BeVietnamPro-Regular.ttf")
    return ImageFont.truetype(path, size)


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if not cur or draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, weight, start_size, max_width, max_height, min_size=20, line_height=1.28):
    size = start_size
    while size > min_size:
        font = _font(weight, size)
        lines = wrap_text(draw, text, font, max_width)
        block_h = len(lines) * size * line_height
        if block_h <= max_height:
            return font, lines, block_h, size
        size -= 2
    font = _font(weight, min_size)
    lines = wrap_text(draw, text, font, max_width)
    return font, lines, len(lines) * min_size * line_height, min_size


def draw_text_alpha(d, xy, text, font, fill_rgb, alpha, anchor_center_x=None, shadow=True):
    if alpha <= 0:
        return
    x, y = xy
    if anchor_center_x is not None:
        x = anchor_center_x - d.textlength(text, font=font) / 2
        xy = (x, y)

    if shadow and alpha > 30:
        shadow_a = int(alpha * 0.45)
        d.text((x + 2, y + 3), text, font=font, fill=(0, 0, 0, shadow_a))

    d.text(xy, text, font=font, fill=(*fill_rgb, int(alpha)))


def draw_dark_card(d, card_x, card_y, card_w, card_h, alpha, bg_rgba=(12, 18, 28, 195), border_rgba=(255, 255, 255, 45), radius=32):
    r, g, b, a_bg = bg_rgba
    br, bg, bb, a_br = border_rgba
    fill = (r, g, b, int(a_bg * (alpha / 255.0)))
    outline = (br, bg, bb, int(a_br * (alpha / 255.0)))

    d.rounded_rectangle(
        [card_x, card_y, card_x + card_w, card_y + card_h],
        radius=radius,
        fill=fill,
        outline=outline,
        width=2
    )


def draw_pill_badge(d, center_x, top_y, text, font, alpha, fill_rgba, border_rgba, text_rgb):
    text_w = d.textlength(text, font=font)
    pad_x = 24
    pad_y = 10
    pill_w = text_w + pad_x * 2
    pill_h = font.size + pad_y * 2
    x0 = center_x - pill_w // 2
    y0 = top_y

    r, g, b, a_bg = fill_rgba
    br, bg, bb, a_br = border_rgba

    d.rounded_rectangle(
        [x0, y0, x0 + pill_w, y0 + pill_h],
        radius=16,
        fill=(r, g, b, int(a_bg * (alpha / 255.0))),
        outline=(br, bg, bb, int(a_br * (alpha / 255.0))),
        width=2
    )
    d.text((x0 + pad_x, y0 + pad_y - 1), text, font=font, fill=(*text_rgb, int(alpha)))


def precompute_layouts(data):
    dummy = Image.new("RGBA", (100, 100))
    d = ImageDraw.Draw(dummy)
    margin_x = 52
    card_w = W - margin_x * 2

    # 1. Word Vietnamese text layout
    word_vi = data.get("word_vi", "")
    vi_font, vi_lines, vi_h, _ = fit_text(
        d, word_vi, "Black", 56, card_w - 60, 160, 32, 1.25
    )

    # 2. Example layout
    ex_en = data.get("example_en", "")
    en_font, en_lines, en_h, _ = fit_text(
        d, "“" + ex_en + "”", "Bold", 34, card_w - 80, 150, 24, 1.3
    )

    ex_vi = data.get("example_vi", "")
    ex_vi_font, ex_vi_lines, ex_vi_h, _ = fit_text(
        d, ex_vi, "Medium", 30, card_w - 80, 140, 22, 1.3
    )

    return {
        "vi": (vi_font, vi_lines, vi_h),
        "ex_en": (en_font, en_lines, en_h),
        "ex_vi": (ex_vi_font, ex_vi_lines, ex_vi_h),
    }


def render_guess_frame(data, t, timeline, d, layouts):
    t_countdown_start = timeline["t_countdown_start"]
    t_countdown_end = timeline["t_countdown_end"]
    t_reveal_start = timeline["t_reveal_start"]
    t_example_start = timeline.get("t_example_start", t_reveal_start + 2.5)
    t_outro_start = timeline.get("t_outro_start", t_example_start + 2.5)

    margin_x = 52
    card_w = W - margin_x * 2

    # --- 1. Hook Punch-In & Top Badge (0 - 3s) ---
    hook_prog = min(1.0, t / 0.45)
    alpha = int(255 * hook_prog)

    # Top Challenge Badge (Position Y ~ 200)
    badge_y = 200
    badge_font = _font("ExtraBold", 28)
    draw_pill_badge(
        d, W // 2, badge_y,
        "🔥 THỬ THÁCH 3 GIÂY • ĐOÁN TỪ TIẾNG ANH 🔥",
        badge_font, alpha,
        fill_rgba=(220, 38, 38, 220),       # Vibrant Crimson Red
        border_rgba=(254, 202, 202, 180),
        text_rgb=(255, 255, 255)
    )

    # --- 2. Main Vietnamese Word Card (Y ~ 285) ---
    card_y = 285
    card_h = 295
    draw_dark_card(
        d, margin_x, card_y, card_w, card_h, alpha,
        bg_rgba=(10, 16, 28, 215),
        border_rgba=(59, 130, 246, 75),
        radius=28
    )

    # Sub-header inside card
    sub_font = _font("SemiBold", 25)
    draw_text_alpha(
        d, (0, card_y + 26),
        "TỪ TIẾNG ANH NÀO CÓ NGHĨA LÀ:",
        sub_font, (148, 163, 184), alpha, anchor_center_x=W // 2
    )

    # Big Vietnamese Meaning
    vi_font, vi_lines, vi_h = layouts["vi"]
    cur_y = card_y + 72 + (110 - vi_h) // 2
    for line in vi_lines:
        draw_text_alpha(
            d, (0, cur_y), line, vi_font,
            (255, 255, 255), alpha, anchor_center_x=W // 2
        )
        cur_y += int(vi_font.size * 1.25)

    # Hint Pill underneath Vietnamese word
    word_en = data.get("word_en", "").strip().upper()
    word_len = len(word_en)
    first_letter = data.get("first_letter", word_en[:1] if word_en else "?").upper()
    part_of_speech = data.get("part_of_speech", "").strip().lower()

    hint_text = f"Gợi ý: {word_len} chữ cái  •  Bắt đầu bằng chữ '{first_letter}'"
    if part_of_speech:
        hint_text += f"  •  ({part_of_speech})"

    hint_font = _font("Medium", 23)
    draw_pill_badge(
        d, W // 2, card_y + card_h - 52,
        hint_text, hint_font, alpha,
        fill_rgba=(30, 41, 59, 200),
        border_rgba=(100, 116, 139, 100),
        text_rgb=(226, 232, 240)
    )

    # --- 3. Wordle-style Letter Boxes (Y ~ 625) ---
    is_revealed = (t >= t_reveal_start)
    box_row_y = 625

    # Calculate optimal tile size
    max_row_w = card_w - 20
    gap = 12 if word_len <= 8 else 8
    box_w = min(100, int((max_row_w - (word_len - 1) * gap) / max(1, word_len)))
    box_h = int(box_w * 1.22)
    total_boxes_w = word_len * box_w + (word_len - 1) * gap
    start_box_x = (W - total_boxes_w) // 2

    # Draw Letter Boxes
    box_font = _font("Black", int(box_w * 0.58))

    for idx, ch in enumerate(word_en):
        bx = start_box_x + idx * (box_w + gap)
        by = box_row_y

        is_first = (idx == 0)
        show_letter = is_first or is_revealed

        if is_revealed:
            # Reveal phase: Emerald Green celebration box
            bg_rgba = (5, 150, 105, 230)       # Emerald #059669
            border_rgba = (110, 231, 183, 220) # Light Emerald Glow
            letter_color = (255, 255, 255)
            letter_char = ch
        elif is_first:
            # Guessing phase: First letter revealed in Gold/Cyan
            # Pulsing effect on the first box to catch eyes immediately
            pulse = 1.0 + 0.05 * math.sin(t * 5.0)
            bg_rgba = (15, 23, 42, 230)
            border_rgba = (250, 204, 21, 230)  # Gold border
            letter_color = (254, 240, 138)     # Bright yellow
            letter_char = ch
        else:
            # Guessing phase: Hidden letter boxes
            bg_rgba = (15, 23, 42, 190)
            border_rgba = (71, 85, 105, 130)
            letter_color = (148, 163, 184)
            letter_char = "_"

        # Draw tile
        d.rounded_rectangle(
            [bx, by, bx + box_w, by + box_h],
            radius=16,
            fill=(bg_rgba[0], bg_rgba[1], bg_rgba[2], int(bg_rgba[3] * (alpha / 255.0))),
            outline=(border_rgba[0], border_rgba[1], border_rgba[2], int(border_rgba[3] * (alpha / 255.0))),
            width=3 if (is_first or is_revealed) else 2
        )

        # Draw letter / underscore inside tile
        ch_w = d.textlength(letter_char, font=box_font)
        ch_x = bx + (box_w - ch_w) / 2
        # Vertical adjustment for underscore vs letters
        ch_y = by + (box_h - box_font.size) / 2 - (6 if letter_char == "_" else 3)
        draw_text_alpha(d, (ch_x, ch_y), letter_char, box_font, letter_color, alpha)

    # --- 4. Middle Dynamic Section: Countdown or Reveal Success (Y ~ 790 - 1050) ---
    timer_area_y = box_row_y + box_h + 38

    if t < t_countdown_start:
        # Pre-countdown hint (0 -> 2.5s)
        draw_text_alpha(
            d, (0, timer_area_y + 35),
            "Chuẩn bị... 3 giây thử tài bắt đầu!",
            _font("SemiBold", 30), (250, 204, 21), alpha, anchor_center_x=W // 2
        )
    elif t < t_countdown_end:
        # ACTIVE 3-SECOND COUNTDOWN!
        cd_elapsed = t - t_countdown_start
        cd_total = t_countdown_end - t_countdown_start
        cd_left = max(0.0, cd_total - cd_elapsed)
        number_shown = str(max(1, math.ceil(cd_left)))

        # Pulsing number on each second
        sec_frac = cd_elapsed - math.floor(cd_elapsed)
        pulse_scale = 1.0 + 0.18 * math.sin(sec_frac * math.pi)

        # Energy Progress Bar
        bar_w = card_w - 40
        bar_h = 16
        bar_x = margin_x + 20
        bar_y = timer_area_y + 115

        # Background track
        draw_dark_card(d, bar_x, bar_y, bar_w, bar_h, alpha, bg_rgba=(255, 255, 255, 30), border_rgba=(255, 255, 255, 40), radius=8)

        fill_ratio = max(0.0, min(1.0, cd_left / cd_total))
        fill_w = int(bar_w * fill_ratio)
        
        # Urgency color shift: 3 = Yellow, 2 = Orange, 1 = Red
        if cd_left > 2.0:
            bar_color = (234, 179, 8)     # Yellow
            text_color = (250, 204, 21)
        elif cd_left > 1.0:
            bar_color = (249, 115, 22)    # Orange
            text_color = (251, 146, 60)
        else:
            bar_color = (239, 68, 68)     # Crimson Red
            text_color = (248, 113, 113)

        if fill_w > 8:
            d.rounded_rectangle(
                [bar_x, bar_y, bar_x + fill_w, bar_y + bar_h],
                radius=8,
                fill=(bar_color[0], bar_color[1], bar_color[2], int(230 * (alpha / 255.0))),
                outline=(255, 255, 255, int(200 * (alpha / 255.0))),
                width=1
            )

        # Big Countdown Number
        cd_font = _font("Black", int(56 * pulse_scale))
        draw_text_alpha(
            d, (0, timer_area_y + 18),
            f"⏱️ THỜI GIAN CÒN LẠI: {number_shown}S",
            cd_font, text_color, alpha, anchor_center_x=W // 2
        )
    else:
        # REVEALED! Display Correct Word & Pronunciation
        draw_text_alpha(
            d, (0, timer_area_y + 10),
            "🎉 ĐÁP ÁN CHÍNH XÁC LÀ:",
            _font("Bold", 30), (52, 211, 153), alpha, anchor_center_x=W // 2
        )

        ipa = data.get("ipa", "")
        ipa_display = f"{word_en}  {ipa}".strip()
        draw_text_alpha(
            d, (0, timer_area_y + 56),
            ipa_display,
            _font("ExtraBold", 38), (254, 240, 138), alpha, anchor_center_x=W // 2
        )

    # --- 5. Example Sentence Card (Revealed Phase, Y ~ 1040) ---
    if t >= t_example_start:
        ex_alpha = min(255, int(255 * (t - t_example_start) / 0.45))
        ex_card_y = 1040
        ex_card_h = 290

        draw_dark_card(
            d, margin_x, ex_card_y, card_w, ex_card_h, ex_alpha,
            bg_rgba=(15, 23, 42, 225),
            border_rgba=(34, 197, 94, 85),
            radius=26
        )

        # Badge: Ví dụ thực tế
        draw_pill_badge(
            d, W // 2, ex_card_y + 20,
            "📖 CÂU VÍ DỤ THỰC TẾ",
            _font("Bold", 23), ex_alpha,
            fill_rgba=(16, 185, 129, 190),
            border_rgba=(110, 231, 183, 150),
            text_rgb=(255, 255, 255)
        )

        # English Sentence
        en_font, en_lines, en_h = layouts["ex_en"]
        ey = ex_card_y + 78
        for l in en_lines:
            draw_text_alpha(
                d, (0, ey), l, en_font,
                (56, 189, 248), ex_alpha, anchor_center_x=W // 2  # Sky blue
            )
            ey += int(en_font.size * 1.3)

        # Vietnamese Translation
        vi_ex_font, vi_ex_lines, _ = layouts["ex_vi"]
        ey += 12
        for l in vi_ex_lines:
            draw_text_alpha(
                d, (0, ey), l, vi_ex_font,
                (226, 232, 240), ex_alpha, anchor_center_x=W // 2  # Soft white
            )
            ey += int(vi_ex_font.size * 1.3)

    # --- 6. Outro Call to Action (Y ~ 1450 - 1580) ---
    if t >= t_outro_start:
        outro_alpha = min(255, int(255 * (t - t_outro_start) / 0.4))
        draw_dark_card(
            d, margin_x + 30, 1450, card_w - 60, 115, outro_alpha,
            bg_rgba=(30, 41, 59, 215),
            border_rgba=(245, 158, 11, 120),
            radius=24
        )

        draw_text_alpha(
            d, (0, 1466),
            "BẠN CÓ ĐOÁN ĐÚNG KHÔNG? 💬",
            _font("ExtraBold", 28), (251, 191, 36), outro_alpha, anchor_center_x=W // 2
        )
        draw_text_alpha(
            d, (0, 1508),
            "Comment đáp án và Follow để thử tài mỗi ngày!",
            _font("Medium", 24), (241, 245, 249), outro_alpha, anchor_center_x=W // 2
        )


def render_all_frames(data, timeline, frame_dir):
    """Render toan bo frame PNG cho video Guessing voi toc do cuc nhanh."""
    if os.path.exists(frame_dir):
        shutil.rmtree(frame_dir)
    os.makedirs(frame_dir, exist_ok=True)

    layouts = precompute_layouts(data)
    total_dur = timeline["total_dur"]
    n_frames = int(total_dur * FPS)

    for i in range(n_frames):
        t = i / FPS
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(frame)
        render_guess_frame(data, t, timeline, d, layouts)
        frame.save(os.path.join(frame_dir, "frame_%05d.png" % i))

        if (i + 1) % 100 == 0 or (i + 1) == n_frames:
            pct = int((i + 1) / n_frames * 100)
            print("    [Render Guess] Khung hinh %d/%d (%d%%)..." % (i + 1, n_frames, pct))

    return total_dur
