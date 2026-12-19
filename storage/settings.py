"""Persist library folders and recently watched videos as JSON."""
import json
from pathlib import Path


class AppSettings:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path.home() / '.config' / 'localflix' / 'settings.json'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = self._load()
        if 'folders' not in self.data:
            self.data['folders'] = [str(Path.home() / 'Videos'), str(Path.home() / 'Downloads')]
        self.data.setdefault('flat_folders', [])
        self.data.setdefault('recently_watched', [])
        self.data.setdefault('language', 'az')
        self._save()

    def _load(self):
        try:
            return json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return {}

    def _save(self):
        temp_path = self.path.with_suffix('.tmp')
        temp_path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
        temp_path.replace(self.path)

    def get_folders(self):
        return list(self.data['folders'])

    def add_folder(self, folder, recursive=True):
        folder = str(Path(folder).expanduser())
        key = 'folders' if recursive else 'flat_folders'
        other_key = 'flat_folders' if recursive else 'folders'
        if folder in self.data[key]:
            return False
        self.data[other_key] = [item for item in self.data[other_key] if item != folder]
        self.data['folders'].append(folder)
        if not recursive:
            self.data['folders'].remove(folder)
            self.data['flat_folders'].append(folder)
        self._save()
        return True

    def get_flat_folders(self):
        return list(self.data['flat_folders'])

    def remember_watched(self, path):
        path = str(Path(path))
        recent = [item for item in self.data['recently_watched'] if item != path]
        recent.insert(0, path)
        self.data['recently_watched'] = recent[:30]
        self._save()

    def recently_watched(self):
        return list(self.data['recently_watched'])

    def get_language(self):
        return self.data.get('language', 'az')

    def set_language(self, language):
        if language not in ('az', 'en'):
            return
        self.data['language'] = language
        self._save()
