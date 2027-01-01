#
#      Copyright (C) 2014 Tommy Winther, TermeHansen
#
#  https://github.com/xbmc-danish-addons/plugin.video.drnu
#
#  This Program is free software; you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation; either version 2, or (at your option)
#  any later version.
#
#  This Program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this Program; see the file LICENSE.txt.  If not, write to
#  the Free Software Foundation, 675 Mass Ave, Cambridge, MA 02139, USA.
#  http://www.gnu.org/copyleft/gpl.html
"""Recent search terms, stored as JSON in the addon profile directory.

Kodi's keyboard has no history of its own, so the addon keeps the last few
terms here and lists them in the search folder. The file is a plain JSON
array of strings, newest first, so it can be read or edited by hand.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Union

DEFAULT_LIMIT = 10


class SearchHistory:
    """The most recent search terms, newest first, capped at ``limit``."""

    def __init__(self, path: Union[str, Path], limit: int = DEFAULT_LIMIT) -> None:
        self.path = Path(path)
        self.limit = limit

    def terms(self) -> List[str]:
        """The stored terms, newest first. A missing or corrupt file reads
        as an empty history: the search folder must open regardless."""
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        return [term for term in data if isinstance(term, str) and term][:self.limit]

    def add(self, term: str) -> None:
        """Put ``term`` at the front, dropping an older spelling of it."""
        term = (term or '').strip()
        if not term:
            return
        terms = [t for t in self.terms() if t.lower() != term.lower()]
        terms.insert(0, term)
        self._write(terms[:self.limit])

    def remove(self, term: str) -> None:
        self._write([t for t in self.terms() if t.lower() != (term or '').strip().lower()])

    def clear(self) -> None:
        self._write([])

    def _write(self, terms: List[str]) -> None:
        self.path.write_text(json.dumps(terms, ensure_ascii=False), encoding='utf-8')
