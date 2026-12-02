import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guess_main as ggen


def _progress_path(root):
    return os.path.join(root, "work", ".guess_last_idx")


def load_progress(root):
    try:
        with open(_progress_path(root), "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return -1


def save_progress(root, idx):
    os.makedirs(os.path.join(root, "work"), exist_ok=True)
    with open(_progress_path(root), "w", encoding="utf-8") as f:
        f.write(str(idx))


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    pool_path = os.path.join(root, "guess_pool.json")
    if not os.path.exists(pool_path):
        raise SystemExit("Khong tim thay file kho tu doan: %s" % pool_path)

    with open(pool_path, encoding="utf-8") as f:
        items = json.load(f)

    last = load_progress(root)
    idx = (last + 1) % len(items)
    item = items[idx]

    input_path = os.path.join(root, "guess_input.json")
    with open(input_path, "w", encoding="utf-8") as f:
        json.dump(item, f, ensure_ascii=False, indent=2)

    print("=====================================================================")
    print("=== [%s] CHỌN TỪ ĐOÁN 5S #%d/%d: %s ===" % (
        datetime.date.today().isoformat(), idx + 1, len(items),
        item.get("id", "?")
    ))
    print("=== Nghĩa TV: %s | Tiếng Anh: %s (chữ đầu: %s) ===" % (
        item.get("word_vi", ""), item.get("word_en", ""), item.get("first_letter", "")
    ))
    print("=====================================================================")

    sys.argv = ["guess_main.py", input_path]
    ggen.main()
    save_progress(root, idx)


if __name__ == "__main__":
    main()
