"""iCalendar (RFC 5545) export for deadlines, openings and reminders."""
from __future__ import annotations

import datetime as dt


def _esc(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    out, b = [], line.encode()
    while len(b) > 74:
        cut = 74
        while (b[cut] & 0xC0) == 0x80:  # don't split UTF-8 sequences
            cut -= 1
        out.append(b[:cut].decode())
        b = b" " + b[cut:]
    out.append(b.decode())
    return "\r\n".join(out)


def ics_for_events(events: list[dict]) -> str:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StartupConnect//Deadline Calendar//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:StartupConnect deadlines"]
    for e in events:
        d: dt.date = e["date"]
        lines += ["BEGIN:VEVENT", f"UID:{e['uid']}@startupconnect", f"DTSTAMP:{now}",
                  f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}",
                  f"DTEND;VALUE=DATE:{(d + dt.timedelta(days=1)).strftime('%Y%m%d')}",
                  f"SUMMARY:{_esc(e['title'])}",
                  f"DESCRIPTION:{_esc(e.get('description') or 'Apply only through the official portal.')}"]
        if e.get("url"):
            lines.append(f"URL:{e['url']}")
        if e.get("alarm_days"):
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(e['title'])}",
                      f"TRIGGER:-P{int(e['alarm_days'])}D", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(ln) for ln in lines) + "\r\n"
