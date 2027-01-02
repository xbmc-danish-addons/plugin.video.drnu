# Copyright: (c) 2019, Dag Wieers (@dagwieers) <dag@wieers.com>
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)
"""This file implements the Kodi xbmc module, either using stubs or alternative functionality"""

# pylint: disable=invalid-name,no-self-use,too-many-branches,unused-argument


import json
import os
import time
import weakref

from xbmcextra import ADDON_ID, global_settings, import_language

LOGLEVELS = ['Debug', 'Info', 'Warning', 'Error', 'Fatal', 'None']
# Kodi 19+ values (xbmc/commons/ilog.h). LOGNOTICE/LOGSEVERE were removed in
# v19, which renumbered the levels above them; the old stub carried the
# pre-v19 numbers, which made a wrong LOGWARNING look right in tests.
LOGDEBUG = 0
LOGINFO = 1
LOGWARNING = 2
LOGERROR = 3
LOGFATAL = 4
LOGNONE = 5

INFO_LABELS = {
    'Container.FolderPath': 'plugin://' + ADDON_ID + '/',
    'System.BuildVersion': '18.2',
}

REGIONS = {
    'datelong': '%A, %e %B %Y',
    'dateshort': '%Y-%m-%d',
}

settings = global_settings()
LANGUAGE = import_language(language=settings.get('locale.language'))


class Keyboard:  # pylint: disable=useless-object-inheritance
    """A stub implementation of the xbmc Keyboard class"""

    def __init__(self, line='', heading='', hidden=False):
        """A stub constructor for the xbmc Keyboard class"""

    def doModal(self, autoclose=0):
        """A stub implementation for the xbmc Keyboard class doModal() method"""

    def isConfirmed(self):
        """A stub implementation for the xbmc Keyboard class isConfirmed() method"""
        return True

    def getText(self):
        """A stub implementation for the xbmc Keyboard class getText() method"""
        return 'test'


class Monitor:  # pylint: disable=useless-object-inheritance
    """A stub implementation of the xbmc Monitor class"""
    _instances = set()

    def __init__(self, line='', heading=''):
        """A stub constructor for the xbmc Monitor class"""
        self.iteration = 0
        self._instances.add(weakref.ref(self))

    def abortRequested(self):
        """A stub implementation for the xbmc Keyboard class abortRequested() method"""
        self.iteration += 1
        print('Iteration: %s' % self.iteration)
        return self.iteration % 5 == 0

    def waitForAbort(self, timeout=None):
        """A stub implementation for the xbmc Monitor class waitForAbort() method"""
        try:
            time.sleep(timeout)
        except KeyboardInterrupt:
            return True
        except Exception:  # pylint: disable=broad-except
            return True
        return False

    @classmethod
    def getinstances(cls):
        """Return the instances for this class"""
        dead = set()
        for ref in cls._instances:
            obj = ref()
            if obj is not None:
                yield obj
            else:
                dead.add(ref)
        cls._instances -= dead


class Player:  # pylint: disable=useless-object-inheritance
    """A stub implementation of the xbmc Player class"""
    def __init__(self):
        """A stub constructor for the xbmc Player class"""
        self._count = 0

    def play(self, item='', listitem=None, windowed=False, startpos=-1):
        """A stub implementation for the xbmc Player class play() method"""
        return

    def stop(self):
        """A stub implementation for the xbmc Player class stop() method"""
        return

    def getPlayingFile(self):
        """A stub implementation for the xbmc Player class getPlayingFile() method"""
        return '/foo/bar'

    def isPlaying(self):
        """A stub implementation for the xbmc Player class isPlaying() method"""
        # Return True four times out of five
        self._count += 1
        return bool(self._count % 5 != 0)

    def seekTime(self, seekTime):
        """A stub implementation for the xbmc Player class seekTime() method"""
        return

    def showSubtitles(self, bVisible):
        """A stub implementation for the xbmc Player class showSubtitles() method"""
        return

    def getTotalTime(self):
        """A stub implementation for the xbmc Player class getTotalTime() method"""
        return 0

    def getTime(self):
        """A stub implementation for the xbmc Player class getTime() method"""
        return 0

    def getVideoInfoTag(self):
        """A stub implementation for the xbmc Player class getVideoInfoTag() method"""
        return VideoInfoTag()

    def setSubtitles(self, subtitleFile):
        """A stub implementation for the xbmc Player class setSubtitles() method"""
        # The real API takes a single file path, not a list
        assert isinstance(subtitleFile, str), 'Player.setSubtitles() takes a single path str, got: %r' % (subtitleFile,)
        self.subtitle_file = subtitleFile
        return

    def setSubtitleStream(self, url):
        """A stub implementation for the xbmc Player class setSubtitleStream() method"""
        self.subtitle_url = url
        return


class PlayList:  # pylint: disable=useless-object-inheritance
    """A stub implementation of the xbmc PlayList class"""

    def __init__(self, playList):
        """A stub constructor for the xbmc PlayList class"""

    def getposition(self):
        """A stub implementation for the xbmc PlayList class getposition() method"""
        return 0

    def add(self, url, listitem=None, index=-1):
        """A stub implementation for the xbmc PlayList class add() method"""

    def size(self):
        """A stub implementation for the xbmc PlayList class size() method"""


class VideoInfoTag:  # pylint: disable=useless-object-inheritance
    """A stub implementation of the xbmc VideoInfoTag class"""

    def __init__(self):
        """A stub constructor for the xbmc VideoInfoTag class"""
        self.resume = None

    def getSeason(self):
        """A stub implementation for the xbmc VideoInfoTag class getSeason() method"""
        return 0

    def getEpisode(self):
        """A stub implementation for the xbmc VideoInfoTag class getEpisode() method"""
        return 0

    def getTVShowTitle(self):
        """A stub implementation for the xbmc VideoInfoTag class getTVShowTitle() method"""
        return ''

    def getPlayCount(self):
        """A stub implementation for the xbmc VideoInfoTag class getPlayCount() method"""
        return 0

    def getRating(self):
        """A stub implementation for the xbmc VideoInfoTag class getRating() method"""
        return 0

    def getResumeTime(self):
        return self.resume

    def getTitle(self):
        return self.title

    def getPlot(self):
        return self.plot

    def setPlot(self, s):
        assert isinstance(s, str)
        self.plot = s

    def setPlotOutline(self, s):
        assert isinstance(s, str)
        self.plotoutline = s

    def setTitle(self, s):
        assert isinstance(s, str)
        self.title = s

    def setFirstAired(self, s):
        assert isinstance(s, str)
        self.aired = s

    def setYear(self, s):
        assert isinstance(s, int)
        self.year = s

    def setSeason(self, s):
        assert isinstance(s, int)
        self.season = s

    def setEpisode(self, s):
        assert isinstance(s, int)
        self.episode = s

    def setMediaType(self, s):
        assert isinstance(s, str)
        self.mediatype = s

    def setResumePoint(self, s):
        assert isinstance(s, float)
        self.resume = s


def executebuiltin(string, wait=False):  # pylint: disable=unused-argument
    """A stub implementation of the xbmc executebuiltin() function"""
    assert isinstance(string, str)
    assert isinstance(wait, bool)


def executeJSONRPC(jsonrpccommand):
    """A reimplementation of the xbmc executeJSONRPC() function"""
    assert isinstance(jsonrpccommand, str)
    command = json.loads(jsonrpccommand)

    # Handle a list of commands sequentially
    if isinstance(command, list):
        ret = []
        for action in command:
            ret.append(executeJSONRPC(json.dumps(action)))
        return json.dumps(ret)

    ret = dict(id=command.get('id'), jsonrpc='2.0', result='OK')
    if command.get('method').startswith('Input') or command.get('method') == 'Player.Open':
        pass
    elif command.get('method') == 'Settings.GetSettingValue':
        key = command.get('params').get('setting')
        ret.update(result=dict(value=settings.get(key)))
    elif command.get('method') == 'Addons.GetAddonDetails':
        if command.get('params', {}).get('addonid') == 'script.module.inputstreamhelper':
            ret.update(result=dict(addon=dict(enabled='true', version='0.3.5')))
        else:
            ret.update(result=dict(addon=dict(enabled='true', version='1.2.3')))
    elif command.get('method') == 'Textures.GetTextures':
        ret.update(result=dict(textures=[dict(cachedurl="", imagehash="", lasthashcheck="", textureid=4837, url="")]))
    elif command.get('method') == 'Textures.RemoveTexture':
        pass
    elif command.get('method') == 'JSONRPC.NotifyAll':
        # Send a notification to all instances of subclasses
        for sub in Monitor.__subclasses__():
            for obj in sub.getinstances():
                obj.onNotification(
                    sender=command.get('params').get('sender'),
                    method=command.get('params').get('message'),
                    data=json.dumps(command.get('params').get('data')),
                )
    else:
        log("executeJSONRPC does not implement method '{method}'".format(**command), LOGERROR)
        return json.dumps(dict(error=dict(code=-1, message='Not implemented'), id=command.get('id'), jsonrpc='2.0'))
    return json.dumps(ret)


def getCondVisibility(string):
    """A reimplementation of the xbmc getCondVisibility() function"""
    assert isinstance(string, str)
    if string == 'system.platform.android':
        return False
    if string.startswith('System.HasAddon'):
        return True
    return True


def getGlobalIdleTime():
    """A reimplementation of the xbmc getGlobalIdleTime() function

    Returns 0 (user active now); tests monkeypatch this for idle scenarios.
    """
    return 0


def getInfoLabel(key):
    """A reimplementation of the xbmc getInfoLabel() function"""
    assert isinstance(key, str)
    return INFO_LABELS.get(key)


def getLocalizedString(msgctxt):
    """A reimplementation of the xbmc getLocalizedString() function"""
    assert isinstance(msgctxt, int)
    return str(msgctxt)
    # for entry in LANGUAGE:
    #     if entry.msgctxt == '#%s' % msgctxt:
    #         return entry.msgstr or entry.msgid
    # if int(msgctxt) >= 30000:
    #     log('Unable to translate #{msgctxt}'.format(msgctxt=msgctxt), LOGERROR)
    # return '<Untranslated>'


def getRegion(key):
    """A reimplementation of the xbmc getRegion() function"""
    assert isinstance(key, str)
    return REGIONS.get(key)


def log(msg, level=0):
    """A reimplementation of the xbmc log() function"""
    assert isinstance(msg, str)
    assert isinstance(level, int)
    color1 = '\033[32;1m'
    color2 = '\033[32;0m'
    name = LOGLEVELS[level]
    if level >= LOGFATAL:
        color1 = '\033[31;1m'
        if level == LOGFATAL:
            raise Exception(msg)
    elif level >= LOGWARNING:
        color1 = '\033[31;1m'
    elif level == LOGINFO:
        color1 = '\033[33;1m'
    elif level == LOGDEBUG:
        color2 = '\033[30;1m'
    print(f'{color1}{name}: {color2}{str(msg)}\033[39;0m')


def sleep(timemillis):
    """A reimplementation of the xbmc sleep() function"""
    assert isinstance(timemillis, int)
    time.sleep(timemillis / 1000)


def translatePath(path):
    """A stub implementation of the xbmc translatePath() function"""
    assert isinstance(path, str)
    if path.startswith('special://home'):
        return path.replace('special://home', os.path.join(os.getcwd(), 'tests/'))
    if path.startswith('special://masterprofile'):
        return path.replace('special://masterprofile', os.path.join(os.getcwd(), 'tests/userdata/'))
    if path.startswith('special://profile'):
        return path.replace('special://profile', os.path.join(os.getcwd(), 'tests/userdata/'))
    if path.startswith('special://userdata'):
        return path.replace('special://userdata', os.path.join(os.getcwd(), 'tests/userdata/'))
    return path
