import asyncio
import json
import os
import edge_tts

VOICES = {
    "en": "en-US-ChristopherNeural",
    "vi": "vi-VN-HoaiMyNeural",
}

FALLBACK_VOICES = {
    "vi-VN-HoaiMyNeural": "vi-VN-NamMinhNeural",
    "vi-VN-NamMinhNeural": "vi-VN-HoaiMyNeural",
    "en-US-ChristopherNeural": "en-US-EricNeural",
    "en-US-EricNeural": "en-US-ChristopherNeural",
}


def _clean_text_for_tts(text: str) -> str:
    """Lam sach van ban truoc khi gui den TTS de tranh loi ky tu dac biet."""
    if not text:
        return ""
    # Chuyen cac dau ngoac kep/don dac biet thanh dang chuan
    cleaned = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    # Thay the dau hai cham lien nhau .. -> .
    while ".." in cleaned:
        cleaned = cleaned.replace("..", ".")
    return cleaned.strip()


async def _synth_with_timings_once(text: str, voice: str, out_path: str, rate: str, pitch: str, with_word_boundary: bool = False) -> list:
    kwargs = {"rate": rate, "pitch": pitch}
    if with_word_boundary:
        kwargs["boundary"] = "WordBoundary"
        
    communicate = edge_tts.Communicate(text, voice, **kwargs)
    words = []
    tmp_path = out_path + ".tmp"
    try:
        with open(tmp_path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    words.append({
                        "offset_s": chunk["offset"] / 10000000.0,
                        "dur_s": chunk["duration"] / 10000000.0,
                        "text": chunk["text"],
                    })
        if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            os.replace(tmp_path, out_path)
            # Nghi ngan tranh bi gioi han tan suat goi
            await asyncio.sleep(0.4)
        else:
            raise edge_tts.exceptions.NoAudioReceived("No audio data was written to file.")
        return words
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def _fallback_gtts(text: str, voice: str, out_path: str):
    """Giai phap du phong cuoi cung bang Google TTS neu Microsoft TTS bi ngat ket noi."""
    try:
        from gtts import gTTS
        lang = "vi" if "vi" in voice.lower() else "en"
        tmp_path = out_path + ".tmp"
        tts_obj = gTTS(text=text, lang=lang)
        tts_obj.save(tmp_path)
        if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            os.replace(tmp_path, out_path)
            return True
    except Exception as e:
        print(f"    [TTS Fallback Error] Google TTS cung loi: {e}")
    return False


async def _synth_with_retry(text: str, voice: str, out_path: str, rate: str, pitch: str, need_wb: bool = False, max_retries: int = 3) -> list:
    last_err = None
    current_voice = voice
    current_wb = need_wb
    current_rate = rate
    current_pitch = pitch
    tried_default_prosody = (rate == "+0%" and pitch == "+0Hz")
    tried_fallback_voice = False
    
    for attempt in range(1, max_retries + 1):
        try:
            return await _synth_with_timings_once(text, current_voice, out_path, current_rate, current_pitch, with_word_boundary=current_wb)
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                # Neu dang bat WordBoundary ma bi loi, lan thu tiep theo tat WordBoundary
                if current_wb:
                    current_wb = False
                    print(f"    [TTS Warning] WordBoundary gay loi, thu lai che do audio chuan...")
                elif not tried_default_prosody:
                    tried_default_prosody = True
                    current_rate = "+0%"
                    current_pitch = "+0Hz"
                    print(f"    [TTS Fallback] Thu lai voi toc do/cao do mac dinh (+0%, +0Hz)...")
                elif not tried_fallback_voice and current_voice in FALLBACK_VOICES:
                    tried_fallback_voice = True
                    current_voice = FALLBACK_VOICES[current_voice]
                    print(f"    [TTS Fallback] Dang thu doi sang giong doc du phong: {current_voice}...")

                wait_time = attempt * 1.8
                print(f"    [TTS Warning] Server Edge-TTS ban ({e.__class__.__name__}). Thu lai {attempt}/{max_retries} sau {wait_time:.1f}s...")
                await asyncio.sleep(wait_time)
            else:
                print(f"    [TTS Warning] Da thu {max_retries} lan voi Edge-TTS khong thanh cong. Chuyen sang che do du phong Google TTS...")

    # Kich hoat Fail-safe bang Google TTS neu Edge TTS bi chan/ngat ket noi
    if _fallback_gtts(text, voice, out_path):
        print(f"    [TTS Fail-safe] Da tao audio thanh cong bang Google TTS: {os.path.basename(out_path)}")
        return []

    raise last_err


def _meta_key(text: str, voice: str, rate: str, pitch: str) -> str:
    return f"{voice}|{rate}|{pitch}|{text.strip()}"


def synth(text: str, voice: str, out_path: str, timing_json: str = None, rate: str = "+0%", pitch: str = "+0Hz", retries: int = 3) -> list:
    """Sinh audio MP3 va cap nhat moc thoi gian tung tu voi co che cache, retry va Google TTS du phong."""
    text = _clean_text_for_tts(text)
    meta_path = out_path + ".meta"
    key = _meta_key(text, voice, rate, pitch)
    need_wb = bool(timing_json)

    # Kiem tra neu file audio hop le va noi dung trung khop cache
    if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    cached_key = f.read().strip()
                if cached_key == key:
                    if timing_json and os.path.exists(timing_json):
                        try:
                            with open(timing_json, "r", encoding="utf-8") as f:
                                return json.load(f)
                        except Exception:
                            pass
                    elif not timing_json:
                        return []
            except Exception:
                pass
    elif os.path.exists(out_path) and os.path.getsize(out_path) == 0:
        try:
            os.remove(out_path)
        except OSError:
            pass

    words = asyncio.run(_synth_with_retry(text, voice, out_path, rate, pitch, need_wb=need_wb, max_retries=retries))
    
    # Luu file cache metadata de tranh goi lai TTS trung lap
    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            f.write(key)
    except Exception:
        pass

    if timing_json:
        with open(timing_json, "w", encoding="utf-8") as f:
            json.dump(words, f, ensure_ascii=False, indent=2)
    return words
