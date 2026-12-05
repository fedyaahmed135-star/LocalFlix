#!/usr/bin/env python3
"""Start the LocalFlix desktop application."""
import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

from ui.window import LocalFlixWindow


def main():
    window = LocalFlixWindow()
    window.connect('destroy', Gtk.main_quit)
    window.show_all()
    Gtk.main()


if __name__ == '__main__':
    main()
