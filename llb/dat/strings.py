"""The client's string layer: tables, formats and the `${…}` renderer.

A string property does not carry text. It carries a reference into a per-locale
string table: a table id, a token, and optionally variables. This module loads
those tables from the locale archives and turns a reference into the text and the
format the Java backend writes.

Ported from the decompiled `StringTableLoader`, `StringFormatBuilder`,
`StringParser`, `StringRenderer` and `KnownVariablesManager` of
`delta-lotro-dat-utils` (Apache 2.0, Damien Morcellet); see `NOTICE`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .javafmt import java_float32
from .properties import Reader, StringInfo

KNOWN_VARIABLES_FILE = Path(__file__).with_name('known_variables.json')

# Locale key -> candidate file names, in the order the client uses them.
LOCALE_FILES = {
    'en': ('client_local_English.dat', 'client_local_EN_GB.dat'),
    'de': ('client_local_DE.dat',),
    'fr': ('client_local_FR.dat',),
    'ru': ('client_local_Russian.dat',),
    'zh': ('client_local_Chinese.dat',),
    'es': ('client_local_ES.dat',),
}

TAG_CODES = set('1bBCDEGHIKLmMnNOPpRSTUvVWfF')


# -- variable names --------------------------------------------------------

def hash_name(name: str) -> int:
    """The client's 28-bit hash of a variable name."""
    value = 0
    for byte in name.encode('ascii', 'replace'):
        value = (value << 4) + byte
        high = value & 0xF0000000
        value ^= high >> 24
    return value & 0xFFFFFFF


class KnownVariables:
    # The client injects these five at runtime; their ids do not follow the
    # name hash, which is why the library registers them explicitly.
    RUNTIME = {
        65808821: 'PLAYER',
        246996147: 'CLASS',
        65824981: 'RACE',
        788899: 'CURRENT',
        104736179: 'MAX',
    }

    def __init__(self, names=()):
        self.by_hash: dict[int, str] = {}
        for name in names:
            self.by_hash[hash_name(name)] = name
        self.by_hash.update(self.RUNTIME)

    @classmethod
    def load(cls, path: Path = KNOWN_VARIABLES_FILE) -> 'KnownVariables':
        return cls(json.loads(path.read_text(encoding='utf-8')))

    def name(self, value: int) -> str | None:
        return self.by_hash.get(value)


# -- string tables ---------------------------------------------------------

# Only entries in this range of a locale archive are string tables. Everything
# else the client stores there (0x0A, 0x22, 0x41, 0x42, 0xFF …) is another kind
# of record and must not reach `load_string_table`.
STRING_TABLE_TOP_BYTE = 0x25


def is_string_table(file_id: int) -> bool:
    """Whether an archive entry id can hold a string table."""
    return (file_id >> 24) == STRING_TABLE_TOP_BYTE


@dataclass
class StringTableEntry:
    parts: list[str]
    variable_ids: list[int]
    variable_names: list[str] | None = None


@dataclass
class StringTable:
    data_id: int
    entries: dict[int, StringTableEntry] = field(default_factory=dict)


def _first_bytes(data: bytes, count: int = 16) -> str:
    """The head of a record as hex, for an error that names what it saw."""
    return ' '.join('%02X' % byte for byte in data[:count])


def load_string_table(data: bytes, hint: str = '') -> StringTable:
    """One string table from the raw bytes of an archive entry.

    Only entries in the client's `0x25` range are string tables; everything else
    in a locale archive (0x0A, 0x22, 0x41, 0x42, 0xFF …) raises here. Every
    message carries the entry (`hint`), the offset and the first bytes, because
    "Unexpected string table marker" alone says nothing about where it happened.
    """
    wo = (' in %s' % hint) if hint else ''
    if len(data) < 8:
        raise ValueError('String table%s: only %d bytes, first bytes %s'
                         % (wo, len(data), _first_bytes(data)))
    reader = Reader(data)
    table = StringTable(reader.u32())
    marker = reader.u32()
    if not 0 <= marker <= 2:
        raise ValueError('String table %08X%s: marker %d at offset 4, first bytes %s'
                         % (table.data_id, wo, marker, _first_bytes(data)))
    count = reader.tsize()
    for index in range(count):
        offset = reader.pos
        token = reader.u32()
        entry_marker = reader.u32()
        if entry_marker != 0:
            raise ValueError('String table %08X%s: entry %d of %d (token %08X) has '
                             'marker %d at offset %d'
                             % (table.data_id, wo, index + 1, count, token,
                                entry_marker, offset))
        parts = [reader.utf16() for _ in range(reader.u32())]
        variable_ids = [reader.u32() for _ in range(reader.u32())]
        variable_names = None
        if reader.boolean():
            variable_names = [reader.utf16() for _ in range(reader.u32())]
        table.entries[token] = StringTableEntry(parts, variable_ids, variable_names)
    return table


class StringsManager:
    """One locale: table id -> string table, loaded on demand."""

    def __init__(self, archive, known: KnownVariables):
        self.archive = archive
        self.known = known
        self.tables: dict[int, StringTable | None] = {}

    def table(self, table_id: int) -> StringTable | None:
        if table_id not in self.tables:
            data = self.archive.read(table_id)
            self.tables[table_id] = (load_string_table(data, '0x%08X' % table_id)
                                     if data else None)
        return self.tables[table_id]

    def entry(self, table_id: int, token_id: int) -> StringTableEntry | None:
        table = self.table(table_id)
        return None if table is None else table.entries.get(token_id)


# -- parts -----------------------------------------------------------------

@dataclass
class LiteralPart:
    value: str


@dataclass
class Tag:
    code: str
    negative: bool = False

    def __str__(self):
        return ('!' if self.negative else '') + self.code


@dataclass
class OptionItem:
    text: str
    tags: list[Tag] | None = None


@dataclass
class VariablePart:
    index: int
    options: list[OptionItem] | None = None


def extract_tags(value: str) -> str | None:
    start = value.find('[')
    if start == -1:
        return None
    end = value.find(']', start + 1)
    if end == -1:
        end = len(value)
    return value[start + 1:end]


def parse_tags(text: str) -> list[Tag]:
    tags = []
    negative = False
    for char in text:
        if char == ',':
            continue
        if char == '!':
            negative = True
            continue
        if char in TAG_CODES:
            tags.append(Tag(char, negative))
        negative = False
    return tags


def parse_option(text: str) -> OptionItem:
    tags_text = extract_tags(text)
    if tags_text is None:
        return OptionItem(text)
    return OptionItem(text[:text.find('[')], parse_tags(tags_text))


def parse_options(text: str) -> list[OptionItem]:
    return [parse_option(item) for item in text.split('|')]


_INTEGER = re.compile(r'[+-]?\d+$')


def parse_integer(text: str) -> int | None:
    text = text.strip()
    if text == 'INFINITY':
        return 2 ** 31 - 1
    return int(text) if _INTEGER.match(text) else None


def parse_parts(text: str) -> list:
    """Split a label part into literals and `#n:…` variable references."""
    result = []
    index = 0
    while index < len(text):
        found = _parse_variable(text, index)
        if found is not None:
            part, start, end = found
            if start > index:
                result.append(LiteralPart(text[index:start]))
            result.append(part)
            index = end + 1
            continue
        result.append(LiteralPart(text[index:]))
        index = len(text)
    return result


def _parse_variable(text: str, index: int):
    sharp = text.find('#', index)
    if sharp == -1:
        return None
    colon = text.find(':', sharp + 1)
    if colon == -1:
        return None
    start = sharp
    if colon == sharp + 1:
        colon = text.find(':', sharp + 2)
        sharp += 1
        if colon == -1:
            return None
    number = parse_integer(text[sharp + 1:colon])
    if number is None:
        return None
    options = None
    end = colon
    open_brace = text.find('{', colon + 1)
    if open_brace != -1:
        close_brace = text.find('}', open_brace + 1)
        if close_brace != -1:
            end = close_brace
        options = parse_options(text[open_brace + 1:close_brace])
    return VariablePart(number, options), start, end


# -- format building -------------------------------------------------------

def build_format(entry: StringTableEntry, known: KnownVariables) -> str | None:
    """The text with `${NAME}` markers, before any variable is filled in."""
    if not entry.parts:
        return None
    parts = [parse_parts(part) if part else [LiteralPart('')] for part in entry.parts]
    if any(isinstance(item, VariablePart) for group in parts for item in group):
        return _format_with_variables(entry, parts, known)
    return _format_without_variables(entry, known)


def _format_without_variables(entry: StringTableEntry, known: KnownVariables) -> str:
    out = [entry.parts[0]]
    for index in range(1, len(entry.parts)):
        if len(entry.variable_ids) >= index:
            variable_id = entry.variable_ids[index - 1]
            name = known.name(variable_id)
            out.append('${' + (name if name is not None else '#%d' % variable_id) + '}')
        out.append(entry.parts[index])
    return ''.join(out)


def _format_with_variables(entry: StringTableEntry, parts, known: KnownVariables) -> str:
    names: dict[int, str] = {}
    position = 0
    for group in parts:
        for item in group:
            if not isinstance(item, VariablePart) or item.index in names:
                continue
            variable_id = entry.variable_ids[position]
            name = known.name(variable_id)
            names[item.index] = name if name is not None else str(variable_id)
            position += 1
    out = []
    for group in parts:
        for item in group:
            if isinstance(item, LiteralPart):
                out.append(item.value)
                continue
            name = names[item.index]
            if item.options is None:
                if item.index > 0:
                    out.append('${' + name + '}')
                continue
            out.append('${' + name + ':')
            for position, option in enumerate(item.options):
                if position:
                    out.append('|')
                out.append(option.text)
                if option.tags is not None:
                    out.append('[' + ','.join(str(tag) for tag in option.tags) + ']')
            out.append('}')
    return ''.join(out)


# -- rendering -------------------------------------------------------------

def render(format_text: str, variables: dict) -> str:
    """Fill `${…}` in a format; an unknown variable renders as its name."""
    out = []
    index = 0
    while True:
        start = format_text.find('${', index)
        if start == -1:
            out.append(format_text[index:])
            break
        out.append(format_text[index:start])
        end = format_text.find('}', start + 2)
        if end != -1:
            name = format_text[start + 2:end]
            index = end + 1
        else:
            name = format_text[start + 2:]
            index = len(format_text)
        out.append(_render_variable(name, variables))
        if end == -1:
            break
    return ''.join(out)


def _render_variable(text: str, variables: dict) -> str:
    colon = text.find(':')
    if colon == -1:
        value = variables.get(text)
        return _fix_name(text if value is None else value)
    name = text[:colon]
    value = variables.get(name) or ''
    return _choose_option(parse_options(text[colon + 1:]), value)


def _fix_name(value: str) -> str:
    bracket = value.rfind('[')
    return value if bracket == -1 else value[:bracket]


def _choose_option(options: list[OptionItem], value: str) -> str:
    tags_text = extract_tags(value)
    best = 0
    chosen = None
    default = None
    for option in options:
        matches = _count_common_tags(option, value, tags_text)
        if matches > best:
            chosen = option
            best = matches
        if option.tags is None and default is None:
            default = option
    if best == 0:
        chosen = default
    return '' if chosen is None else chosen.text


def _count_common_tags(option: OptionItem, value: str, tags_text: str | None) -> int:
    if option.tags is None:
        return 0
    matches = 0
    for tag in option.tags:
        if tag.code == 'E':
            if not value:
                continue
            matches += 1
            continue
        index = -1 if tags_text is None else tags_text.find(tag.code)
        if tag.negative:
            if index == -1:
                matches += 1
            continue
        if index != -1:
            matches += 1
    return matches


# -- the whole reference ---------------------------------------------------

class TextContext:
    """Renders string properties for the requested locales."""

    def __init__(self, managers: dict[str, StringsManager], known: KnownVariables,
                 default: str):
        self.managers = managers
        self.known = known
        self.default = default
        # A table entry without variables always renders to the same text, and
        # many records share entries; caching it keeps a full export bearable.
        self._formats: dict[tuple, str | None] = {}
        self._texts: dict[tuple, str | None] = {}

    def format_for(self, info: StringInfo, locale: str | None = None) -> str | None:
        manager = self.managers.get(locale or self.default)
        if manager is None:
            return None
        return self._format(info, manager)

    def text_for(self, info: StringInfo, locale: str) -> str | None:
        manager = self.managers.get(locale)
        if manager is None:
            return None
        return self._render(info, manager)

    def _format(self, info: StringInfo, manager: StringsManager | None) -> str | None:
        if manager is None:
            return None
        if info.literal is not None:
            return info.literal
        key = (id(manager), info.data_id, info.token)
        cached = info.variables == {} and key in self._formats
        if cached:
            return self._formats[key]
        entry = manager.entry(info.data_id, info.token)
        value = None if entry is None else build_format(entry, self.known)
        if not info.variables:
            self._formats[key] = value
        return value

    def _render(self, info: StringInfo, manager: StringsManager) -> str | None:
        key = (id(manager), info.data_id, info.token)
        if info.literal is None and not info.variables and key in self._texts:
            return self._texts[key]
        text = self._render_uncached(info, manager)
        if info.literal is None and not info.variables:
            self._texts[key] = text
        return text

    def _render_uncached(self, info: StringInfo, manager: StringsManager) -> str | None:
        format_text = self._format(info, manager)
        if format_text is None or info.literal is not None:
            return format_text
        variables = {}
        for token, value in info.variables.items():
            name = self.known.name(token)
            if isinstance(value, StringInfo):
                variables[name] = self._render(value, manager)
            elif isinstance(value, float):
                variables[name] = java_float32(value)
            elif value is not None:
                variables[name] = str(value)
        return render(format_text, variables) if '${' in format_text else format_text

    def value_and_texts(self, info: StringInfo):
        """The display format and the text per locale, as the backend writes them."""
        value = self._format(info, self.managers.get(self.default))
        texts = {}
        for locale in sorted(self.managers):
            manager = self.managers[locale]
            text = self._render(info, manager)
            format_text = self._format(info, manager)
            # An unresolved format is more useful than an empty or marker-laden text.
            if text is None or not text.strip() or (format_text is not None and '${' in format_text):
                if format_text is not None and format_text.strip():
                    text = format_text
            texts[locale] = text
        return value, texts
