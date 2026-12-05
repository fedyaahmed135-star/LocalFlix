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
        self.data.setdefault('recently_watched', [])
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

    def add_folder(self, folder):
        folder = str(Path(folder).expanduser())
        if folder in self.data['folders']:
            return False
        self.data['folders'].append(folder)
        self._save()
        return True

    def remember_watched(self, path):
        path = str(Path(path))
        recent = [item for item in self.data['recently_watched'] if item != path]
        recent.insert(0, path)
        self.data['recently_watched'] = recent[:30]
        self._save()

    def recently_watched(self):
        return list(self.data['recently_watched'])
