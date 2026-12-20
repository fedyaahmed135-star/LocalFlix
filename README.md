# LocalFlix

LocalFlix is a GTK desktop app for searching, browsing, and playing locally stored videos.

The interface is available in English and Azerbaijani. The selected language is remembered in Settings. One Library page contains search, card and list views, and YouTube downloads. A Rust indexer searches MP4 files across accessible mounted drives, including OBS recordings.

## Run the app

From the project folder, run:

```bash
python3 app.py
```

To install a desktop shortcut on another Linux computer, copy the entire `LocalFlix` folder to it, open a terminal in that folder, and run `./install.sh` once. The script creates a shortcut on the desktop and in the applications menu. After that, start the app by clicking the **LocalFlix** shortcut.

The app searches accessible mounted drives for MP4 files. It skips common game-mod and application asset folders so bundled animations do not appear as personal videos. The first scan may take longer. A Rust index is saved in `~/.cache/localflix` to speed up later scans. Some protected system folders may not be readable. Settings and recently watched videos are stored in `~/.config/localflix/settings.json`.

## Project structure

- `app.py` — starts the GTK application
- `ui/` — window and user interface
- `library/` — video scanning and title search
- `downloads/` — YouTube URL validation and `yt-dlp` downloads
- `player/` — opens videos with `mpv` or the system player
- `storage/` — saves language settings and recently watched videos
- `rust/indexer/` — fast video file indexer for mounted drives

## Requirements

Python 3, PyGObject for GTK 3, and Rust with Cargo are required. The installer builds the Rust video indexer. YouTube downloads require `yt-dlp`; video cover images require `ffmpeg`. Video playback uses `mpv` when available, or the system's `xdg-open` support.

---

# AZƏRBAYCAN DİLİNDƏ

LocalFlix kompüterdə saxlanılan videoları axtarmaq, gözdən keçirmək və oynatmaq üçün GTK masaüstü tətbiqidir.

İnterfeys ingilis və Azərbaycan dillərindədir, seçilmiş dil Parametrlərdə yadda saxlanılır. Axtarış, kart və siyahı görünüşü, eləcə də YouTube endirməsi vahid Kitabxana səhifəsindədir. Rust skaneri qoşulu disklərdəki MP4 fayllarını, OBS yazıları daxil olmaqla tapır.

## Tətbiqi işə salmaq

Layihə qovluğunda bu əmri başladın:

```bash
python3 app.py
```

Başqa Linux kompüterində masaüstü qısayolu yaratmaq üçün `LocalFlix` qovluğunun hamısını həmin kompüterə köçürün, qovluqda terminal açın və `./install.sh` əmrini bir dəfə başladın. Skript masaüstündə və tətbiqlər menyusunda qısayol yaradır. Bundan sonra **LocalFlix** qısayoluna klikləyərək tətbiqi aça bilərsiniz.

Tətbiq icazəsi olan qoşulu disklərdə MP4 fayllarını axtarır. Oyun modlarının və proqramların resurs qovluqlarını ötürür ki, daxili animasiyalar şəxsi video kimi görünməsin. İlk skan bir qədər çox çəkə bilər. Sonrakı skanları sürətləndirmək üçün Rust indeksi `~/.cache/localflix` qovluğunda saxlanılır. Bəzi qorunan sistem qovluqlarını oxumaq mümkün olmaya bilər. Parametrlər və son baxılan videolar `~/.config/localflix/settings.json` faylında saxlanılır.

## Layihənin quruluşu

- `app.py` — GTK tətbiqini başladır
- `ui/` — pəncərə və istifadəçi interfeysi
- `library/` — videoların skan edilməsi və başlığa görə axtarış
- `downloads/` — YouTube linkinin yoxlanması və `yt-dlp` ilə videoların endirilməsi
- `player/` — videoları `mpv` və ya sistem oynadıcısında açır
- `storage/` — dil parametrlərini və son baxılan videoları saxlayır
- `rust/indexer/` — qoşulu disklər üçün sürətli video faylı skaneri

## Tələblər

Python 3, GTK 3 üçün PyGObject və Rust/Cargo tələb olunur. Quraşdırıcı Rust video skanerini yığır. YouTube-dan video endirmək üçün `yt-dlp`, video örtük şəkillərini yaratmaq üçün `ffmpeg` lazımdır. Video oynatmaq üçün `mpv` istifadə olunur; yoxdursa, sistemdəki `xdg-open` dəstəyi işlədilir.
