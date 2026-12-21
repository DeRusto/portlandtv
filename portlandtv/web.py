"""Web app: one server-rendered page that edits the YAML through Config.

Buttons post the whole form with an `action`. Every action except `save` and
`replace` (Distribute's confirm) only re-renders the edited draft; those two
validate and write the YAML.
"""
import os
from datetime import datetime, timedelta
from urllib.parse import urlparse

from flask import Flask, Request, redirect, render_template, request
from markupsafe import escape

from portlandtv import config, distributor, draft, form, library, review

# Show List colours, by entry position; off-list rules are grey
PALETTE = ("#cfe3ff", "#d6f5d6", "#ffe1c4", "#ecd9ff", "#ffd6e0", "#d4f1f4", "#fff3b0", "#e2e2ff")
OFF_LIST = "#e6e6e6"


def _hm(seconds):
    sign = "−" if seconds < 0 else ""
    seconds = abs(int(seconds))
    return f"{sign}{seconds // 3600}h{seconds % 3600 // 60:02}"


class _Request(Request):
    # the page posts every grid cell; Werkzeug's default 1000 fields refuses a big schedule (413)
    max_form_parts = 100_000


def create_app(service):
    app = Flask(__name__)
    app.request_class = _Request
    # no login (spec): bound a post's whole body too, far above the biggest schedule's form
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

    def problems(missing_libs, schedule):
        out = list(schedule)
        if service.error:
            out.append(f"Generation error: {service.error} (retrying)")
        if service.push_error:
            out.append(f"ffplayout push problem: {service.push_error} (retrying)")
        out += [f"Library missing: {p}" for p in missing_libs]
        if service.measurer.left:
            out.append(f"Measuring video lengths: {service.measurer.left} files left."
                       " Block lengths are partial until it finishes; reload to update.")
        out += [f"Unplayable: {p}" for p in service.unplayable]
        # today's and a generated tomorrow's dropped/flagged Slots and filler
        for date in [service.today, service.today + timedelta(days=1)] if service.today else []:
            record = service.records.get(date)
            if record:
                out += [f"{date}: {p}" for p in record.problems]
                out += [f"Filler never fits: {p}" for p in record.never_fits]
        return out

    def stream_url():
        """ffplayout's HLS stream on the host this page was opened on (install.sh's port)."""
        host = urlparse(request.host_url).hostname
        return f"http://{f'[{host}]' if ':' in host else host}:8787/public/1/live/stream.m3u8"

    def scan(raw):
        """-> (prober, Catalogue) of the draft's Libraries."""
        service.measurer.want(raw["libraries"])
        # lengths measured so far only: a page load never waits on ffprobe
        prober = library.CachedProber(service.prober, service.paths.durations, measure=False)
        return prober, library.catalogue(raw["libraries"], prober)

    def reviewed(raw):
        """-> (the draft's Catalogue, its Review)."""
        prober, found = scan(raw)
        state = service.records.state()
        return found, review.review(raw, found.shows, found.movies, prober.duration, state)

    def render(raw, error=None, status=200, preview=False, refused=None, saved=None):
        try:
            day_start = config.parse_day_start(raw.get("day_start", "06:00"))
        except config.ConfigError as e:
            error, day_start = error or str(e), config.parse_day_start("06:00")
        try:
            warn = config.parse_breaks_warning(raw.get("breaks_warning", 25))
        except config.ConfigError as e:
            error, warn = error or str(e), 25
        found, rv = reviewed(raw)
        shows = found.shows
        groups = raw.get("show_groups") or {}
        entries = [e.key for e in rv.entries]
        colour = {e: PALETTE[i % len(PALETTE)] for i, e in enumerate(entries)}
        choices = ([(f"show:{n}", n) for n in shows]
                   + [(f"group:{n}", f"Show Group: {n}") for n in groups])
        names = dict(choices)
        add = [(k, t) for k, t in choices if k not in entries]
        # the picker: a Show Group as icon + name, so it still fits a narrow weekday cell
        choices = ([(k, (f"⧉ {k[6:]}" if k.startswith("group:") else t)
                     + ("" if k in entries else " (not in list)")) for k, t in choices]
                   + [("movie:random", "Random movie")])
        start = datetime.combine(datetime.min.date(), day_start)

        def hhmm(seconds):
            return (start + timedelta(seconds=seconds)).strftime("%H:%M")

        def weeks(n, count):
            return f"{n / count:.1f}" if count else "not scheduled"

        def cell(key, changed=False):
            label = "Random movie" if key == "movie:random" else key.partition(":")[2]
            return {"label": names.get(key, label or "— empty"),
                    "colour": colour.get(key, OFF_LIST) if key else "", "changed": changed}

        blocks = []
        for b, br in zip(raw["day_schedule"], rv.blocks):
            length, view_slots = br.length, []
            for fixed, rules in br.slots:
                keys = [review.rule_key(r) for r in rules]
                # cells[d]: that weekday's dropdown value; colours[d]: its Show List colour
                view_slots.append({"fixed": fixed, "cells": keys, "colours": [
                    colour.get(k, OFF_LIST) if k else "" for k in keys]})
            blocks.append({
                "raw": b, "airs": [hhmm(t) for t in br.airs], "slots": view_slots,
                "fill": [{"content": _hm(t), "brk": _hm(length - t) if length else "?",
                          "over": bool(length) and t > length,
                          "warn": bool(length) and length - t > warn / 100 * length}
                         for t in br.typical],
                "over": bool(length) and max(br.most) > length,
                "typical": _hm(max(br.typical)), "max": _hm(max(br.most))})
        show_list = [{"key": e.key, "label": names.get(e.key, e.key), "colour": colour[e.key],
                      "left": e.left, "cells": e.cells, "weeks": weeks(e.left, e.cells)}
                     for e in rv.entries]
        # balance view: a column per entry, a segment per show, heights in episodes left
        balance = [{**row, "segments": e.members} for row, e in zip(show_list, rv.entries)]
        tallest = max((e.left for e in rv.entries), default=0) or 1
        dialog = None
        if preview:
            try:
                pv = review.preview(raw, rv)
            except distributor.Refused as e:
                refused = str(e)
            else:
                dialog = {"rows": [{"name": f"Block {n} Slot {m}", "now": [cell(k) for k in now],
                                    "then": [cell(k, k != o) for k, o in zip(then, now)]}
                                   for n, m, now, then in pv.rows],
                          "changed": pv.changed,
                          "weeks": [(row["label"], row["weeks"], weeks(e.left, after))
                                    for row, e, after in zip(show_list, rv.entries, pv.cells)]}
        return render_template(
            "index.html", raw=raw, blocks=blocks, error=error, kinds=config.KINDS,
            day_start=day_start.strftime("%H:%M"), warn=warn,
            breaks_warning=raw.get("breaks_warning", 25),
            left=_hm(config.DAY - rv.assigned),
            choices=choices, known={k for k, _ in choices}, add=add, show_list=show_list,
            titles={**names, "movie:random": "Random movie"},
            groups=[{"name": n, "saved": (saved or {}).get(n, n), "members": ms,
                     "add": [s for s in shows if s not in ms]}
                    for n, ms in groups.items()],
            dialog=dialog, refused=refused, days=[d.title() for d in config.WEEKDAYS],
            stream=stream_url(), balance=balance, tallest=tallest,
            generation_error=service.error, push_error=service.push_error,
            problems=problems(found.missing, rv.problems)), status

    @app.get("/")
    def index():
        raw = config.read_raw(service.config_path)
        try:
            return render(raw)
        except Exception as e:  # a hand edit the editor can't show: say why, so it can be fixed by hand
            try:
                config.parse(raw)
            except config.ConfigError as bad:
                e = bad
            return (f"<h1>PortlandTV</h1><p>The config file can't be shown in the editor: "
                    f"{escape(str(e))}</p><p>Fix {escape(service.config_path)} by hand.</p>")

    @app.get("/folders")
    def folders():
        """A folder's subfolders for the Library picker, as the service user sees them.
        A path that doesn't exist opens its nearest existing parent."""
        path = os.path.abspath(request.args.get("path") or "/")
        while not os.path.isdir(path):
            path = os.path.dirname(path)
        parent = os.path.dirname(path)
        out = {"path": path, "parent": parent if parent != path else None, "dirs": []}
        try:
            names = sorted((e.name for e in os.scandir(path)
                            if e.is_dir() and not e.name.startswith(".")), key=str.lower)
        except OSError as e:  # e.g. the service user may not open it: what "Library missing" means
            out["error"] = f"Can't open this folder: {e.strerror}"
            return out
        out["dirs"] = [{"name": n, "path": os.path.join(path, n)} for n in names]
        return out

    @app.post("/")
    def post():
        # no login (spec), but a page on another site mustn't post edits from the operator's browser
        origin = request.headers.get("Origin")
        if origin and urlparse(origin).netloc != request.host:
            return "Cross-site edit refused", 403
        raw, saved = form.from_form(request.form, config.read_raw(service.config_path))
        action = request.form.get("action", "save")
        if action == "distribute":
            return render(raw, saved=saved, preview=True)
        if action == "replace":  # the dialog's confirm: overwrite every distributed cell, save
            try:
                draft.distribute(raw)
            except distributor.Refused as e:
                return render(raw, saved=saved, refused=str(e))
            action = "save"
        if action == "auto-sort":
            draft.auto_sort(raw, [e.left for e in reviewed(raw)[1].entries])
            return render(raw, saved=saved)
        if action not in ("save", "rebuild"):
            form.apply(raw, action, request.form)
            return render(raw, saved=saved)
        try:
            config.save(service.config_path, raw)
        except config.ConfigError as e:
            return render(raw, saved=saved, error=str(e), status=400)
        service.on_save([(s, n) for n, s in saved.items() if s and s != n])
        if action == "rebuild":
            service.rebuild_today()
        return redirect("/", 303)

    return app
