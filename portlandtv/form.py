"""The page's form -> the Draft: the posted fields read back into a raw schedule, and
one button's edit applied to it."""
import re

from portlandtv import config, draft


def _form_rule(value):
    """'show:X' -> {show: X}; '' -> None."""
    kind, _, name = value.partition(":")
    return {kind: name} if kind else None


def _block(length, repeat, slots):
    """A raw Block from form text; `repeat` is stored as a number when it is one."""
    repeat = repeat.strip()
    return {"length": length.strip(), "repeat": int(repeat) if repeat.isdigit() else repeat,
            "slots": slots}


def from_form(form, raw):
    """The posted form over `raw` (keys the form doesn't edit are kept), and each Show
    Group's name as saved in the YAML, by its name in the Draft."""
    libs, i = [], 0
    while f"lib{i}.path" in form:
        libs.append({"path": form[f"lib{i}.path"].strip(), "kind": form[f"lib{i}.kind"]})
        i += 1
    blocks, i = [], 0
    while f"b{i}.length" in form:
        slots, j = [], 0
        while (s := f"b{i}.s{j}") + ".rule" in form or s + ".mon" in form:
            if s + ".mon" in form:
                slots.append(draft.distributed_slot(
                    [_form_rule(form[f"{s}.{d}"]) for d in config.WEEKDAYS]))
            else:
                slots.append(draft.fixed_slot(_form_rule(form[s + ".rule"])))
            j += 1
        blocks.append(_block(form[f"b{i}.length"], form[f"b{i}.repeat"], slots))
        i += 1
    entries, k = [], 0
    while f"sl{k}" in form:
        entries.append(_form_rule(form[f"sl{k}"]))
        k += 1
    groups, named, i = {}, [], 0
    while f"g{i}.name" in form:
        members, j = [], 0
        while f"g{i}.m{j}" in form:
            members.append(form[f"g{i}.m{j}"])
            j += 1
        # was: its name in the Draft so far; saved: its name in the YAML, carried
        # through every re-render until a save succeeds
        was, name = form.get(f"g{i}.was", ""), form[f"g{i}.name"]
        groups[was or name.strip()] = members
        if was:
            named.append((was, name, form.get(f"g{i}.saved", was)))
        i += 1
    out = {**raw, "libraries": libs, "day_schedule": blocks, "show_list": entries,
           "show_groups": groups}
    saved = {(name.strip() if draft.rename_group(out, was, name) else was): s
             for was, name, s in named}
    if "day_start" in form:
        out["day_start"] = form["day_start"].strip()
    if "breaks_warning" in form:
        out["breaks_warning"] = form["breaks_warning"].strip()
    return out, saved


def apply(raw, action, form):
    """One button's edit of the Draft: `verb:i:j` picks the Block, Slot, entry, Show Group
    (by position on the page) or Library, and the form gives what the add dropdowns picked."""
    verb, _, args = action.partition(":")
    idx = [int(a) for a in args.split(":") if a]
    step = -1 if verb.startswith("up-") else 1
    names = list(raw["show_groups"])
    to = form.get("bal.to", "")
    edits = {
        "add-block": lambda: draft.add_block(raw),
        "del-block": lambda: draft.delete_block(raw, idx[0]),
        "add-slot": lambda: draft.add_slot(raw, idx[0]),
        "add-dslot": lambda: draft.add_slot(raw, idx[0], distributed=True),
        "mode-slot": lambda: draft.switch_mode(raw, *idx),
        "del-slot": lambda: draft.delete_slot(raw, *idx),
        "move-slot": lambda: draft.move_slot(raw, *idx, step),
        "move-entry": lambda: draft.move_entry(raw, idx[0], step),
        "del-entry": lambda: draft.delete_entry(raw, idx[0]),
        "add-entry": lambda: draft.add_entries(raw, map(_form_rule, form.getlist("sl.add"))),
        "add-group": lambda: draft.add_group(raw, form.get("g.new", "")),
        "del-group": lambda: draft.delete_group(raw, names[idx[0]]),
        "add-member": lambda: draft.add_member(raw, names[idx[0]], form.get(f"g{idx[0]}.add", "")),
        "del-member": lambda: draft.delete_member(raw, names[idx[0]], idx[1]),
        "move-member": lambda: draft.move_member(raw, names[idx[0]], idx[1], step),
        "add-lib": lambda: draft.add_library(raw),
        "del-lib": lambda: draft.delete_library(raw, idx[0]),
        "regroup": lambda: draft.regroup(raw, form["bal.show"], int(form["bal.from"]),
                                         int(to) if to else None),
    }
    edits.get(re.sub(r"^(up|down)-", "move-", verb), lambda: None)()
