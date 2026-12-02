"""Integration tests for Routing functionality.

Golden JSON files under tests/userdata/menudata/ are compared against menu
output. Regenerate with: pytest --update-golden tests/test_routing.py
"""
import json
import urllib.parse as urlparse


from resources.lib import addon
from resources.lib.kodiutils import get_addon, tr

plugin_url = 'plugin://plugin.video.drnu/'

# module-level flags kept for the --update-golden / --record-fixtures options
# (see conftest.py)
UPDATE_TESTS = False
RECORD_FIXTURES = False


def get_items(handle):
    new_items = handle._plugin_handle.copy()
    handle._plugin_handle = {}
    return new_items


def iteminfo(item):
    url = item.url.replace(plugin_url, '')
    return {
            'label': item.label,
            'url': url,
            'params': dict(urlparse.parse_qsl(url[1:])),
            'info': vars(item.infotag),
            'properties': item.properties,
            'contextmenu': [list(c) for c in item.context_menu]
        }


def item_from_label(items, label):
    for item in items:
        if item['label'] == label:
            return item
    return {}


def assert_golden(menudata_dir, name, items, update):
    """Compare items against golden JSON; optionally rewrite the golden file."""
    golden = menudata_dir / name
    if update:
        golden.write_text(json.dumps(items, indent=2, ensure_ascii=False))
    assert json.loads(golden.read_text()) == items


def main_menu_items(handle):
    handle.showMainMenu('drtv')
    return [iteminfo(item) for item in get_items(handle).values()]


def test_mainmenu(handle, menudata_dir):
    assert_golden(menudata_dir, 'main_menu.json', main_menu_items(handle), UPDATE_TESTS)


def test_daglige_forslag(handle, menudata_dir):
    main_menu = main_menu_items(handle)
    assert main_menu[2]['label'] == 'Daglige forslag'
    handle.route(main_menu[2]['url'])
    menu = [iteminfo(item) for item in get_items(handle).values()]
    assert_golden(menudata_dir, 'daglige_forslag.json', menu, UPDATE_TESTS)


def test_storste_programmer(handle, menudata_dir):
    """The second editorial row of the front page lists items.

    DR reshuffles these rows regularly (this one used to be called "De
    største programmer lige nu"), so the test follows whatever row sits at
    that position and the golden file records what it contained.
    """
    main_menu = main_menu_items(handle)
    row = main_menu[3]
    assert row['label'] and row['params'].get('listVideos', '').startswith('/liste/')
    handle.route(row['url'])
    menu = [iteminfo(item) for item in get_items(handle).values()]
    assert menu, f'{row["label"]} listed nothing'
    assert_golden(menudata_dir, 'største_programmer.json', menu, UPDATE_TESTS)


def test_ramasjang(handle):
    handle.route('?area=ramasjang')
    a_aa = [iteminfo(item) for item in get_items(handle).values()]
    bluey = item_from_label(a_aa, 'Bluey')
    assert bluey, 'Bluey not found in ramasjang A-Å list'

    # the point is that both season settings land on the same episode list,
    # not the exact count: DR adds episodes to Bluey over time
    get_addon().settings['disable.kids.seasons'] = 'true'
    handle.route(bluey['url'])
    with_seasons_disabled = [iteminfo(item) for item in get_items(handle).values()]
    assert with_seasons_disabled

    get_addon().settings['disable.kids.seasons'] = 'false'
    handle.route(bluey['url'])
    episodes = [iteminfo(item) for item in get_items(handle).values()]
    assert len(episodes) == len(with_seasons_disabled)

    get_addon().settings['disable.kids.menu'] = 'false'
    handle.route('?area=ramasjang')
    home_items = [iteminfo(item) for item in get_items(handle).values()]
    from_home = item_from_label(home_items, 'Skab med Ramasjang')
    assert from_home, 'Skab med Ramasjang not found in ramasjang home menu'
    handle.route(from_home['url'])
    episodes = [iteminfo(item) for item in get_items(handle).values()]
    assert episodes


def test_gensyn(handle):
    handle.route('?area=gensyn')
    items = [iteminfo(item) for item in get_items(handle).values()]

    # Årtier
    aartier = item_from_label(items, 'Årtier')
    assert aartier, 'Årtier not found in gensyn menu'
    handle.route(aartier['url'])
    items2 = [iteminfo(item) for item in get_items(handle).values()]

    # 1990'erne
    halvfems = item_from_label(items2, "1990'erne")
    assert halvfems, "1990'erne not found in Årtier menu"
    handle.route(halvfems['url'])
    episodes = [iteminfo(item) for item in get_items(handle).values()]
    assert item_from_label(episodes, 'Casper & Mandrilaftalen 1'), \
        'Casper & Mandrilaftalen 1 not found in 1990-episode list'


def test_a_aa(handle, menudata_dir):
    main_menu_js = json.loads((menudata_dir / 'main_menu.json').read_text())

    # A - AA
    handle.route(main_menu_js[1]['url'])
    a_aa = [iteminfo(item) for item in get_items(handle).values()]
    assert len(a_aa) > 27
    assert a_aa[0]['label'] == 'A'

    handle.route(a_aa[0]['url'])
    a = [iteminfo(item) for item in get_items(handle).values()]
    assert len(a) > 100
    # every title in the A list starts with A; which one comes first depends
    # on DR's ordering, so do not pin a specific programme
    assert all(item['label'].upper().startswith('A') for item in a)


def test_search(handle):
    handle.search()
    res = [iteminfo(item) for item in get_items(handle).values()]
    assert res, 'search added no category items'
    first = res[0]['label']
    # the count is followed by tr(30913) ('found'); the stub returns the id
    assert first.startswith('Series (') and first.endswith(f' {tr(30913)})'), first

    handle.route(res[0]['url'])
    listed = [iteminfo(item) for item in get_items(handle).values()]
    # the category label reports the hit count; the listing must match it
    assert len(listed) == int(first.split('(')[1].split(' ')[0])


def test_search_zero_results_ends_directory(handle, monkeypatch):
    """Zero hits must still end the directory, or Kodi spins forever."""
    empty = {key: {'size': 0, 'items': []} for key in [
        'series', 'playable', 'competitions', 'confederations', 'events',
        'movies', 'newshighlights', 'persons', 'teams', 'tv']}
    monkeypatch.setattr(handle.api, 'search', lambda term: empty)
    handle.search()
    items = get_items(handle)
    assert items == {}  # no category items added

    import xbmcplugin
    ended = []
    monkeypatch.setattr(xbmcplugin, 'endOfDirectory', lambda h, **kw: ended.append(h))
    handle.search()
    assert ended  # endOfDirectory was called despite zero results


def test_route_dispatch(handle):
    """route() dispatch table: query string -> first label of the menu shown.

    The item count is not pinned: DR adds and removes front page rows, so
    only the shape of the menu (Live TV first, then A-Å, then the rows) is
    stable.
    """
    expected = {
        '?show=areaselector': '30001',  # dialog stub selects DR TV -> main menu
        '?area=drtv': '30001',
    }
    for query, first_label in expected.items():
        handle.route(query)
        items = [iteminfo(item) for item in get_items(handle).values()]
        assert items[0]['label'] == first_label, query
        assert items[1]['label'] == 'Programmer A-Å', query

    # gensyn is not a main menu: its front page is a set of ListEntry rows,
    # which become folders addressed by list id
    handle.route('?area=gensyn')
    items = [iteminfo(item) for item in get_items(handle).values()]
    assert items
    assert all(item['params'].get('listVideos', '').startswith('ID_') for item in items)

    # kids area with default settings (disable.kids.menu=true) unfolds the A-Å lists
    handle.route('?area=ramasjang')
    items = [iteminfo(item) for item in get_items(handle).values()]
    assert len(items) > 200
    assert item_from_label(items, 'Bluey'), 'Bluey missing from ramasjang A-Å'
