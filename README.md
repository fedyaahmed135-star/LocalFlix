# LocalFlix

LocalFlix is a GTK desktop app for searching, browsing, and playing locally stored videos.

The interface is available in English and Azerbaijani. The selected language is remembered. One Library page contains search, card and list views, and YouTube downloads. LocalFlix also detects OBS recording folders automatically.

## Run the app

From the project folder, run:

```bash
python3 app.py
```

To install a desktop shortcut on another Linux computer, copy the entire `LocalFlix` folder to it, open a terminal in that folder, and run `./install.sh` once. The script creates a shortcut on the desktop and in the applications menu. After that, start the app by clicking the **LocalFlix** shortcut.

The app scans `~/Videos` and `~/Downloads` for videos. Settings and recently watched videos are stored in `~/.config/localflix/settings.json`.

## Project structure

- `app.py` — starts the GTK application
- `ui/` — window and user interface
- `library/` — video scanning and title search
- `downloads/` — YouTube URL validation and `yt-dlp` downloads
- `player/` — opens videos with `mpv` or the system player
- `storage/` — saves folder settings and recently watched videos

## Requirements

Python 3 and PyGObject for GTK 3 are required. YouTube downloads require `yt-dlp`; video cover images require `ffmpeg`. Video playback uses `mpv` when available, or the system's `xdg-open` support.

---

# AZƏRBAYCAN DİLİNDƏ

LocalFlix kompüterdə saxlanılan videoları axtarmaq, gözdən keçirmək və oynatmaq üçün GTK masaüstü tətbiqidir.

İnterfeys ingilis və Azərbaycan dillərindədir, seçilmiş dili yadda saxlayır. Axtarış, kart və siyahı görünüşü, eləcə də YouTube endirməsi vahid Kitabxana səhifəsindədir. OBS yazı qovluqları da avtomatik tapılır.

## Tətbiqi işə salmaq

Layihə qovluğunda bu əmri başladın:

```bash
python3 app.py
```

Başqa Linux kompüterində masaüstü qısayolu yaratmaq üçün `LocalFlix` qovluğunun hamısını həmin kompüterə köçürün, qovluqda terminal açın və `./install.sh` əmrini bir dəfə başladın. Skript masaüstündə və tətbiqlər menyusunda qısayol yaradır. Bundan sonra **LocalFlix** qısayoluna klikləyərək tətbiqi aça bilərsiniz.

Tətbiq videoları `~/Videos` və `~/Downloads` qovluqlarında axtarır. Parametrlər və son baxılan videolar `~/.config/localflix/settings.json` faylında saxlanılır.

## Layihənin quruluşu

- `app.py` — GTK tətbiqini başladır
- `ui/` — pəncərə və istifadəçi interfeysi
- `library/` — videoların skan edilməsi və başlığa görə axtarış
- `downloads/` — YouTube linkinin yoxlanması və `yt-dlp` ilə videoların endirilməsi
- `player/` — videoları `mpv` və ya sistem oynadıcısında açır
- `storage/` — qovluq parametrlərini və son baxılan videoları saxlayır

## Tələblər

Python 3 və GTK 3 üçün PyGObject tələb olunur. YouTube-dan video endirmək üçün `yt-dlp`, video örtük şəkillərini yaratmaq üçün `ffmpeg` lazımdır. Video oynatmaq üçün `mpv` istifadə olunur; yoxdursa, sistemdəki `xdg-open` dəstəyi işlədilir.
