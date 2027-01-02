#!/usr/bin/env python3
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
#
"""Write an XMLTV guide for DR's live channels, for a TVHeadend xmltv grabber.

This is not part of the Kodi addon: it runs from a cron job on the TVHeadend
box (see drxml/README.md) and reuses the addon's API client so the guide cannot
drift away from the endpoints the addon itself uses. It imports
resources.lib.tvapi, which needs the addon tree on sys.path and imports xbmc
for its log levels -- outside Kodi a stub stands in for that module.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import types
from datetime import timezone
from pathlib import Path
from typing import Any, Optional, Sequence, Tuple, Union
from xml.sax.saxutils import escape, quoteattr

from dateutil import parser as dtparser

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# tvapi imports xbmc for xbmc.LOGWARNING only; it does not exist outside Kodi
try:
    import xbmc  # noqa: F401
except ImportError:
    _xbmc_stub = types.ModuleType('xbmc')
    _xbmc_stub.LOGWARNING = 30
    sys.modules['xbmc'] = _xbmc_stub

from resources.lib import tvapi  # noqa: E402

# The settings the Api constructor reads. A credential-less Api browses and
# reads schedules without logging in, which is all the guide needs, and the
# request cache is pointless for a one-shot dump that is always live.
STANDALONE_SETTINGS = {
    'recache.cleanup': '1',
    'recache.expiration': '1',
    'recache.enabled': 'false',
    'fetch.full_plot': 'false',
    'drtv_username': '',
    'drtv_password': '',
}

# TVHeadend maps an XMLTV channel onto a service by display-name, and the
# service names come from the m3u playlist on the TVHeadend box. DR renamed
# this channel to 'DRTV' when it moved to drtv-platform; the playlist still
# says 'TVA Live', so both names are written and the EPG stays attached
# without a manual remap in the TVHeadend UI.
DISPLAY_NAME_ALIASES = {
    'DRTV': ('TVA Live',),
}


def tr(id: Any) -> str:
    """Stand-in for the addon's string lookup: the guide has no UI strings."""
    return str(id)


def get_setting(name: str) -> str:
    return STANDALONE_SETTINGS.get(name, '')


def log(message: Any, level: Optional[int] = None) -> None:
    print(message, file=sys.stderr)


def get_api(cache_path: Optional[Path] = None) -> tvapi.Api:
    """Api with a cache dir nothing else can reach.

    The cache dir holds the request cache and the Api reads a pickled token.p
    from it. A fixed path under the shared temp dir can be pre-created by
    another user on the box, who could then plant a token.p that gets
    unpickled as the cron account, so the default is a private directory that
    only this process knows. refresh=False skips the token refresh entirely:
    the guide reads public schedules and never logs in, so there is no token
    to load in the first place.
    """
    if cache_path is None:
        cache_path = Path(tempfile.mkdtemp(prefix='drnu-drxml-'))
    cache_path.mkdir(parents=True, exist_ok=True)
    return tvapi.Api(cache_path, tr, get_setting, log_func=log, refresh=False)


class Program:
    channel_id: str
    title: str
    description: str
    start: str
    stop: str
    episode: str = ''
    season: str = ''
    subtitle: str = ''
    category: str = ''
    icon: str = ''

    def to_xml(self) -> str:
        if not self.title:  # Don't parse if empty title
            return ''

        s = f'<programme start="{self.start}" stop="{self.stop}" channel={quoteattr(self.channel_id)}>\n'
        s += f'  <title lang="da">{escape(self.title)}</title>\n'
        if self.subtitle:
            s += f'  <sub-title lang="da">{escape(self.subtitle)}</sub-title>\n'
        s += f'  <desc lang="da">{escape(self.description or "")}</desc>\n'
        if self.season != '' or self.episode != '':
            s += f'  <episode-num system="xmltv_ns">{self.season} . {self.episode} . </episode-num>\n'
        if self.category:
            s += f'  <category lang="da">{escape(self.category)}</category>\n'
        if self.icon:
            s += f'  <icon src={quoteattr(self.icon)}/>\n'

        s += '</programme>\n'
        return s


class Channel:
    id: str
    name: str
    logo: str = ''
    aliases: Tuple[str, ...] = ()

    def to_xml(self) -> str:
        s = f'<channel id={quoteattr(self.id)}>\n'
        s += f'  <display-name lang="da">{escape(self.name)}</display-name>\n'
        for alias in self.aliases:
            s += f'  <display-name lang="da">{escape(alias)}</display-name>\n'
        if self.logo:
            s += f'  <icon src={quoteattr(self.logo)}/>\n'
        s += '</channel>\n'
        return s


def get_epg_datetime(timestr: str) -> str:
    """XMLTV timestamp, always UTC: '20270101190000 +0000'."""
    t = dtparser.parse(timestr)
    if t.tzinfo is None:
        # the API sends '...Z'; a naive value would be UTC as well
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc).strftime('%Y%m%d%H%M%S') + ' +0000'


def get_program(schedule: dict) -> Program:
    item = schedule['item']
    program = Program()
    program.channel_id = schedule['channelId']
    program.title = item.get('title', '')
    program.description = item.get('description', '')
    program.start = get_epg_datetime(schedule['startDate'])
    program.stop = get_epg_datetime(schedule['endDate'])

    # DR uses the season number for the broadcast year on one-off productions
    # ('P3 Guld', season 2026); an xmltv_ns season index would be nonsense for
    # those, so only real season numbers are converted to the 0-based index
    season = int(item.get('seasonNumber') or 0)
    if 0 < season < 100:
        program.season = str(season - 1)
    episode = int(item.get('episodeNumber') or 0)
    if episode != 0:
        program.episode = str(episode - 1)

    program.icon = (item.get('images') or {}).get('tile', '')
    return program


def get_programs(api: tvapi.Api, duration: int = 24, hour: Optional[int] = None) -> list:
    programs = []
    for channel in api.get_schedules(duration=duration, hour=hour):
        for schedule in channel['schedules']:
            programs.append(get_program(schedule))
    return programs


def get_channels(api: tvapi.Api) -> list:
    channels = []
    for channel_id in tvapi.CHANNEL_IDS:
        # /items/{id} is the only endpoint that carries the channel object;
        # the '/kanal/{id}' paths of the old API are gone
        item = api.get_item(channel_id)
        channel = Channel()
        channel.id = item['id']
        channel.name = item['title']
        channel.logo = (item.get('images') or {}).get('logo', '')
        channel.aliases = DISPLAY_NAME_ALIASES.get(channel.name, ())
        channels.append(channel)
    return channels


def generate(channels: Sequence[Channel] = (), programs: Sequence[Program] = (), file: Optional[Union[str, Path]] = None) -> Optional[str]:
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml += '<!DOCTYPE tv SYSTEM "xmltv.dtd">\n'
    xml += '<tv generator-info-name="plugin.video.drnu drxml">\n'
    for channel in channels:
        xml += channel.to_xml()

    xml += '\n'
    for program in programs:
        xml += program.to_xml()

    xml += '</tv>\n'
    if file is None:
        return xml

    # write and rename so a grabber reading guide.xml never sees half a file.
    # A cron run and a manual run can overlap, so each writes its own temp
    # name beside the target: a shared one would let the faster run rename
    # the file the slower one is still writing.
    target = Path(file)
    tmp = target.with_name(f'{target.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp')
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(xml)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return None


def main(argv: Optional[Sequence[str]] = None) -> int:
    aparser = argparse.ArgumentParser(description='DR online epg to XMLTV converter')

    aparser.add_argument('output_file', help='name of xml file to save to', nargs='?', default='guide.xml')
    aparser.add_argument('-D', '--days', help='number of days to fetch', default=7)
    aparser.add_argument('-H', '--hours', help='number of hours to fetch', default=None)
    args = aparser.parse_args(argv)

    api = get_api()
    try:
        print('getting channels...')
        channels = get_channels(api)

        if args.hours is not None:
            print(f'getting schedules, for a {args.hours} hours...')
            duration = int(args.hours)
            hour = None
        else:
            print(f'getting schedules, for a {args.days} days...')
            duration = int(args.days) * 24
            hour = 0  # from midnight, so today is on the guide in full

        programs = get_programs(api, hour=hour, duration=duration)

        print(f'writing "{args.output_file}"')
        generate(channels, programs, args.output_file)
    finally:
        # the private cache dir of this run goes with it
        shutil.rmtree(str(api.cachePath), ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
