"""Unit tests for pure functions in resources/lib/kodiutils.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'resources' / 'lib'))

import kodiutils


def test_stub_log_levels_match_kodi():
    """The stub must carry Kodi 19+ values (xbmc/commons/ilog.h).

    The stub used to hold the pre-v19 numbers, where LOGWARNING was 3 and
    LOGERROR 4, so a hardcoded level looked correct in tests while Kodi
    actually logged it as an error. Kodi removed LOGNOTICE and LOGSEVERE in
    v19 and renumbered everything above LOGINFO.
    """
    import xbmc

    assert (xbmc.LOGDEBUG, xbmc.LOGINFO, xbmc.LOGWARNING) == (0, 1, 2)
    assert (xbmc.LOGERROR, xbmc.LOGFATAL, xbmc.LOGNONE) == (3, 4, 5)
    assert not hasattr(xbmc, 'LOGNOTICE')
    assert not hasattr(xbmc, 'LOGSEVERE')


def test_version_simple():
    assert kodiutils.version('6.2.0') == [6, 2, 0]


def test_version_with_dash_suffix():
    # callers pre-strip '+build' suffixes (addon.py), version() handles '-'
    assert kodiutils.version('6.2.0-matrix') == [6, 2, 0]


def test_version_single_component():
    assert kodiutils.version('20') == [20]
