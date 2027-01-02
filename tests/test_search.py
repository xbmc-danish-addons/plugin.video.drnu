# -*- coding: utf-8 -*-
"""Tests for the search folder and its routes.

`show=search` used to open the keyboard straight away. It is now a folder with
"New search" on top and the recent terms below, which is what the plugin
folder tests here exercise; the keyboard itself is still the way in for a new
term.
"""
from resources.lib import addon as addon_module
from resources.lib.kodiutils import tr

PLUGIN_URL = 'plugin://plugin.video.drnu/'

SEARCH_KEYS = ['series', 'playable', 'competitions', 'confederations', 'events',
               'movies', 'newshighlights', 'persons', 'teams', 'tv']


def search_response(**sizes):
    """A /v2/search answer with the given size per result group."""
    return {key: {'size': sizes.get(key, 0)} for key in SEARCH_KEYS}


def listed_items(handle):
    """The items a route added, as {label, url, contextmenu} dicts."""
    added = handle._plugin_handle.copy()
    handle._plugin_handle = {}
    return [{'label': item.label,
             'url': item.url.replace(PLUGIN_URL, ''),
             'contextmenu': [list(entry) for entry in item.context_menu]}
            for item in added.values()]


def test_search_folder_offers_a_new_search_first(handle):
    handle.route('?show=search')

    items = listed_items(handle)

    assert items[0]['label'] == tr(30920)
    assert items[0]['url'] == '?show=searchnew'


def test_search_folder_lists_recent_terms_newest_first(handle):
    handle.search_history.add('bluey')
    handle.search_history.add('bagedyst')

    handle.route('?show=search')

    items = listed_items(handle)
    assert [item['label'] for item in items] == [tr(30920), 'bagedyst', 'bluey']
    assert items[1]['url'] == '?show=searchterm&term=bagedyst'


def test_a_term_can_be_removed_or_the_list_cleared(handle):
    handle.search_history.add('børn & venner')

    handle.route('?show=search')

    menu = dict((label, url) for label, url in listed_items(handle)[1]['contextmenu'])
    assert menu[tr(30921)] == f'RunPlugin({PLUGIN_URL}?delsearchterm=b%C3%B8rn%20%26%20venner)'
    assert menu[tr(30922)] == f'RunPlugin({PLUGIN_URL}?clearsearchhistory=1)'


def test_new_search_records_the_term_and_lists_what_it_found(handle, monkeypatch):
    searched = []
    monkeypatch.setattr(handle.api, 'search',
                        lambda term: searched.append(term) or search_response(series=3))

    handle.route('?show=searchnew')

    assert searched == ['test']  # the stub keyboard confirms 'test'
    assert [item['label'] for item in listed_items(handle)] == [f'Series (3 {tr(30913)})']
    assert handle.search_history.terms() == ['test']


def test_cancelling_the_keyboard_records_nothing(handle, monkeypatch):
    searched = []
    monkeypatch.setattr(addon_module, 'get_keyboard_input', lambda *args, **kwargs: None)
    monkeypatch.setattr(handle.api, 'search', lambda term: searched.append(term) or search_response())

    handle.route('?show=searchnew')

    assert listed_items(handle) == []
    assert searched == []
    assert handle.search_history.terms() == []


def test_picking_a_term_searches_for_it_and_moves_it_to_the_front(handle, monkeypatch):
    handle.search_history.add('bluey')
    handle.search_history.add('bagedyst')
    searched = []
    monkeypatch.setattr(handle.api, 'search',
                        lambda term: searched.append(term) or search_response(movies=2))

    handle.route('?show=searchterm&term=bluey')

    assert searched == ['bluey']
    assert [item['label'] for item in listed_items(handle)] == [f'Movies (2 {tr(30913)})']
    assert handle.search_history.terms() == ['bluey', 'bagedyst']


def test_a_term_with_spaces_and_ampersands_survives_the_folder_url(handle, monkeypatch):
    handle.search_history.add('børn & venner')
    handle.route('?show=search')
    url = listed_items(handle)[1]['url']

    searched = []
    monkeypatch.setattr(handle.api, 'search', lambda term: searched.append(term) or search_response())
    handle.route(url)

    assert searched == ['børn & venner']


def test_a_search_without_results_is_still_remembered(handle, monkeypatch):
    monkeypatch.setattr(handle.api, 'search', lambda term: search_response())

    handle.route('?show=searchnew')

    assert listed_items(handle) == []
    assert handle.search_history.terms() == ['test']
    assert not handle.search_path.exists()


def test_remove_route_drops_the_term_and_refreshes_the_folder(handle, monkeypatch):
    handle.search_history.add('bluey')
    handle.search_history.add('bagedyst')
    refreshed = []
    monkeypatch.setattr(handle, 'refresh_ui', lambda params='': refreshed.append(params))

    handle.route('?delsearchterm=bluey')

    assert handle.search_history.terms() == ['bagedyst']
    assert refreshed == ['?show=search']


def test_clear_route_empties_the_history_and_refreshes_the_folder(handle, monkeypatch):
    handle.search_history.add('bluey')
    refreshed = []
    monkeypatch.setattr(handle, 'refresh_ui', lambda params='': refreshed.append(params))

    handle.route('?clearsearchhistory=1')

    assert handle.search_history.terms() == []
    assert refreshed == ['?show=search']
