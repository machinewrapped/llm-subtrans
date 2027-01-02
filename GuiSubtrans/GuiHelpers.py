import logging
import os
import unicodedata
from enum import Enum, auto

import darkdetect # type: ignore

from PySide6.QtCore import Qt, QMimeData
from PySide6.QtWidgets import (QApplication, QFormLayout)

from GuiSubtrans.Widgets.OptionsWidgets import DropdownHeader
from PySubtrans.Helpers.Resources import GetResourcePath
from PySubtrans.Helpers.Localization import _
from PySubtrans.SettingsType import SettingsType
from PySubtrans.SubtitleFormatRegistry import SubtitleFormatRegistry
from PySubtrans.Transcription.AudioExtractor import SUPPORTED_MEDIA_EXTENSIONS
from PySubtrans.Transcription.TranscriptionProvider import TranscriptionProvider, TranscriptionProviderKind
from PySubtrans.TranslationProvider import ProviderKind, TranslationProvider

class FileKind(Enum):
    """
    How the GUI opens a file: subtitles are loaded for translation, media is transcribed.
    """
    Subtitles = auto()
    Media = auto()

def GetProviderDropdownValues(provider_names : list[str], settings : SettingsType|None = None) -> list[str|DropdownHeader]:
    """
    Group provider names by kind under headings, for a provider selector.
    A single group is returned without a heading.

    Gateways are opt-in: only those in `enabled_gateways` are offered.
    Cloud platforms are opt-out: those in `disabled_cloud_providers` are hidden.
    Without settings every provider is offered.
    """
    headings = {
        ProviderKind.Direct: _("Model providers"),
        ProviderKind.Platform: _("Cloud platforms"),
        ProviderKind.Gateway: _("Gateways and routers"),
        ProviderKind.Custom: _("Custom"),
    }

    if settings is not None:
        provider_names = [name for name in provider_names if IsProviderEnabled(name, settings)]

    groups : dict[ProviderKind, list[str]] = {}
    for name in provider_names:
        groups.setdefault(TranslationProvider.get_provider_kind(name), []).append(name)

    if len(groups) < 2:
        return list(provider_names)

    values : list[str|DropdownHeader] = []
    for kind, heading in headings.items():
        if kind in groups:
            values.append(DropdownHeader(heading))
            values.extend(groups[kind])

    return values

def IsProviderEnabled(name : str, settings : SettingsType) -> bool:
    """
    Whether the provider visibility settings allow a provider to be offered for selection.
    """
    match TranslationProvider.get_provider_kind(name):
        case ProviderKind.Gateway:
            return name in settings.get_str_list('enabled_gateways')
        case ProviderKind.Platform:
            return name not in settings.get_str_list('disabled_cloud_providers')
        case _:
            return True

def GetTranscriptionProviderDropdownValues(provider_names : list[str]) -> list[str|DropdownHeader]:
    """Group transcription providers by where they run."""
    providers = TranscriptionProvider.get_providers()
    groups : dict[TranscriptionProviderKind, list[str]] = {}
    for name in provider_names:
        groups.setdefault(providers[name].kind, []).append(name)

    if len(groups) < 2:
        return list(provider_names)

    values : list[str|DropdownHeader] = []
    for kind, heading in ((TranscriptionProviderKind.Cloud, _("Cloud")), (TranscriptionProviderKind.Local, _("Local"))):
        if kind in groups:
            values.append(DropdownHeader(heading))
            values.extend(groups[kind])
    return values


def GetThemeNames():
    themes = []
    theme_path = GetResourcePath("theme")
    for file in os.listdir(theme_path):
        if file.endswith(".qss"):
            theme_name = os.path.splitext(file)[0]
            themes.append(theme_name)

    themes.sort()
    return themes

def LoadStylesheet(name):
    if not name or name == "default":
        name = "subtrans-dark" if darkdetect.isDark() else "subtrans"

    filepath = GetResourcePath("theme", f"{name}.qss")
    logging.info(f"Loading stylesheet from {filepath}")
    with open(filepath, 'r') as file:
        stylesheet = file.read()

    app : QApplication|None = QApplication.instance() # type: ignore
    if app is not None:
        app.setStyleSheet(stylesheet)

        scheme : Qt.ColorScheme = Qt.ColorScheme.Dark if 'dark' in name else Qt.ColorScheme.Light
        app.styleHints().setColorScheme(scheme)

    return stylesheet

def GetWrapKey(text : str, bucket_length : int = 10) -> tuple[int, ...]:
    """
    Group text by how it will wrap, for caching layout sizes.
    Each line wraps independently, so the key is the length of every line, rounded up to bucket_length.
    Sorted, because the order of the lines does not affect the total height.
    """
    if not text:
        return ()

    return tuple(sorted(-(-GetDisplayLength(line) // bucket_length) for line in text.split('\n')))

def GetDisplayLength(text : str) -> int:
    """
    Approximate width of text in Latin characters.
    East Asian wide and fullwidth characters take up about two.
    """
    if text.isascii():
        return len(text)

    return sum(2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1 for char in text)

def WrapKeyDominates(key : tuple[int, ...], other : tuple[int, ...]) -> bool:
    """
    True if text with the first wrap key is at least as tall as text with the other at any width.
    That holds if it has at least as many lines, and its lines are at least as long when both are sorted longest first.
    """
    if len(key) < len(other):
        return False

    return all(length >= other_length for length, other_length in zip(reversed(key), reversed(other)))

def DescribeLineCount(line_count : int, translated_count : int) -> str:
    if translated_count == 0:
        return _("{count} lines").format(count=line_count)
    elif line_count == translated_count:
        return _("{count} lines translated").format(count=translated_count)
    else:
        return _("{done} of {total} lines translated").format(done=translated_count, total=line_count)

def ClearForm(layout : QFormLayout):
    """
    Clear the widgets from a layout.
    Widgets are hidden and unparented immediately, then deleted once the event loop runs, so a rebuild in the same cycle cannot leave stale widgets painted.
    """
    while layout.rowCount():
        result = layout.takeRow(0)  # Pylance: TakeRowResult missing attrs in stubs
        for attr in ("labelItem", "fieldItem"):
            item = getattr(result, attr, None)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

def GetSubtitleExtensions() -> list[str]:
    """
    File extensions the GUI can open as a subtitle project, including project files.
    """
    return sorted(set(SubtitleFormatRegistry.enumerate_formats()).union(['.subtrans']))

def GetFileKind(filepath : str) -> FileKind|None:
    """
    Identify whether a file should be opened for translation or transcription, from its extension.
    """
    extension = os.path.splitext(filepath)[1].casefold()
    if extension in GetSubtitleExtensions():
        return FileKind.Subtitles

    if extension in SUPPORTED_MEDIA_EXTENSIONS:
        return FileKind.Media

    return None

def GetDroppedFile(mime : QMimeData|None) -> tuple[str, FileKind]|None:
    """
    Return the path and kind of a single dropped local file that the GUI can open.
    """
    if not mime or not mime.hasUrls():
        return None

    urls = mime.urls()
    if len(urls) != 1 or not urls[0].isLocalFile():
        return None

    filepath = urls[0].toLocalFile()
    kind = GetFileKind(filepath)
    return (filepath, kind) if kind else None
