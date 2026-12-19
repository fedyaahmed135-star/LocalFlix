"""GTK window and view logic for LocalFlix."""
import hashlib
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('Pango', '1.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango

from downloads.youtube import download_youtube, is_youtube_url, ytdlp_available
from library.rust_indexer import load_cached_videos, scan_entire_device
from library.scanner import search_videos
from player.player import play_video, PlayerError
from storage.settings import AppSettings


class LocalFlixWindow(Gtk.Window):
    TEXT = {
        'az': {
            'window': 'LocalFlix — Video kitabxanası', 'library': 'Kitabxana',
            'settings': 'Parametrlər', 'offline': 'Qoşulu disklər', 'search': 'Video axtar…',
            'refresh': 'Yenilə', 'cards': 'Kartlar', 'list': 'Siyahı', 'youtube': 'YouTube linkini bura yapışdırın',
            'download': 'Endir', 'videos': 'Videolar', 'play': 'Oynat',
            'name': 'Ad', 'date': 'Tarix', 'size': 'Ölçü', 'preparing': 'Kitabxana hazırlanır…',
            'settings_title': 'Parametrlər', 'close': 'Bağla',
            'searching': 'Kompüterdəki videolar axtarılır…', 'scan_error': 'Videoları axtarmaq mümkün olmadı: {error}',
            'download_started': 'YouTube videosu endirilir…',
            'download_progress': 'Endirilir… {progress}', 'download_done': 'Endirmə tamamlandı · video kitabxanaya əlavə edildi',
            'download_failed': 'Endirmə baş tutmadı', 'download_error': 'Video endirilə bilmədi. İnternet bağlantısını və linki yoxlayın.',
            'start_error': 'Endirməni başlatmaq mümkün olmadı:\n{error}', 'invalid_url': 'YouTube linki daxil edin.',
            'missing_ytdlp': 'yt-dlp tapılmadı. Proqramı quraşdırın və yenidən cəhd edin.',
            'play_select': 'Oynatmaq üçün siyahıdan video seçin.', 'play_error': 'Videonu açmaq mümkün olmadı:\n{error}',
            'video_count': '{shown} video göstərilir · {indexed} video indeksləndi', 'language': 'Dil',
        },
        'en': {
            'window': 'LocalFlix — Video library', 'library': 'Library',
            'settings': 'Settings', 'offline': 'Mounted drives', 'search': 'Search videos…',
            'refresh': 'Refresh', 'cards': 'Cards', 'list': 'List', 'youtube': 'Paste a YouTube link here',
            'download': 'Download', 'videos': 'Videos', 'play': 'Play',
            'name': 'Name', 'date': 'Date', 'size': 'Size', 'preparing': 'Preparing library…',
            'settings_title': 'Settings', 'close': 'Close',
            'searching': 'Searching for videos on this computer…', 'scan_error': 'Could not search for videos: {error}',
            'download_started': 'Downloading YouTube video…',
            'download_progress': 'Downloading… {progress}', 'download_done': 'Download complete · video added to library',
            'download_failed': 'Download failed', 'download_error': 'Could not download the video. Check your internet connection and link.',
            'start_error': 'Could not start the download:\n{error}', 'invalid_url': 'Enter a YouTube link.',
            'missing_ytdlp': 'yt-dlp was not found. Install it and try again.',
            'play_select': 'Select a video from the list to play it.', 'play_error': 'Could not open the video:\n{error}',
            'video_count': 'Showing {shown} videos · {indexed} videos indexed', 'language': 'Language',
        },
    }

    def __init__(self):
        super().__init__(title='LocalFlix')
        self.set_default_size(1080, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.settings = AppSettings()
        self.language = self.settings.get_language()
        self.language_combo = None
        self.settings_dialog = None
        self.videos = []
        self._scan_running = False
        self._scan_again = False
        self.query = ''
        self.view_mode = 'list'
        self.cover_cache = Path.home() / '.cache' / 'localflix' / 'covers'
        self.cover_cache.mkdir(parents=True, exist_ok=True)
        self.pixbufs = {}
        self.pending_covers = set()
        self.failed_covers = set()
        self.cover_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='localflix-covers')
        self._build()
        self.apply_language()
        self.nav_buttons['library'].get_style_context().add_class('nav-active')
        self.toggle_view()
        self.refresh()
        self.connect('destroy', self._shutdown_workers)

    def _build(self):
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            window { background: #202124; color: #e8eaed; }
            .sidebar { background: #252629; border-right: 1px solid #3c4043; }
            .brand { font-size: 18px; font-weight: bold; color: #f1f3f4; }
            .brand-icon { color: #bdc1c6; font-size: 21px; }
            .title { font-size: 22px; font-weight: bold; color: #f1f3f4; }
            .muted { color: #9aa0a6; }
            .section { font-size: 14px; font-weight: bold; color: #e8eaed; }
            entry, treeview { background: #292a2d; color: #e8eaed; border: 1px solid #5f6368; border-radius: 4px; }
            entry { padding: 8px 10px; }
            treeview:selected { background: #3c4043; color: #fff; }
            button { padding: 7px 11px; background: #303134; color: #e8eaed; border: 1px solid #5f6368; border-radius: 4px; }
            button:hover { background: #3c4043; }
            button.accent { background: #3c4043; color: #fff; border-color: #70757a; }
            button.nav { background: transparent; border-color: transparent; color: #bdc1c6; }
            button.nav-active { background: #3c4043; color: #fff; border-color: #5f6368; }
            .video-card { background: #292a2d; border: 1px solid #5f6368; border-radius: 4px; padding: 7px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(shell)
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sidebar.get_style_context().add_class('sidebar')
        sidebar.set_border_width(17)
        sidebar.set_size_request(185, -1)
        shell.pack_start(sidebar, False, True, 0)

        brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        brand_name = Gtk.Label(label='LocalFlix', xalign=0)
        brand_name.get_style_context().add_class('brand')
        brand.pack_start(brand_name, False, False, 0)
        sidebar.pack_start(brand, False, False, 12)
        self.nav_buttons = {}
        for key in ('library', 'settings'):
            button = Gtk.Button()
            button.set_halign(Gtk.Align.FILL)
            button.get_style_context().add_class('nav')
            button.connect('clicked', self.on_nav, key)
            sidebar.pack_start(button, False, False, 0)
            self.nav_buttons[key] = button
        offline = Gtk.Label(xalign=0)
        offline.get_style_context().add_class('muted')
        sidebar.pack_end(offline, False, False, 6)
        self.offline_label = offline
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        outer.set_border_width(24)
        shell.pack_start(outer, True, True, 0)
        self.title_label = Gtk.Label(xalign=0)
        title = self.title_label
        title.get_style_context().add_class('title')
        outer.pack_start(title, False, False, 0)

        searchrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.entry = Gtk.Entry()
        self.entry.connect('changed', self.on_search)
        searchrow.pack_start(self.entry, True, True, 0)
        self.refresh_button = Gtk.Button()
        refresh = self.refresh_button
        refresh.connect('clicked', lambda *_: self.refresh())
        searchrow.pack_start(refresh, False, False, 0)
        self.view_button = Gtk.Button()
        self.view_button.connect('clicked', self.toggle_view)
        searchrow.pack_start(self.view_button, False, False, 0)
        outer.pack_start(searchrow, False, False, 0)

        self.downloadrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.url_entry = Gtk.Entry()
        self.url_entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, 'insert-link-symbolic')
        self.url_entry.connect('activate', lambda *_: self.download_video())
        self.downloadrow.pack_start(self.url_entry, True, True, 0)
        self.download_button = Gtk.Button()
        self.download_button.get_style_context().add_class('accent')
        self.download_button.connect('clicked', lambda *_: self.download_video())
        self.downloadrow.pack_start(self.download_button, False, False, 0)
        outer.pack_start(self.downloadrow, False, False, 0)

        sectionrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        self.section_label = Gtk.Label(xalign=0)
        section = self.section_label
        section.get_style_context().add_class('section')
        sectionrow.pack_start(section, True, True, 0)
        outer.pack_start(sectionrow, False, False, 0)

        self.store = Gtk.ListStore(str, str, str, str, GdkPixbuf.Pixbuf)
        self.table = Gtk.TreeView(model=self.store)
        self.table_columns = []
        for column_index, expand in [(0, True), (1, False), (2, False)]:
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn('', renderer, text=column_index)
            column.set_expand(expand)
            self.table.append_column(column)
            self.table_columns.append(column)
        self.table.connect('row-activated', lambda *_: self.play())
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.table)
        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.content_stack.add_named(scroll, 'list')
        self.content_stack.set_visible_child_name('list')
        outer.pack_start(self.content_stack, True, True, 0)

        bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.status = Gtk.Label(xalign=0)
        self.status.get_style_context().add_class('muted')
        bottom.pack_start(self.status, True, True, 0)
        play = Gtk.Button()
        self.play_button = play
        play.get_style_context().add_class('accent')
        play.connect('clicked', lambda *_: self.play())
        bottom.pack_end(play, False, False, 0)
        outer.pack_start(bottom, False, False, 0)
        self.connect('key-press-event', self.on_key)

    def tr(self, key, **values):
        return self.TEXT[self.language][key].format(**values)

    def apply_language(self):
        self.set_title(self.tr('window'))
        self.nav_buttons['library'].set_label(self.tr('library'))
        self.nav_buttons['settings'].set_label(self.tr('settings'))
        self.offline_label.set_text(self.tr('offline'))
        if self.language_combo:
            self.language_label.set_text(self.tr('language'))
            self.language_combo.set_active_id(self.language)
        if self.settings_dialog:
            self.settings_dialog.set_title(self.tr('settings_title'))
            self.settings_close_button.set_label(self.tr('close'))
        self.title_label.set_text(self.tr('library'))
        self.entry.set_placeholder_text(self.tr('search'))
        self.refresh_button.set_label(self.tr('refresh'))
        self.url_entry.set_placeholder_text(self.tr('youtube'))
        self.download_button.set_label(self.tr('download'))
        self.section_label.set_text(self.tr('videos'))
        self.play_button.set_label(self.tr('play'))
        for column, key in zip(self.table_columns, ('name', 'date', 'size')):
            column.set_title(self.tr(key))
        self.view_button.set_label(self.tr('list' if self.view_mode == 'cards' else 'cards'))

    def on_language_changed(self, combo):
        language = combo.get_active_id()
        if language not in self.TEXT or language == self.language:
            return
        self.language = language
        self.settings.set_language(language)
        self.apply_language()
        self.render()

    def on_nav(self, _button, page):
        if page == 'settings':
            self.open_settings()
            return
        for key, button in self.nav_buttons.items():
            context = button.get_style_context()
            context.remove_class('nav-active')
            if key == page:
                context.add_class('nav-active')

    def open_settings(self):
        dialog = Gtk.Dialog(title=self.tr('settings_title'), transient_for=self, flags=0)
        self.settings_dialog = dialog
        self.settings_close_button = dialog.add_button(self.tr('close'), Gtk.ResponseType.CLOSE)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_border_width(18)
        language_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.language_label = Gtk.Label(label=self.tr('language'), xalign=0)
        self.language_combo = Gtk.ComboBoxText()
        self.language_combo.append('az', 'AZ')
        self.language_combo.append('en', 'EN')
        self.language_combo.connect('changed', self.on_language_changed)
        language_row.pack_start(self.language_label, False, False, 0)
        language_row.pack_start(self.language_combo, False, False, 0)
        box.pack_start(language_row, False, False, 0)
        self.language_combo.set_active_id(self.language)
        box.show_all()
        response = dialog.run()
        dialog.destroy()
        self.settings_dialog = None
        self.language_combo = None
        self.language_label = None
        for button in self.nav_buttons.values():
            button.get_style_context().remove_class('nav-active')
        self.nav_buttons['library'].get_style_context().add_class('nav-active')

    def on_search(self, _entry):
        self.query = self.entry.get_text().strip().casefold()
        self.render()

    def toggle_view(self, *_args):
        if self.view_mode == 'list':
            self.view_mode = 'cards'
            self.view_button.set_label(self.tr('list'))
            self.cards = Gtk.FlowBox()
            self.cards.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.cards.set_max_children_per_line(5)
            self.cards.set_min_children_per_line(2)
            self.cards.set_homogeneous(True)
            self.cards.set_row_spacing(16)
            self.cards.set_column_spacing(16)
            self.cards.connect('child-activated', self.on_card_activated)
            self.card_scroll = Gtk.ScrolledWindow()
            self.card_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            self.card_scroll.add(self.cards)
            self.card_scroll.get_vadjustment().connect('value-changed', self._queue_visible_covers)
            self.card_scroll.connect('size-allocate', self._queue_visible_covers)
            self.content_stack.add_named(self.card_scroll, 'cards')
            self.card_scroll.show_all()
            self.content_stack.set_visible_child_name('cards')
        else:
            self.view_mode = 'list'
            self.view_button.set_label(self.tr('cards'))
            self.content_stack.set_visible_child_name('list')
        self.render()

    def on_card_activated(self, _flowbox, child):
        self.play_path(child.get_child().video_path)

    def cover_for(self, path):
        if path in self.pixbufs:
            return self.pixbufs[path]
        digest = hashlib.sha1(path.encode('utf-8', errors='replace')).hexdigest()
        cover = self.cover_cache / f'{digest}.jpg'
        pixbuf = self._load_cover(cover)
        self.pixbufs[path] = pixbuf
        return pixbuf

    @staticmethod
    def _load_cover(cover):
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(cover), 240, 135, True)
        except Exception:
            return None

    def _generate_cover(self, path, image):
        import subprocess
        digest = hashlib.sha1(path.encode('utf-8', errors='replace')).hexdigest()
        cover = self.cover_cache / f'{digest}.jpg'
        pixbuf = None
        if os.path.isfile('/usr/bin/ffmpeg') or __import__('shutil').which('ffmpeg'):
            try:
                subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', '00:00:03', '-i', path,
                    '-frames:v', '1', '-vf', 'scale=240:135:force_original_aspect_ratio=decrease,pad=240:135:(ow-iw)/2:(oh-ih)/2',
                    '-y', str(cover)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=20, check=False)
                pixbuf = self._load_cover(cover)
            except (OSError, subprocess.TimeoutExpired):
                pass
        GLib.idle_add(self._apply_cover, path, image, pixbuf)

    def _apply_cover(self, path, image, pixbuf):
        self.pending_covers.discard(path)
        self.pixbufs[path] = pixbuf
        if pixbuf:
            image.set_from_pixbuf(pixbuf)
        else:
            self.failed_covers.add(path)
        return GLib.SOURCE_REMOVE

    def _queue_visible_covers(self, *_args):
        if self.view_mode != 'cards' or not hasattr(self, 'card_scroll'):
            return GLib.SOURCE_REMOVE
        adjustment = self.card_scroll.get_vadjustment()
        top = adjustment.get_value()
        bottom = top + max(adjustment.get_page_size(), 500)
        for flow_child in self.cards.get_children():
            allocation = flow_child.get_allocation()
            if allocation.y + allocation.height < top - 160 or allocation.y > bottom + 160:
                continue
            eventbox = flow_child.get_child()
            path = getattr(eventbox, 'video_path', None)
            image = getattr(eventbox, 'thumbnail_image', None)
            if not path or not image or path in self.pending_covers or path in self.failed_covers:
                continue
            if self.cover_for(path):
                image.set_from_pixbuf(self.pixbufs[path])
                continue
            self.pending_covers.add(path)
            self.cover_executor.submit(self._generate_cover, path, image)
        return GLib.SOURCE_REMOVE

    def _shutdown_workers(self, *_args):
        self.cover_executor.shutdown(wait=False, cancel_futures=True)

    def add_card(self, path, title):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.video_path = path
        pixbuf = self.cover_for(path)
        image = Gtk.Image.new_from_pixbuf(pixbuf) if pixbuf else Gtk.Image.new_from_icon_name('video-x-generic', Gtk.IconSize.DIALOG)
        if not pixbuf:
            image.set_size_request(240, 135)
            if path not in self.pending_covers:
                self.pending_covers.add(path)
                self.cover_executor.submit(self._generate_cover, path, image)
        card.pack_start(image, False, False, 0)
        label = Gtk.Label(label=title, xalign=0)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(32)
        card.pack_start(label, False, False, 0)
        try:
            stat = os.stat(path)
            size = stat.st_size
            size_text = f'{size / (1024**3):.1f} GB' if size >= 1024**3 else f'{size / (1024**2):.0f} MB'
            date_text = __import__('datetime').datetime.fromtimestamp(stat.st_mtime).strftime('%d.%m.%Y')
            meta = Gtk.Label(label=f'{size_text}  ·  {date_text}', xalign=0)
            meta.get_style_context().add_class('muted')
            card.pack_start(meta, False, False, 0)
        except OSError:
            pass
        eventbox = Gtk.EventBox()
        eventbox.add(card)
        eventbox.get_style_context().add_class('video-card')
        eventbox.video_path = path
        eventbox.thumbnail_image = image
        self.cards.add(eventbox)

    def on_key(self, _window, event):
        if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval == Gdk.KEY_f:
            self.entry.grab_focus()
            return True
        return False

    def refresh(self):
        if self._scan_running:
            self._scan_again = True
            return
        if not self.videos:
            self.videos = [path for path in load_cached_videos() if os.path.isfile(path)]
            if self.videos:
                self.render()
        self._scan_running = True
        self.refresh_button.set_sensitive(False)
        self.status.set_text(self.tr('searching'))
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self):
        try:
            videos = scan_entire_device()
            GLib.idle_add(self._scan_finished, videos)
        except Exception as exc:
            GLib.idle_add(self._scan_failed, str(exc))

    def _scan_finished(self, videos):
        self.videos = videos
        self._scan_running = False
        self.refresh_button.set_sensitive(True)
        self.render()
        if self._scan_again:
            self._scan_again = False
            GLib.idle_add(self.refresh)
        return GLib.SOURCE_REMOVE

    def _scan_failed(self, error):
        self._scan_running = False
        self._scan_again = False
        self.refresh_button.set_sensitive(True)
        self.status.set_text(self.tr('scan_error', error=error))
        return GLib.SOURCE_REMOVE

    def download_video(self):
        url = self.url_entry.get_text().strip()
        if not is_youtube_url(url):
            self.show_message(self.tr('invalid_url'), Gtk.MessageType.INFO)
            return
        if not ytdlp_available():
            self.show_message(self.tr('missing_ytdlp'), Gtk.MessageType.ERROR)
            return
        destination = Path.home() / 'Videos' / 'LocalFlix'
        destination.mkdir(parents=True, exist_ok=True)
        self.download_button.set_sensitive(False)
        self.url_entry.set_sensitive(False)
        self.status.set_text(self.tr('download_started'))
        threading.Thread(target=self._download_worker, args=(url, destination), daemon=True).start()

    def _download_worker(self, url, destination):
        try:
            code, output = download_youtube(url, destination,
                lambda progress: GLib.idle_add(self.status.set_text, self.tr('download_progress', progress=progress)))
            GLib.idle_add(self.download_finished, code, output, str(destination))
        except Exception as exc:
            GLib.idle_add(self.download_failed, str(exc))

    def download_finished(self, code, output, destination):
        self.download_button.set_sensitive(True)
        self.url_entry.set_sensitive(True)
        if code == 0:
            self.url_entry.set_text('')
            self.refresh()
            self.status.set_text(self.tr('download_done'))
        else:
            self.status.set_text(self.tr('download_failed'))
            self.show_message(self.tr('download_error') + '\n\n' + output,
                              Gtk.MessageType.ERROR)
        return False

    def download_failed(self, error):
        self.download_button.set_sensitive(True)
        self.url_entry.set_sensitive(True)
        self.status.set_text(self.tr('download_failed'))
        self.show_message(self.tr('start_error', error=error), Gtk.MessageType.ERROR)
        return False

    def show_message(self, text, message_type):
        dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=message_type,
                                   buttons=Gtk.ButtonsType.OK, text=text)
        dialog.run()
        dialog.destroy()

    def render(self):
        self.store.clear()
        if self.view_mode == 'cards':
            for child in self.cards.get_children():
                self.cards.remove(child)
        paths = search_videos(self.videos, self.query)
        for path in paths:
            name = Path(path).stem
            try:
                stat = os.stat(path)
                size = stat.st_size
                size_text = f'{size / (1024**3):.1f} GB' if size >= 1024**3 else f'{size / (1024**2):.0f} MB'
                date_text = __import__('datetime').datetime.fromtimestamp(stat.st_mtime).strftime('%d.%m.%Y')
            except OSError:
                size_text, date_text = '—', '—'
            if self.view_mode == 'cards':
                self.add_card(path, name)
            else:
                self.store.append([name, date_text, size_text, path, None])
        if self.view_mode == 'cards':
            self.cards.show_all()
            GLib.idle_add(self._queue_visible_covers)
        self.status.set_text(self.tr('video_count', shown=len(paths), indexed=len(self.videos)))

    def play(self):
        model, selected = self.table.get_selection().get_selected()
        if selected is None:
            self.show_message(self.tr('play_select'), Gtk.MessageType.INFO)
            return
        self.play_path(model[selected][3])

    def play_path(self, path):
        try:
            play_video(path)
            self.settings.remember_watched(path)
        except PlayerError as exc:
            self.show_message(self.tr('play_error', error=exc), Gtk.MessageType.ERROR)
