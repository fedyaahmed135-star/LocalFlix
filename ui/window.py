"""GTK window and view logic for LocalFlix."""
import hashlib
import os
import threading
from pathlib import Path
from urllib.parse import urlparse

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('Pango', '1.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango

from downloads.youtube import download_youtube, is_youtube_url, ytdlp_available
from library.scanner import detect_obs_recording_folders, scan_videos, search_videos
from player.player import play_video, PlayerError
from storage.settings import AppSettings


class LocalFlixWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title='LocalFlix — Video kitabxanam')
        self.set_default_size(1080, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.settings = AppSettings()
        for obs_folder in detect_obs_recording_folders():
            self.settings.add_folder(obs_folder, recursive=False)
        self.folders = self.settings.get_folders()
        self.flat_folders = self.settings.get_flat_folders()
        self.videos = []
        self.query = ''
        self.view_mode = 'list'
        self.cover_cache = Path.home() / '.cache' / 'localflix' / 'covers'
        self.cover_cache.mkdir(parents=True, exist_ok=True)
        self.pixbufs = {}
        self._build()
        self.nav_buttons['home'].get_style_context().add_class('nav-active')
        self.toggle_view()
        self.refresh()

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
        for key, label in [('home', 'Ana səhifə'), ('library', 'Kitabxana'), ('settings', 'Parametrlər')]:
            button = Gtk.Button(label=label)
            button.set_halign(Gtk.Align.FILL)
            button.get_style_context().add_class('nav')
            button.connect('clicked', self.on_nav, key)
            sidebar.pack_start(button, False, False, 0)
            self.nav_buttons[key] = button
        offline = Gtk.Label(label='Oflayn kitabxana', xalign=0)
        offline.get_style_context().add_class('muted')
        sidebar.pack_end(offline, False, False, 6)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        outer.set_border_width(24)
        shell.pack_start(outer, True, True, 0)
        title = Gtk.Label(label='Kitabxana', xalign=0)
        title.get_style_context().add_class('title')
        outer.pack_start(title, False, False, 0)

        searchrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text('Video axtar…')
        self.entry.connect('changed', self.on_search)
        searchrow.pack_start(self.entry, True, True, 0)
        refresh = Gtk.Button(label='Yenilə')
        refresh.connect('clicked', lambda *_: self.refresh())
        searchrow.pack_start(refresh, False, False, 0)
        self.view_button = Gtk.Button(label='Kartlar')
        self.view_button.connect('clicked', self.toggle_view)
        searchrow.pack_start(self.view_button, False, False, 0)
        outer.pack_start(searchrow, False, False, 0)

        self.downloadrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.url_entry = Gtk.Entry()
        self.url_entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, 'insert-link-symbolic')
        self.url_entry.set_placeholder_text('YouTube linkini bura yapışdırın')
        self.url_entry.connect('activate', lambda *_: self.download_video())
        self.downloadrow.pack_start(self.url_entry, True, True, 0)
        self.download_button = Gtk.Button(label='Endir')
        self.download_button.get_style_context().add_class('accent')
        self.download_button.connect('clicked', lambda *_: self.download_video())
        self.downloadrow.pack_start(self.download_button, False, False, 0)
        outer.pack_start(self.downloadrow, False, False, 0)

        sectionrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        section = Gtk.Label(label='Videolar', xalign=0)
        section.get_style_context().add_class('section')
        sectionrow.pack_start(section, True, True, 0)
        add = Gtk.Button(label='Qovluq əlavə et')
        add.connect('clicked', self.add_folder)
        sectionrow.pack_end(add, False, False, 0)
        outer.pack_start(sectionrow, False, False, 0)

        self.store = Gtk.ListStore(str, str, str, str, GdkPixbuf.Pixbuf)
        self.table = Gtk.TreeView(model=self.store)
        for column_title, column_index, expand in [('Ad', 0, True), ('Tarix', 1, False), ('Ölçü', 2, False)]:
            renderer = Gtk.CellRendererText()
            column = Gtk.TreeViewColumn(column_title, renderer, text=column_index)
            column.set_expand(expand)
            self.table.append_column(column)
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
        self.status = Gtk.Label(label='Kitabxana hazırlanır…', xalign=0)
        self.status.get_style_context().add_class('muted')
        bottom.pack_start(self.status, True, True, 0)
        play = Gtk.Button(label='Oynat')
        play.get_style_context().add_class('accent')
        play.connect('clicked', lambda *_: self.play())
        bottom.pack_end(play, False, False, 0)
        outer.pack_start(bottom, False, False, 0)
        self.connect('key-press-event', self.on_key)

    def on_nav(self, _button, page):
        for key, button in self.nav_buttons.items():
            context = button.get_style_context()
            context.remove_class('nav-active')
            if key == page:
                context.add_class('nav-active')
        if page == 'settings':
            self.open_settings()
            return
        desired = 'cards' if page == 'home' else 'list'
        if self.view_mode != desired:
            self.toggle_view()
        self.downloadrow.set_visible(page == 'home')

    def open_settings(self):
        dialog = Gtk.Dialog(title='Parametrlər', transient_for=self, flags=0)
        dialog.add_button('Bağla', Gtk.ResponseType.CLOSE)
        dialog.add_button('＋ Qovluq əlavə et', Gtk.ResponseType.APPLY)
        box = dialog.get_content_area()
        box.set_spacing(10)
        box.set_border_width(18)
        heading = Gtk.Label(label='Video axtarılan qovluqlar', xalign=0)
        heading.get_style_context().add_class('section')
        box.pack_start(heading, False, False, 0)
        for folder in self.folders:
            label = Gtk.Label(label='📁  ' + folder, xalign=0)
            label.set_selectable(True)
            box.pack_start(label, False, False, 0)
        for folder in self.flat_folders:
            label = Gtk.Label(label='🎥  OBS: ' + folder, xalign=0)
            label.set_selectable(True)
            box.pack_start(label, False, False, 0)
        box.show_all()
        response = dialog.run()
        dialog.destroy()
        if response == Gtk.ResponseType.APPLY:
            self.add_folder()
        for button in self.nav_buttons.values():
            button.get_style_context().remove_class('nav-active')
        self.nav_buttons['home' if self.view_mode == 'cards' else 'library'].get_style_context().add_class('nav-active')

    def on_search(self, _entry):
        self.query = self.entry.get_text().strip().casefold()
        self.render()

    def toggle_view(self, *_args):
        if self.view_mode == 'list':
            self.view_mode = 'cards'
            self.view_button.set_label('Siyahı')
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
            self.content_stack.add_named(self.card_scroll, 'cards')
            self.card_scroll.show_all()
            self.content_stack.set_visible_child_name('cards')
        else:
            self.view_mode = 'list'
            self.view_button.set_label('Kartlar')
            self.content_stack.set_visible_child_name('list')
        self.render()

    def on_card_activated(self, _flowbox, child):
        self.play_path(child.get_child().video_path)

    def cover_for(self, path):
        if path in self.pixbufs:
            return self.pixbufs[path]
        digest = hashlib.sha1(path.encode('utf-8', errors='replace')).hexdigest()
        cover = self.cover_cache / f'{digest}.jpg'
        if not cover.exists() and os.path.isfile('/usr/bin/ffmpeg'):
            import subprocess
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', '00:00:03', '-i', path,
                '-frames:v', '1', '-vf', 'scale=240:135:force_original_aspect_ratio=decrease,pad=240:135:(ow-iw)/2:(oh-ih)/2',
                '-y', str(cover)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(cover), 240, 135, True)
        except Exception:
            pixbuf = None
        self.pixbufs[path] = pixbuf
        return pixbuf

    def add_card(self, path, title):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.video_path = path
        pixbuf = self.cover_for(path)
        image = Gtk.Image.new_from_pixbuf(pixbuf) if pixbuf else Gtk.Image.new_from_icon_name('video-x-generic', Gtk.IconSize.DIALOG)
        if not pixbuf:
            image.set_size_request(240, 135)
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
        self.cards.add(eventbox)

    def on_key(self, _window, event):
        if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval == Gdk.KEY_f:
            self.entry.grab_focus()
            return True
        return False

    def add_folder(self, *_args):
        dialog = Gtk.FileChooserDialog(title='Video qovluğunu seç', parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
            buttons=('Ləğv et', Gtk.ResponseType.CANCEL, 'Seç', Gtk.ResponseType.ACCEPT))
        response = dialog.run()
        folder = dialog.get_filename() if response == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if folder and self.settings.add_folder(folder):
            self.folders = self.settings.get_folders()
            self.flat_folders = self.settings.get_flat_folders()
            self.refresh()

    def refresh(self):
        self.status.set_text('Videolar axtarılır…')
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        self.videos = scan_videos(self.folders, self.flat_folders)
        self.render()

    def download_video(self):
        url = self.url_entry.get_text().strip()
        if not is_youtube_url(url):
            self.show_message('YouTube linki daxil edin.', Gtk.MessageType.INFO)
            return
        if not ytdlp_available():
            self.show_message('yt-dlp tapılmadı. Proqramı quraşdırın və yenidən cəhd edin.', Gtk.MessageType.ERROR)
            return
        destination = Path.home() / 'Videos' / 'LocalFlix'
        destination.mkdir(parents=True, exist_ok=True)
        self.download_button.set_sensitive(False)
        self.url_entry.set_sensitive(False)
        self.status.set_text('YouTube videosu endirilir…')
        threading.Thread(target=self._download_worker, args=(url, destination), daemon=True).start()

    def _download_worker(self, url, destination):
        try:
            code, output = download_youtube(url, destination,
                lambda progress: GLib.idle_add(self.status.set_text, f'Endirilir… {progress}'))
            GLib.idle_add(self.download_finished, code, output, str(destination))
        except Exception as exc:
            GLib.idle_add(self.download_failed, str(exc))

    def download_finished(self, code, output, destination):
        self.download_button.set_sensitive(True)
        self.url_entry.set_sensitive(True)
        if code == 0:
            self.settings.add_folder(destination)
            self.folders = self.settings.get_folders()
            self.flat_folders = self.settings.get_flat_folders()
            self.url_entry.set_text('')
            self.refresh()
            self.status.set_text('Endirmə tamamlandı · video kitabxanaya əlavə edildi')
        else:
            self.status.set_text('Endirmə baş tutmadı')
            self.show_message('Video endirilə bilmədi. İnternet bağlantısını və linki yoxlayın.\n\n' + output,
                              Gtk.MessageType.ERROR)
        return False

    def download_failed(self, error):
        self.download_button.set_sensitive(True)
        self.url_entry.set_sensitive(True)
        self.status.set_text('Endirmə baş tutmadı')
        self.show_message(f'Endirməni başlatmaq mümkün olmadı:\n{error}', Gtk.MessageType.ERROR)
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
        self.status.set_text(f'{len(paths)} video göstərilir · {len(self.videos)} video indeksləndi')

    def play(self):
        model, selected = self.table.get_selection().get_selected()
        if selected is None:
            self.show_message('Oynatmaq üçün siyahıdan video seçin.', Gtk.MessageType.INFO)
            return
        self.play_path(model[selected][3])

    def play_path(self, path):
        try:
            play_video(path)
            self.settings.remember_watched(path)
        except PlayerError as exc:
            self.show_message(f'Videonu açmaq mümkün olmadı:\n{exc}', Gtk.MessageType.ERROR)
