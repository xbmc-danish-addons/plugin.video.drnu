"""Tests for showLiveTV's item metadata.

Live channels used to be tagged through ListItem.setInfo('video', ...), which
logs a deprecation warning on every call in Kodi 20+. The InfoTagVideo setters
carry the same two fields without the warning.
"""
from resources.lib import addon as addon_module


class FakeApi:
    def getLiveTV(self):
        return [{
            'title': 'DR1',
            'images': {'logo': 'http://example.invalid/dr1.png'},
            'schedule_str': 'Now: Deadline',
            'channel_id': 'dr1',
        }]

    def get_channel_url(self, channel, with_subtitles):
        return 'plugin://plugin.video.drnu/?playVideo=dr1'


def _make(monkeypatch):
    monkeypatch.setattr(addon_module, 'bool_setting', lambda name: False)
    handle = addon_module.DrDkTvAddon.__new__(addon_module.DrDkTvAddon)
    handle.api = FakeApi()
    handle.menuItems = []
    handle._plugin_handle = {}
    return handle


def test_showlivetv_sets_info_through_the_info_tag(monkeypatch):
    handle = _make(monkeypatch)
    handle.showLiveTV()

    # the plugin handle maps url -> ListItem
    assert len(handle._plugin_handle) == 1
    listitem = next(iter(handle._plugin_handle.values()))
    tag = listitem.getVideoInfoTag()
    assert tag.getTitle() == 'DR1'
    assert tag.getPlot() == 'Now: Deadline'
    assert listitem.properties['IsPlayable'] == 'true'


def test_showlivetv_does_not_call_the_deprecated_setinfo(monkeypatch):
    handle = _make(monkeypatch)
    handle.showLiveTV()

    listitem = next(iter(handle._plugin_handle.values()))
    # the stub records setInfo() in info_type; nothing may have called it
    assert listitem.info_type is None
