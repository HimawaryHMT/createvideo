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
    pad_x = 20
    pad_y = 8
    pill_w = text_w + pad_x * 2
    pill_h = font.size + pad_y * 2
    x0 = center_x - pill_w // 2
    y0 = top_y

    r, g, b, a_bg = fill_rgba
    br, bg, bb, a_br = border_rgba

    d.rounded_rectangle(
        [x0, y0, x0 + pill_w, y0 + pill_h],
        radius=14,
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

    # 1. Question layout
    q_font, q_lines, q_h, _ = fit_text(
        d, data.get("question_vi", ""), "ExtraBold", 46, card_w - 60, 150, 30, 1.25
    )

    # 2. Options layout
    options_layout = []
    opt_w = card_w - 50
    opt_h = 105
    badge_box_size = 62
    for opt in data.get("options", []):
        t_font, t_lines, t_h, _ = fit_text(
            d, opt["text"], "SemiBold", 30,
            opt_w - badge_box_size - 50, opt_h - 16, 20, 1.2
        )
        options_layout.append({
            "key": opt["key"],
            "text": opt["text"],
            "font": t_font,
            "lines": t_lines,
            "h": t_h
        })

    # 3. Explanation layout
    exp = data.get("explanation", {})
    main_rule_text = exp.get("main_rule", "")
    m_font, m_lines, m_h, _ = fit_text(
        d, main_rule_text, "SemiBold", 32, card_w - 90, 180, 24, 1.35
    )

    trap_text = exp.get("trap_note", "")
    t_font, t_lines, t_h, _ = fit_text(
        d, trap_text, "Medium", 30, card_w - 90, 180, 22, 1.35
    )

    return {
        "q": (q_font, q_lines, q_h),
        "options": options_layout,
        "main_rule": (m_font, m_lines, m_h),
        "trap_note": (t_font, t_lines, t_h),
    }


def render_quiz_frame(data, t, timeline, d, layouts):
    t_countdown_start = timeline["t_countdown_start"]
    t_countdown_end = timeline["t_countdown_end"]
    t_reveal_start = timeline["t_reveal_start"]
    t_explain_start = timeline["t_explain_start"]
    t_outro_start = timeline["t_outro_start"]

    margin_x = 52
    card_w = W - margin_x * 2

    # --- SCENE 3: OUTRO / CALL TO ACTION (t >= t_outro_start) ---
    if t >= t_outro_start:
        dt = t - t_outro_start
        alpha = min(255, int(dt / 0.25 * 255))
        card_h = 760
        card_y = (H - card_h) // 2

        draw_dark_card(d, margin_x, card_y, card_w, card_h, alpha, radius=36)

        badge_font = _font("Bold", 22)
        draw_pill_badge(
            d, W // 2, card_y + 45,
            "THỬ THÁCH HOÀN THÀNH", badge_font, alpha,
            (245, 158, 11, 45), (245, 158, 11, 160), (245, 158, 11)
        )

        title_font = _font("ExtraBold", 48)
        draw_text_alpha(d, (0, card_y + 150), "BẠN ĐÃ TRẢ LỜI ĐÚNG?", title_font, (255, 255, 255), alpha, anchor_center_x=W // 2)

        sub_font = _font("SemiBold", 34)
        draw_text_alpha(d, (0, card_y + 245), "Comment đáp án của bạn nhé!", sub_font, (232, 197, 122), alpha, anchor_center_x=W // 2)

        act_y = card_y + 360
        draw_dark_card(d, margin_x + 30, act_y, card_w - 60, 220, alpha,
                       bg_rgba=(255, 255, 255, 18), border_rgba=(255, 255, 255, 45), radius=24)

        draw_text_alpha(d, (0, act_y + 40), "FOLLOW KÊNH NGAY", _font("Bold", 38), (255, 235, 60), alpha, anchor_center_x=W // 2)
        draw_text_alpha(d, (0, act_y + 115), "Để luyện phản xạ tiếng Anh mỗi ngày!", _font("Medium", 28), (220, 225, 235), alpha, anchor_center_x=W // 2)
        return

    # --- SCENE 2: EXPLANATION SCREEN (t >= t_explain_start) ---
    if t >= t_explain_start:
        dt = t - t_explain_start
        alpha = min(255, int(dt / 0.25 * 255))
        card_h = 1000
        card_y = (H - card_h) // 2

        draw_dark_card(d, margin_x, card_y, card_w, card_h, alpha, radius=36)

        badge_font = _font("Bold", 22)
        draw_pill_badge(
            d, W // 2, card_y + 40,
            "GIẢI THÍCH NGỮ PHÁP", badge_font, alpha,
            (16, 185, 129, 45), (16, 185, 129, 180), (52, 211, 153)
        )

        correct_k = data.get("correct_key", "B")
        ans_text = ""
        for opt in data.get("options", []):
            if opt["key"] == correct_k:
                ans_text = opt["text"]
                break

        ans_box_y = card_y + 115
        ans_box_h = 135
        draw_dark_card(
            d, margin_x + 30, ans_box_y, card_w - 60, ans_box_h, alpha,
            bg_rgba=(16, 185, 129, 40), border_rgba=(52, 211, 153, 190), radius=20
        )
        draw_text_alpha(d, (0, ans_box_y + 20), f"ĐÁP ÁN ĐÚNG: [{correct_k}]", _font("Bold", 26), (52, 211, 153), alpha, anchor_center_x=W // 2)
        draw_text_alpha(d, (0, ans_box_y + 68), ans_text, _font("ExtraBold", 34), (255, 255, 255), alpha, anchor_center_x=W // 2)

        exp = data.get("explanation", {})
        rule_y = ans_box_y + ans_box_h + 40

        title_font = _font("Bold", 30)
        draw_text_alpha(d, (margin_x + 40, rule_y), exp.get("title", "CẤU TRÚC QUAN TRỌNG"), title_font, (232, 197, 122), alpha)
        rule_y += 50

        m_font, m_lines, m_h = layouts["main_rule"]
        rule_box_h = m_h + 38
        draw_dark_card(
            d, margin_x + 30, rule_y, card_w - 60, rule_box_h, alpha,
            bg_rgba=(255, 255, 255, 16), border_rgba=(255, 255, 255, 40), radius=18
        )
        cur_ly = rule_y + 18
        for line in m_lines:
            draw_text_alpha(d, (margin_x + 50, cur_ly), line, m_font, (255, 245, 180), alpha)
            cur_ly += m_font.size * 1.35

        rule_y += rule_box_h + 25

        t_font, t_lines, t_h = layouts["trap_note"]
        if t_lines:
            trap_box_h = t_h + 38
            draw_dark_card(
                d, margin_x + 30, rule_y, card_w - 60, trap_box_h, alpha,
                bg_rgba=(239, 68, 68, 22), border_rgba=(248, 113, 113, 110), radius=18
            )
            cur_ty = rule_y + 18
            for line in t_lines:
                draw_text_alpha(d, (margin_x + 50, cur_ty), line, t_font, (254, 202, 202), alpha)
                cur_ty += t_font.size * 1.35
        return

    # --- SCENE 1: QUESTION + 3 OPTIONS + COUNTDOWN + REVEAL ---
    is_revealed = (t >= t_reveal_start)
    is_counting = (t_countdown_start <= t < t_reveal_start)

    card_h = 1040
    card_y = (H - card_h) // 2

    alpha = 255
    if t < 0.25:
        alpha = int((t / 0.25) * 255)

    draw_dark_card(d, margin_x, card_y, card_w, card_h, alpha, radius=36)

    # 1. Header Badge
    badge_font = _font("Bold", 22)
    if is_revealed:
        badge_text = "KẾT QUẢ ĐÁP ÁN"
        badge_bg = (16, 185, 129, 50)
        badge_br = (16, 185, 129, 190)
        badge_tx = (52, 211, 153)
    elif is_counting:
        badge_text = "HÃY CHỌN NHANH!"
        badge_bg = (239, 68, 68, 45)
        badge_br = (239, 68, 68, 190)
        badge_tx = (252, 165, 165)
    else:
        badge_text = "BẠN CÓ 3 GIÂY!"
        badge_bg = (245, 158, 11, 45)
        badge_br = (245, 158, 11, 190)
        badge_tx = (245, 158, 11)

    draw_pill_badge(d, W // 2, card_y + 36, badge_text, badge_font, alpha, badge_bg, badge_br, badge_tx)

    # 2. Câu hỏi Tiếng Việt
    q_font, q_lines, q_h = layouts["q"]
    qy = card_y + 105
    for line in q_lines:
        draw_text_alpha(d, (0, qy), line, q_font, (255, 255, 255), alpha, anchor_center_x=W // 2)
        qy += q_font.size * 1.25

    # 3. 3 Options (A, B, C)
    opt_y = card_y + 280
    opt_h = 110
    opt_gap = 20
    opt_w = card_w - 48
    opt_x = margin_x + 24

    correct_k = data.get("correct_key", "B")

    for opt_info in layouts["options"]:
        k = opt_info["key"]
        is_this_correct = (k == correct_k)

        if is_revealed:
            if is_this_correct:
                opt_alpha = alpha
                bg_rgba = (16, 185, 129, 90)
                br_rgba = (52, 211, 153, 255)
                badge_bg = (16, 185, 129, 230)
                badge_fg = (255, 255, 255)
                badge_symbol = "OK"
                text_fg = (255, 255, 255)
            else:
                opt_alpha = int(alpha * 0.35)
                bg_rgba = (15, 20, 30, 100)
                br_rgba = (255, 255, 255, 25)
                badge_bg = (255, 255, 255, 20)
                badge_fg = (180, 185, 195)
                badge_symbol = k
                text_fg = (160, 165, 175)
        else:
            opt_alpha = alpha
            bg_rgba = (22, 30, 45, 185)
            br_rgba = (255, 255, 255, 45)
            badge_bg = (255, 255, 255, 30)
            badge_fg = (255, 255, 255)
            badge_symbol = k
            text_fg = (245, 248, 255)

        draw_dark_card(d, opt_x, opt_y, opt_w, opt_h, opt_alpha, bg_rgba=bg_rgba, border_rgba=br_rgba, radius=20)

        badge_box_size = 62
        badge_box_x = opt_x + 18
        badge_box_y = opt_y + (opt_h - badge_box_size) // 2

        d.rounded_rectangle(
            [badge_box_x, badge_box_y, badge_box_x + badge_box_size, badge_box_y + badge_box_size],
            radius=12,
            fill=(*badge_bg[:3], int(badge_bg[3] * (opt_alpha / 255.0))),
            outline=(*br_rgba[:3], int(br_rgba[3] * (opt_alpha / 255.0))),
            width=2
        )

        sym_font = _font("ExtraBold", 26)
        draw_text_alpha(
            d,
            (badge_box_x + badge_box_size // 2, badge_box_y + 13),
            badge_symbol, sym_font, badge_fg, opt_alpha,
            anchor_center_x=badge_box_x + badge_box_size // 2,
            shadow=False
        )

        t_font = opt_info["font"]
        t_lines = opt_info["lines"]
        t_h = opt_info["h"]
        text_start_x = badge_box_x + badge_box_size + 18
        text_start_y = opt_y + (opt_h - t_h) // 2
        for t_line in t_lines:
            draw_text_alpha(d, (text_start_x, text_start_y), t_line, t_font, text_fg, opt_alpha, shadow=True)
            text_start_y += t_font.size * 1.2

        opt_y += opt_h + opt_gap

    # 4. Countdown Timer Area
    timer_area_y = opt_y + 16

    if is_counting:
        cd_elapsed = t - t_countdown_start
        cd_total = t_countdown_end - t_countdown_start
        cd_left = max(0.0, cd_total - cd_elapsed)
        number_shown = int(math.ceil(cd_left))
        if number_shown <= 0:
            number_shown = 1

        sec_frac = cd_elapsed - math.floor(cd_elapsed)
        pulse_scale = 1.0 + 0.12 * math.sin(sec_frac * math.pi)

        bar_w = opt_w
        bar_h = 14
        bar_x = opt_x
        bar_y = timer_area_y + 85

        draw_dark_card(d, bar_x, bar_y, bar_w, bar_h, alpha, bg_rgba=(255, 255, 255, 25), border_rgba=(255, 255, 255, 30), radius=7)

        fill_ratio = max(0.0, min(1.0, cd_left / cd_total))
        fill_w = int(bar_w * fill_ratio)
        if fill_w > 6:
            d.rounded_rectangle(
                [bar_x, bar_y, bar_x + fill_w, bar_y + bar_h],
                radius=7,
                fill=(239, 68, 68, int(230 * (alpha / 255.0))),
                outline=(252, 165, 165, int(255 * (alpha / 255.0))),
                width=1
            )

        num_font = _font("Black", int(44 * pulse_scale))
        draw_text_alpha(
            d,
            (0, timer_area_y + 10),
            f"ĐẾM NGƯỢC: {number_shown}",
            num_font, (255, 235, 60), alpha, anchor_center_x=W // 2
        )

    elif is_revealed:
        draw_text_alpha(
            d,
            (0, timer_area_y + 30),
            "CHÚC MỪNG BẠN ĐÃ CHỌN ĐÚNG!",
            _font("Bold", 28), (52, 211, 153), alpha, anchor_center_x=W // 2
        )
    else:
        draw_text_alpha(
            d,
            (0, timer_area_y + 35),
            "Chọn A, B hoặc C trước khi hết giờ!",
            _font("Medium", 26), (220, 225, 235), alpha, anchor_center_x=W // 2
        )


def render_all_frames(data, timeline, frame_dir):
    """Render toan bo frame PNG cho video Quiz voi toc do cuc nhanh."""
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
        render_quiz_frame(data, t, timeline, d, layouts)
        frame.save(os.path.join(frame_dir, "frame_%05d.png" % i))

        if (i + 1) % 100 == 0 or (i + 1) == n_frames:
            pct = int((i + 1) / n_frames * 100)
            print("    [Render] Khung hinh %d/%d (%d%%)..." % (i + 1, n_frames, pct))

    return total_dur
