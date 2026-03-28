import os
import yt_dlp

def download_playlist(url, save_folder):
    os.makedirs(save_folder, exist_ok=True)

    ydl_opts = {
        'format': 'best[height<=720]',
        'outtmpl': os.path.join(save_folder, '%(title)s.%(ext)s'),

        'http_headers': {
            'User-Agent':
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0.0.0 Safari/537.36'
        },

        'nocheckcertificate': True,
        'quiet': False,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    url = input("Enter Video / Playlist URL: ")
    save_folder = input("Enter save folder path: ")
    download_playlist(url, save_folder)
