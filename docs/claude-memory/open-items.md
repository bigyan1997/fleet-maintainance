---
name: open-items
description: "What's still open or waiting on the user for the fleet app, and decisions already made (as of 2026-10-01). Check before assuming done."
metadata:
  node_type: memory
  type: project
  modified: 2026-10-01T03:08:33.047Z
---

Data facts as of 2026-10-01 (re-check before quoting):
- 11 vans, every service interval 10,000 km (Van 2 was 8,000 and Van 3 was 40,000; changed at the user's OK). Van 3 has no scheduled service logged, so it shows no next service.
- Rego expiry entered for all 11 vans; insurance expiry for none. Home shows "Insurance date missing for 11 vans" until they're filled in (Vans → Rego & insurance dates).
- 10 drivers, 6 vans have a usual driver. Mechanics: Canterbury Toyota, Driven Mobile Mechanic, Frank Tyres, Metro, Service Central, Zero (the user added most of them).
- Fuel: one Metro/WEX statement imported (to 08-09-2026), 148 rows (113 fill-ups + 35 fees/charges), all 11 vans have a fuel card number. The next statement is due around 08-10.
- 35 finished services have no cost (from the legacy sheet), so spending totals are understated.
- 3 copied VINs from the legacy sheet are still shared (one on 4 vans, two on 2 each). Offered to list them for fixing; not picked.
- Washes: take-home vans (1, 2, 4, 9, 10, 11) are "No need"; Vans 5–8 have no wash logged.
- 2 old services still name Frank Tyres / Canterbury Toyota / Marrickville Auto Body only in their notes (the mechanic field is empty). The user only asked to move Service Central / Driven / Metro.

Waiting on the user:
- OK on the proposed van renames (stored make/model like "Van 3- Mercedez" / "Hi-ACE SWLB" and Van 8's rego "DG42KJ (was YKG52J)"). These change real data, so wait for a yes. Display is already tidied: "Van 4" + "Toyota HiAce SLWB · YKG89N" via Vehicle.short_name/subtitle.
- Task Scheduler: tick "Run whether user is logged on or not" on "Fleet Maintenance keep-alive" (needs their Windows password). Still Interactive on 2026-10-01, so after a reboot the app only returns once someone logs in. See [[live-server-deploy]].
- Insurance dates for all vans.

Decided / removed (don't re-pitch):
- The SaaS-style redesign (sidebar, Today feed, Jobs board) was rejected and the classic layout restored, then simplified (see [[ui-style-preference]]). Redesign proposal: (link omitted); simplicity proposal: (link omitted) (all 14 changes built).
- Removed at the user's request: the weekly summary email, the Team page (activity page + logins/password management), and anything that says "Claude" in the app. Everyone shares ONE login (the shared office Google account) by choice. Activity is still recorded and shown per van as Change history.
- Reading mechanic invoices from photos/PDFs: discussed and declined. Only the fuel statement import reads files.
- Not picked from the 2026-10-01 suggestions: trimming unused service types (only Van wash was removed from the "What" list, because "a van wash is not a service"), the all-washed button, a fuel statement reminder, a phone icon.

Home rules agreed 2026-10-01:
- "Needs doing" lists only things needing action. A due/overdue service or tyre change that's already booked leaves the list and comes back only if the booked date passes while still Booked.
- Each service's invoice arrives about a month after the work, so "Waiting for invoices" (right column) is normal. An invoice counts as late only after 45 days; then it appears in Needs doing.
- The middle box is "Booked & at the mechanic".

Remote access: Tailscale runs on this PC as bigyan-desktop (its Tailscale address, the company tailnet); its names are in DJANGO_EXTRA_HOSTS in .env. QR sticker links default to http://DESKTOP-OB7PD9F:8001; phones may not resolve that name, so a fixed LAN IP (router reservation) may be needed.

**Why:** these were raised but not closed, or decided, so later sessions don't redo or re-ask them. See [[user-profile]].

- 2026-10-06: PUSHED (Tolls tab + redesign, Drive for photos, toll PDFs and documents, notes, CLAUDE.md and a cleaned copy of this memory in docs/claude-memory/). Still to do by the user on the orders PC: connect Drive there, by copying backend/secrets/drive-token.json from the dev PC, or by putting FLEET_DRIVE_TOKEN_FILE=<full path to NPD's token> in the orders PC's backend/.env (the user does this; I must not read NPD's token, the safety classifier blocks it). Until then files are saved on the orders PC's disk with a yellow note and move to Drive by themselves afterwards. Then import the toll PDF at http://orders-hostcomputer:8002 (the dev PC's database is a separate, older copy). Unanswered: keep the 12 pm "after 12 pm" flag or move it later; ignore late Sunday-night starts? Task Scheduler tick on the orders PC ("Run whether user is logged on or not") is also still unconfirmed.
- 2026-10-08: the four-tab simplification was built locally, then REJECTED and reverted at the user's word (kept only in a git stash). Everything from the 2026-10-06 push is the live design. Local-only changes now waiting for a "push": insurance removed everywhere visible (warnings, form field, details row, Home reminder, rego dates page, downloads, the Sheet column, the Insurance choice for new services/documents; the unused DB column stays; the user said "we dont need insurance") + its test + doc lines. When they say "push": refresh docs/claude-memory (clean copy), tests + build, commit without AI attribution, pull --rebase, push.
- 2026-10-09: PUSHED (commit after 6fd2a9d): van km follows the newest reading + km warnings + Vans list "as of" + Home "Km old"; sortable toll vans table; no insurance anywhere visible (the office had pushed its own insurance removal on 2026-10-07; the overlap was merged, keeping the office's lines for the insurance wording). 19 tests pass. The orders PC deploys it by itself.
- 2026-10-09: PUSHED: Reports show each van's fuel and tolls month by month (Reports > Tolls tab); each fuel statement shows exactly its own lines so totals match the file (migration 0017 adds FuelLog.statement and back-fills it from the note). 21 tests pass.
- 2026-10-12: PUSHED (two commits): easier-to-read pass (same "Open" buttons on Home, rego line -> Rego dates page, plain toll words "tag didn't beep" / "big toll day" / "Late & weekend trips" / "Usual runs", "Maintenance only" label, van page buttons Report incident / Log wash / Log service, day of the week on more dates) and the **Off the road** switch (Vehicle.off_road, migration 0018): parked van gets no km/service/tyre/wash warnings, rego still warns. The owner chose it for Van 6 (not driven since the accident). He still has to tick it for Van 6 on the orders PC (the dev DB is separate; I only ticked it locally). 22 tests pass. Unanswered questions from before are unchanged (12 pm toll flag, Sunday-night starts, invoice-waiting jobs on Vans page, incident cost only when Resolved, big-cost guard, booked-job km).
- 2026-10-14: PUSHED: driver details, weekend fill-up flag, the visual refresh (see [[ui-style-preference]]) and a nightly database backup to Drive (30 days). Discussed, nothing built: using the app without Tailscale (Tailscale Funnel was the suggestion; needs a long new password, a lock after wrong logins and a limit on the QR sticker pages first). Offered, not picked yet: a Home warning when the backup is more than 3 days old, a deploy script for changes made on the orders PC, fixing the QR stickers' default address. Dropped by the owner: making the tasks run without a Windows sign-in ("ok leave it then"). Insurance is no longer waited on: it was removed on 2026-10-07.

## 2026-11-23 to 2026-12-11 (all pushed)
- Not urgent snooze for service and tyre warnings; shared Notes box on Home (three sections: Needs doing, Booked, Notes; Edit + Done, no "everyone sees" label).
- Washes removed entirely (owner: "we dont need log wash"); top bar = red + Log incident and blue + Log service.
- Incidents: driver, time, weather, at fault (Yes/No/Not sure), other party name/rego/phone, Driver filter; form grouped into What happened / Driver / Other party / Status & cost.
- Drivers: "Known as" short name (placeholder "First name"); full name stays on driver page, sheet, Drive.
- Owner declined for now: more specific incident types (Tyre, Glass, Mechanical...), who reported it, police report number, QR page auto time.
- Owner still to do on the orders PC: fill in Known as for each driver.
