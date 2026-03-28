import subprocess
import json

# Optional: install for better language names
# pip install langcodes
try:
    import langcodes
    USE_LANGCODES = True
except:
    USE_LANGCODES = False


# 🌍 fallback map (common languages)
LANGUAGE_MAP = {
    "hi": "Hindi",
    "en": "English",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ru": "Russian",
    "ar": "Arabic",
    "pt": "Portuguese",
    "ja": "Japanese",
    "ko": "Korean",
    "bn": "Bengali",
    "ur": "Urdu",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "tr": "Turkish",
    "pl": "Polish",
    "th": "Thai",
    "zh-Hans": "Chinese (Simplified)",
    "zh-Hant": "Chinese (Traditional)"
}


# 🔥 Get best readable language name
def get_language_name(code):
    if USE_LANGCODES:
        try:
            return langcodes.Language.get(code).display_name()
        except:
            pass

    if code in LANGUAGE_MAP:
        return LANGUAGE_MAP[code]

    return code.replace("-", " ").title()


# 🔥 Fetch formats JSON
def get_formats(url):
    cmd = [
        "python", "-m", "yt_dlp",
        "--js-runtimes", "node",
        "--remote-components", "ejs:github",
        "-J", url
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print("❌ Error fetching formats")
        print(result.stderr)
        exit()

    return json.loads(result.stdout)


# 🔥 Extract best format per language
def extract_best_languages(data):
    formats = data.get("formats", [])
    lang_best = {}

    for f in formats:
        if f.get("acodec") == "none":
            continue

        lang = f.get("language")
        if not lang:
            continue

        abr = f.get("abr") or 0  # audio bitrate

        # pick highest bitrate per language
        if lang not in lang_best or abr > lang_best[lang]["abr"]:
            lang_best[lang] = {
                "format_id": f["format_id"],
                "abr": abr
            }

    return lang_best


# 🔥 Download audio
def download_audio(url, format_id):
    cmd = [
        "python", "-m", "yt_dlp",
        "--js-runtimes", "node",
        "--remote-components", "ejs:github",
        "-f", format_id,
        "-x", "--audio-format", "mp3",
        "--audio-quality", "0",  # best quality
        url
    ]
    subprocess.run(cmd)


# 🚀 MAIN FLOW
def main():
    url = input("🔗 Enter YouTube URL: ")

    print("\n⏳ Fetching available languages...\n")
    data = get_formats(url)

    lang_map = extract_best_languages(data)

    if not lang_map:
        print("❌ No languages found")
        return

    # sort (Hindi first if exists)
    langs = sorted(lang_map.keys(), key=lambda x: (x != "hi", x))

    # show options
    for i, lang in enumerate(langs, 1):
        full_name = get_language_name(lang)
        abr = lang_map[lang]["abr"]
        print(f"{i}. {full_name} ({lang}) - {abr} kbps")

    # user selection
    choice = int(input("\n👉 Select language number: "))
    selected_lang = langs[choice - 1]

    format_id = lang_map[selected_lang]["format_id"]
    full_name = get_language_name(selected_lang)

    print(f"\n🚀 Downloading {full_name} audio (best quality)...\n")

    download_audio(url, format_id)


if __name__ == "__main__":
    main()