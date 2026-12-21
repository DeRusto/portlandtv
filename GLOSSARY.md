# PortlandTV

A self-hosted linear TV channel built from a personal library of shows and movies, where a day's programming can be replayed verbatim several times.

## Language

**Channel**:
A single continuous linear stream of programming that viewers tune into.
_Avoid_: Station, feed

**Library**:
A folder of shows or movies that a Channel draws programming from; a Channel may draw from several.
_Avoid_: Source, collection

**Catalogue**:
What a Channel's Libraries hold as scanned: each show's episodes in airing order, the movies and the Filler, plus the files that can't be played and the Library folders that are missing.
_Avoid_: Index, inventory

**Block**:
An ordered run of programming items (e.g. 8 hours) that forms the unit of repetition.
_Avoid_: Playlist, segment

**Overrun**:
A Block's typical content on a weekday is longer than the Block, so the build will likely drop its last Slots.
_Avoid_: Over, overflow

**May overrun**:
A Block's longest candidates on a weekday are longer than the Block, even when its typical content fits.

**Day Schedule**:
The sequence of Blocks, each with a length and a repeat count, that exactly fills one Broadcast Day on a Channel; the same Blocks run every Broadcast Day, though a distributed Slot's rule varies by weekday.
_Avoid_: Lineup, rotation

**Draft**:
The Day Schedule, Broadcast Day start, Libraries, Show List and Show Groups as edited in the web UI, before they are saved.
_Avoid_: Form, pending config

**Review**:
What the web UI reports about a Draft: each Block's Airings and fill, the Show List's weeks left, and the Draft's problems.
_Avoid_: Report, validation

**Slot**:
A position in a Block defined by a rule (e.g. "next episode of Show A"), filled with a concrete item once per Broadcast Day. A **fixed** Slot has one rule all week; a **distributed** Slot has a weekday rule for each weekday.
_Avoid_: Entry, placeholder

**Weekday Rule**:
The rule a distributed Slot uses on one weekday, set by the Show List's distribution or by hand.
_Avoid_: Assignment, cell

**Show Group**:
An ordered list of shows that a Slot plays through one after another, as if they were one long show.
_Avoid_: Rotation, block

**Show List**:
The ordered list of shows and Show Groups that the app shares out across the weekdays, giving each an equal share of the distributed cells, taken in turn day by day. Grouping short shows so that each entry has about as many episodes left keeps them running out at about the same time.
_Avoid_: Lineup, rotation

**Broadcast Day**:
The 24-hour period, starting at a configured UTC clock time (no daylight-saving changes), over which a Day Schedule runs and Slots stay frozen; its weekday is that of the UTC date it starts on.
_Avoid_: Calendar day

**Day Record**:
What the app keeps about a generated Broadcast Day: the item each Slot got, its problems, and the state before and after it, so the day can be regenerated or rebuilt.
_Avoid_: Log, history

**Filler**:
Short content that pads a Block so each Repeat starts at its fixed clock time.
_Avoid_: Padding, bumper

**Airing**:
One play of a Block within a Broadcast Day; the first is the original, the rest are its Repeats.
_Avoid_: Showing, run

**Break**:
The Filler that follows a Slot within an Airing, sized so the Airing ends exactly when the next begins. A Block's Breaks on a weekday: its length less its typical content.
_Avoid_: Gap, intermission, commercial break

**Generated Filler**:
Filler the app renders itself from the schedule, such as a "next up" card or a schedule display, as a still or clip.
_Avoid_: Bumper, interstitial

**End Card**:
Generated Filler in a Broadcast Day's last Breaks, whose next-up items run into the next Broadcast Day; it airs as a placeholder until that day is generated, then is redrawn.
_Avoid_: Tail card, closing card

**Repeat**:
A replay of the exact same items a Block already aired earlier that day, not the next episodes in its series.
_Avoid_: Rerun, loop, rotation
