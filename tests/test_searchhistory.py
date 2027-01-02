# -*- coding: utf-8 -*-
"""Tests for the store behind the search folder's list of recent terms."""
import json

from resources.lib.searchhistory import SearchHistory


def _history(tmp_path, **kwargs):
    return SearchHistory(tmp_path / 'search_history.json', **kwargs)


def test_missing_file_reads_as_an_empty_history(tmp_path):
    assert _history(tmp_path).terms() == []


def test_corrupt_file_reads_as_an_empty_history(tmp_path):
    path = tmp_path / 'search_history.json'
    path.write_text('{not json', encoding='utf-8')

    assert SearchHistory(path).terms() == []


def test_json_that_is_not_a_list_reads_as_an_empty_history(tmp_path):
    path = tmp_path / 'search_history.json'
    path.write_text(json.dumps({'terms': ['bluey']}), encoding='utf-8')

    assert SearchHistory(path).terms() == []


def test_entries_that_are_not_terms_are_skipped(tmp_path):
    path = tmp_path / 'search_history.json'
    path.write_text(json.dumps(['bluey', None, {}, '', 'bagedyst']), encoding='utf-8')

    assert SearchHistory(path).terms() == ['bluey', 'bagedyst']


def test_the_newest_term_is_first(tmp_path):
    history = _history(tmp_path)
    history.add('bluey')
    history.add('bagedyst')

    assert history.terms() == ['bagedyst', 'bluey']


def test_adding_a_term_again_moves_it_to_the_front(tmp_path):
    history = _history(tmp_path)
    history.add('bluey')
    history.add('bagedyst')
    history.add('bluey')

    assert history.terms() == ['bluey', 'bagedyst']


def test_repeats_match_regardless_of_case_and_keep_the_new_spelling(tmp_path):
    history = _history(tmp_path)
    history.add('bluey')
    history.add('BLUEY')

    assert history.terms() == ['BLUEY']


def test_blank_terms_are_not_stored(tmp_path):
    history = _history(tmp_path)
    history.add('')
    history.add('   ')
    history.add(None)

    assert history.terms() == []


def test_terms_are_trimmed(tmp_path):
    history = _history(tmp_path)
    history.add('  bluey  ')

    assert history.terms() == ['bluey']


def test_the_history_is_capped(tmp_path):
    history = _history(tmp_path, limit=3)
    for term in ['a', 'b', 'c', 'd']:
        history.add(term)

    assert history.terms() == ['d', 'c', 'b']


def test_remove_drops_only_that_term(tmp_path):
    history = _history(tmp_path)
    for term in ['bluey', 'bagedyst']:
        history.add(term)

    history.remove('BLUEY')

    assert history.terms() == ['bagedyst']


def test_remove_of_an_unknown_term_changes_nothing(tmp_path):
    history = _history(tmp_path)
    history.add('bluey')

    history.remove('bagedyst')

    assert history.terms() == ['bluey']


def test_clear_leaves_an_empty_file(tmp_path):
    history = _history(tmp_path)
    history.add('bluey')

    history.clear()

    assert history.terms() == []
    assert json.loads(history.path.read_text(encoding='utf-8')) == []


def test_terms_persist_between_instances(tmp_path):
    _history(tmp_path).add('bluey')

    assert _history(tmp_path).terms() == ['bluey']


def test_terms_are_written_as_readable_utf8(tmp_path):
    history = _history(tmp_path)
    history.add('Børn & venner')

    assert 'Børn & venner' in history.path.read_text(encoding='utf-8')
