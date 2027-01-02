# drxml — XMLTV guide for TVHeadend

`drxml.py` writes an XMLTV file with the next week of DR's live channels, for a
TVHeadend `tv_grab_*` xmltv grabber. It is not part of the Kodi addon: it lives
in this repo so it reuses `resources/lib/tvapi.py` (the same API client the
addon uses) and is covered by `tests/test_drxml.py`.

```bash
# 7 days, written atomically to the target file
python3 drxml/drxml.py /path/to/guide.xml
# the next 6 hours only, e.g. for a quick check
python3 drxml/drxml.py /tmp/guide.xml -H 6
```

Run it with `python3`; it is not committed as an executable file, and cron has
no way to guess the interpreter.

It needs `requests`, `requests-cache` and `python-dateutil`; the Kodi API is
not used, so any Python 3.8+ interpreter works (the addon's own 3.8 floor).

## Deployment (TVHeadend box)

The guide is read by the IPTV/xmltv grabber, so the script is called from cron
and TVHeadend's grabber cron picks the file up:

```cron
45 * * * * python3 /path/to/repo/drxml/drxml.py /path/to/tvheadend/config/guide.xml
```

TVHeadend matches an XMLTV channel to a service by `<display-name>`, and the
service names come from the m3u playlist. DR renamed one channel to `DRTV`
after the drtv-platform move while the playlist still says `TVA Live`, so both
display names are written and the EPG stays attached. Keep the names in the
playlist and in `DISPLAY_NAME_ALIASES` in `drxml.py` in step when DR renames
again.

When the channel ids change (as they did with the drtv-platform move), the
first grab only records the new grabber channels and maps them: TVHeadend
skips any programme whose grabber channel has no service mapped yet, and the
mapping is created after the parse. The programmes appear on the next grab, so
allow two grab cycles before investigating missing EPG.
