---
name: ui-style-preference
description: "User rejected the \"company app\" redesign (navy sidebar, Today page, Jobs board); wants the classic blue top bar + tabs, kept simple"
metadata:
  node_type: memory
  type: feedback
  modified: 2026-09-30T06:59:48.290Z
---

On 2026-09-30 I rebuilt the fleet app as a SaaS-style app (dark navy sidebar, Today "needs attention" feed, kanban Jobs board, + New menu, big stat tiles) because they asked for it to "look like a real world application used by company". After trying it they said "i dont like these all design, lets go back to before once but make it more simple and easy to use". The classic look was restored: blue TopBar, a row of quick-action buttons, one row of tabs, and the original Dashboard.

**Why:** they value familiarity and simplicity over a polished-looking redesign. Big layout changes cost them re-learning, and a busy feed felt worse than the plain tables they knew.

On 2026-10-01 they also had the Weekly email tab and the Team page removed, and asked that nothing in the app says "Claude". They then approved a picture-first simplicity proposal: tabs Home · Vans · Services · Washes · Fuel · Reports, only Log wash + Log service beside them, short van names, plain status words (Booked · At mechanic · Waiting for invoice · Done), filters folded under "Filters ▾", no number-box arrows, Home with Needs doing (left) and Booked & at the mechanic + Waiting for invoices (right).

On 2026-10-08 a four-tab, plain-words redesign was built and the user rejected it after trying it ("dont like it, change it to the ones we had before"): the seven-tab layout stays. See [[simplify-plan]].

**How to apply:**
- Add new features inside the existing tabs and pop-ups. Don't introduce new navigation paradigms.
- Keep the app lean: build what they ask for, not extra pages. Never put "Claude" in any user-facing text.
- Before any big visual change, show a quick screenshot or mockup and get a yes first. Their "make it look professional" wording turned out to mean polish, not a new structure.
- See [[user-profile]] and [[open-items]].

2026-10-12: asked for an honest "is it easy to read" opinion; I gave 5 small fixes (A-E) and they said do them all, picture/local first, then pushed. Pattern that works: small optional fixes one list at a time, run locally, screenshot, wait for "push". Prefers plain words over jargon ("tag didn't beep").

2026-10-14: a visual refresh *inside* the classic layout was built in a preview worktree and the owner said "push the new design": slimmer blue bar that sticks to the top with the tabs, an icon on each tab, a "Your vans" strip of boxes on Home, Needs doing grouped Do first / Coming up / When there's time, a share bar in the Spent tile, a service progress bar on the Vans table, orange Waiting for invoice and green Done. So polish within the same bar and seven tabs is welcome; new navigation is not.

2026-12-10: the owner had the Washes tab and all wash logging removed ("we dont need log wash"); tabs are now Home, Vans, Services, Fuel, Tolls, Reports, and the top-bar buttons are Log incident + Log service. Old wash records stay in the DB, hidden.
