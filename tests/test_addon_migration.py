"""Tests for the pre-7.1 recache migration in resources/lib/addon.py."""
from resources.lib import addon


def _settings_store(initial):
    store = dict(initial)

    def fake_set(key, value):
        store[key] = value

    return store, fake_set


def test_migrate_pre_7_1_enforces_defaults_and_clears_old_keys(monkeypatch):
    store, fake_set = _settings_store({
        'recache.cronjob': 'true',
        'recache.cronexpression': '0 4 * * *',
    })
    removed = []
    monkeypatch.setattr(addon, 'get_setting', store.get)
    monkeypatch.setattr(addon, 'set_setting', fake_set)
    monkeypatch.setattr(addon, 'remove_cronjob', lambda: removed.append(1))

    addon.migrate_pre_7_1()

    assert store['recache.time'] == '03:00'
    assert store['recache.service'] == 'true'
    assert store['recache.service.idle'] == 'true'
    assert store['recache.cronjob'] == ''
    assert store['recache.cronexpression'] == ''
    assert removed == [1]


def test_migrate_pre_7_1_removes_cronjob_even_without_settings(monkeypatch):
    store, fake_set = _settings_store({})
    removed = []
    monkeypatch.setattr(addon, 'get_setting', store.get)
    monkeypatch.setattr(addon, 'set_setting', fake_set)
    monkeypatch.setattr(addon, 'remove_cronjob', lambda: removed.append(1))

    addon.migrate_pre_7_1()

    assert removed == [1]
    assert store['recache.time'] == '03:00'


def _run_version_fixes(monkeypatch, first_run, settings_version, settings_V, addon_V):
    calls = []
    monkeypatch.setattr(addon, 'migrate_pre_7_1', lambda: calls.append(1))
    monkeypatch.setattr(addon, 'set_setting', lambda *a: None)

    class Fake:
        def _version_check(self, record=True):
            return first_run, settings_version, settings_V, addon_V

    Fake._version_change_fixes = addon.DrDkTvAddon._version_change_fixes
    Fake()._version_change_fixes()
    return calls


def test_version_fixes_migrates_from_pre_7_1(monkeypatch):
    calls = _run_version_fixes(
        monkeypatch, True, '7.0.0', addon.version('7.0.0'), addon.version('7.1.0'))
    assert calls == [1]


def test_version_fixes_migrates_when_jumping_past_7_1(monkeypatch):
    calls = _run_version_fixes(
        monkeypatch, True, '7.0.0', addon.version('7.0.0'), addon.version('7.2.0'))
    assert calls == [1]


def test_version_fixes_skips_when_already_on_7_1(monkeypatch):
    calls = _run_version_fixes(
        monkeypatch, True, '7.1.0', addon.version('7.1.0'), addon.version('7.1.1'))
    assert calls == []


def test_version_fixes_skips_without_version_change(monkeypatch):
    calls = _run_version_fixes(
        monkeypatch, False, '7.0.0', addon.version('7.0.0'), addon.version('7.1.0'))
    assert calls == []


def test_migrate_pre_7_3_removes_token_and_request_cache(tmp_path):
    for name in ('token.p', 'requests.cache.sqlite', 'requests.cache.sqlite-wal', 'search6.pickle'):
        (tmp_path / name).write_text('x')

    addon.migrate_pre_7_3(tmp_path)

    assert sorted(p.name for p in tmp_path.iterdir()) == ['search6.pickle']


def test_migrate_pre_7_3_tolerates_missing_files(tmp_path):
    addon.migrate_pre_7_3(tmp_path)


def test_migrate_pre_7_3_reports_incomplete_when_a_file_is_locked(tmp_path, monkeypatch):
    """The service shares the profile dir and opens the cache db at startup, so
    on Windows the delete can raise PermissionError. That must not escape: the
    addon has to open, and the caller needs to know the purge did not finish."""
    for name in ('token.p', 'requests.cache.sqlite'):
        (tmp_path / name).write_text('x')

    real_unlink = type(tmp_path).unlink

    def unlink(self, missing_ok=False):
        if self.name == 'requests.cache.sqlite':
            raise PermissionError(13, 'The process cannot access the file', str(self))
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(type(tmp_path), 'unlink', unlink)

    assert addon.migrate_pre_7_3(tmp_path) is False
    # what could be removed was, and the locked file is left alone
    assert sorted(p.name for p in tmp_path.iterdir()) == ['requests.cache.sqlite']


def test_migrate_pre_7_3_reports_complete_when_everything_is_removed(tmp_path):
    (tmp_path / 'token.p').write_text('x')
    assert addon.migrate_pre_7_3(tmp_path) is True


def _purge(monkeypatch, cache_path, settings_version, addon_version_str):
    monkeypatch.setattr(addon, 'get_setting', lambda key: settings_version if key == 'version' else '')
    monkeypatch.setattr(addon, 'get_addon_info', lambda key: addon_version_str)

    class Fake:
        pass

    Fake._purge_pre_7_3_state = addon.DrDkTvAddon._purge_pre_7_3_state
    fake = Fake()
    fake.cache_path = cache_path
    return fake._purge_pre_7_3_state()


def test_purge_runs_only_on_the_upgrade_to_7_3(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(addon, 'migrate_pre_7_3', lambda p: ran.append(p) or True)

    _purge(monkeypatch, tmp_path, '7.2.1', '7.3.0')
    assert ran == [tmp_path]

    # already on 7.3: nothing to do on a later start
    assert _purge(monkeypatch, tmp_path, '7.3.0', '7.3.0') is True
    assert ran == [tmp_path]


def test_version_is_not_recorded_when_the_purge_is_incomplete(monkeypatch):
    """If the purge is deferred, the settings version must stay put so the next
    start retries it; otherwise the old cache is kept forever."""
    recorded = []
    monkeypatch.setattr(addon, 'set_setting', lambda k, v: recorded.append((k, v)))
    monkeypatch.setattr(addon, 'get_setting', lambda key: '7.2.1')
    monkeypatch.setattr(addon, 'get_addon_info', lambda key: '7.3.0')

    class Fake:
        pass

    Fake._version_check = addon.DrDkTvAddon._version_check
    Fake._version_change_fixes = addon.DrDkTvAddon._version_change_fixes
    fake = Fake()

    fake._version_change_fixes(record_version=False)
    assert recorded == []

    fake._version_change_fixes(record_version=True)
    assert recorded == [('version', '7.3.0')]
