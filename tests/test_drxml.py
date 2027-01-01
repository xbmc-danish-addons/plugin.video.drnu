# -*- coding: utf-8 -*-
"""Tests for drxml, the XMLTV guide writer for TVHeadend.

drxml/drxml.py is a script, not a package module, so it is imported by path.
It reuses resources.lib.tvapi but has to run outside Kodi, where xbmc does not
exist: the last test runs it as a subprocess to keep that path honest.
"""
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

DRXML_DIR = Path(__file__).resolve().parent.parent / 'drxml'
if str(DRXML_DIR) not in sys.path:
    sys.path.insert(0, str(DRXML_DIR))

import drxml  # noqa: E402

CHANNEL_A = '4b2f55f1-0a85-469a-b751-81617f455938'
CHANNEL_B = '6bb0aa9b-4063-4bfd-88e8-643d3eba3617'


def _schedule(channel_id=CHANNEL_A, **item):
    schedule = {
        'channelId': channel_id,
        'startDate': '2027-01-01T19:05:00Z',
        'endDate': '2027-01-01T20:05:00Z',
        'item': {'title': 'P3 Guld: Showet', 'description': 'Live fra DR Koncertsalen'},
    }
    schedule['item'].update(item)
    return schedule


def test_epg_datetime_is_utc_with_offset_suffix():
    assert drxml.get_epg_datetime('2027-01-01T19:05:00Z') == '20270101190500 +0000'


def test_epg_datetime_converts_other_offsets_to_utc():
    assert drxml.get_epg_datetime('2027-01-01T21:05:00+02:00') == '20270101190500 +0000'


def test_epg_datetime_treats_naive_values_as_utc():
    assert drxml.get_epg_datetime('2027-01-01T19:05:00') == '20270101190500 +0000'


def test_get_program_maps_the_schedule_entry():
    program = drxml.get_program(_schedule(seasonNumber=3, episodeNumber=4,
                                         images={'tile': 'http://tile/1.png'}))
    assert program.channel_id == CHANNEL_A
    assert program.title == 'P3 Guld: Showet'
    assert program.description == 'Live fra DR Koncertsalen'
    assert program.start == '20270101190500 +0000'
    assert program.stop == '20270101200500 +0000'
    # xmltv_ns is 0-based on both axes
    assert (program.season, program.episode) == ('2', '3')
    assert program.icon == 'http://tile/1.png'


def test_get_program_ignores_the_broadcast_year_as_season():
    # DR puts the year in seasonNumber on one-off productions ('P3 Guld' 2026)
    program = drxml.get_program(_schedule(seasonNumber=2026, episodeNumber=1))
    assert program.season == ''
    assert program.episode == '0'


def test_get_program_survives_a_missing_images_object():
    program = drxml.get_program(_schedule(images=None))
    assert program.icon == ''


def test_program_to_xml_escapes_text_and_quotes_attributes():
    program = drxml.Program()
    program.channel_id = CHANNEL_A
    program.title = 'Børn & <venner>'
    program.description = '2 < 3 & "citat"'
    program.start = '20270101190500 +0000'
    program.stop = '20270101200500 +0000'
    program.icon = "http://img?A='1'&B='2'"

    xml = program.to_xml()
    element = ET.fromstring(xml)

    assert element.findtext('title') == 'Børn & <venner>'
    assert element.findtext('desc') == '2 < 3 & "citat"'
    assert element.find('icon').get('src') == "http://img?A='1'&B='2'"
    assert element.find('episode-num') is None


def test_program_to_xml_skips_entries_without_a_title():
    program = drxml.Program()
    program.channel_id = CHANNEL_A
    program.title = ''
    program.description = 'ingenting'
    program.start = '20270101190500 +0000'
    program.stop = '20270101200500 +0000'

    assert program.to_xml() == ''


def test_program_to_xml_writes_an_episode_number():
    program = drxml.get_program(_schedule(seasonNumber=2, episodeNumber=2))
    element = ET.fromstring(program.to_xml())

    episode = element.find('episode-num')
    assert episode.get('system') == 'xmltv_ns'
    assert episode.text == '1 . 1 . '


def test_channel_to_xml_writes_every_alias():
    channel = drxml.Channel()
    channel.id = CHANNEL_B
    channel.name = 'DRTV'
    channel.logo = 'http://logo.png'
    channel.aliases = drxml.DISPLAY_NAME_ALIASES['DRTV']

    element = ET.fromstring(channel.to_xml())

    assert element.get('id') == CHANNEL_B
    # TVHeadend matches a service by display-name, and the m3u still says 'TVA Live'
    assert [d.text for d in element.findall('display-name')] == ['DRTV', 'TVA Live']
    assert element.find('icon').get('src') == 'http://logo.png'


def test_generate_produces_parseable_xmltv():
    channel = drxml.Channel()
    channel.id = CHANNEL_A
    channel.name = 'DR1'
    programs = [drxml.get_program(_schedule())]

    root = ET.fromstring(drxml.generate([channel], programs))

    assert root.tag == 'tv'
    assert [c.get('id') for c in root.findall('channel')] == [CHANNEL_A]
    assert [p.get('channel') for p in root.findall('programme')] == [CHANNEL_A]


def test_generate_writes_the_file_atomically(tmp_path):
    channel = drxml.Channel()
    channel.id = CHANNEL_A
    channel.name = 'DR1'
    target = tmp_path / 'guide.xml'

    assert drxml.generate([channel], [drxml.get_program(_schedule())], target) is None

    assert ET.parse(target).getroot().tag == 'tv'
    assert list(tmp_path.iterdir()) == [target]


def test_generate_is_not_handed_mutable_defaults():
    assert ET.fromstring(drxml.generate()).tag == 'tv'


class FakeApi:
    def __init__(self):
        self.schedule_calls = []

    def get_item(self, id):
        if id == 'ca6083dc-5c28-442a-b539-f5c0b3564a98':
            return {'id': id, 'title': 'DRTV', 'images': {'logo': 'http://logo.png'}}
        return {'id': id, 'title': f'title {id}', 'images': None}

    def get_schedules(self, duration=6, hour=None):
        self.schedule_calls.append((duration, hour))
        return [
            {'channelId': CHANNEL_A, 'schedules': [_schedule(CHANNEL_A)]},
            {'channelId': CHANNEL_B, 'schedules': [_schedule(CHANNEL_B, seasonNumber=1)]},
        ]


def test_get_channels_covers_every_channel_id(monkeypatch):
    monkeypatch.setattr(drxml.tvapi, 'CHANNEL_IDS', [CHANNEL_A, CHANNEL_B])

    channels = drxml.get_channels(FakeApi())

    assert [(c.id, c.name) for c in channels] == [(CHANNEL_A, f'title {CHANNEL_A}'), (CHANNEL_B, f'title {CHANNEL_B}')]
    assert [c.logo for c in channels] == ['', '']


def test_get_channels_aliases_the_renamed_channel(monkeypatch):
    monkeypatch.setattr(drxml.tvapi, 'CHANNEL_IDS', ['ca6083dc-5c28-442a-b539-f5c0b3564a98'])

    channels = drxml.get_channels(FakeApi())

    assert channels[0].name == 'DRTV'
    assert channels[0].aliases == ('TVA Live',)


def test_get_programs_flattens_every_channel():
    api = FakeApi()

    programs = drxml.get_programs(api, duration=168, hour=0)

    assert [p.channel_id for p in programs] == [CHANNEL_A, CHANNEL_B]
    assert api.schedule_calls == [(168, 0)]


def test_standalone_settings_satisfy_the_api_constructor():
    # every setting tvapi.Api.__init__ reads must be present, or int() on the
    # empty default raises ValueError before any request is made
    for name in ['recache.cleanup', 'recache.expiration', 'recache.enabled', 'fetch.full_plot']:
        assert drxml.get_setting(name) != ''
    assert drxml.get_setting('recache.enabled') != 'true'


def test_script_runs_outside_kodi():
    """The script must not need the Kodi API: tests/ is not on its path."""
    result = subprocess.run(
        [sys.executable, str(DRXML_DIR / 'drxml.py'), '--help'],
        cwd=str(DRXML_DIR.parent), capture_output=True, text=True, timeout=120)

    assert result.returncode == 0, result.stderr
    assert 'XMLTV' in result.stdout


@pytest.mark.parametrize('value,expected', [
    ('2027-01-01T00:10:00Z', '20270101001000 +0000'),
    ('2027-01-01T00:10:00.500Z', '20270101001000 +0000'),
])
def test_epg_datetime_handles_fractional_seconds(value, expected):
    assert drxml.get_epg_datetime(value) == expected
