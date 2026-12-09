# Fleet Maintenance: how to use it

A guide for the people who use the app day to day at Achieve Cafe Provisions. For how it's built and set up, see [README.md](README.md) and [NOTES.md](NOTES.md).

## Opening the app

The app runs on the **orders PC**, next to NPD Tracker. Open it with Tailscale on your laptop or phone:

| Open this | |
|---|---|
| **http://100.66.249.69:8002** | the orders PC's Tailscale address |
| **http://orders-hostcomputer:8002** | the same, by name |

Sign in with the shared office login. After an update, press **Ctrl + F5** once so the browser loads the new version.

Every page has its own address, so you can bookmark a page or send a link to it, for example `…:8002/vans` or `…:8002/services/incidents`. All dates are shown as dd-mm-yyyy, and all dates and times are Sydney time (including daylight saving), whatever time zone your computer or phone is set to.

## The screen at a glance

- **Blue bar:** **Google Sheet** (a read-only copy of everything), **Google Drive** (opens the **Fleet Maintenance Photos** folder: photos, documents, toll PDFs, licence photos and backups; you need to be signed in to the office Google account to see it) and Log out. On a phone these two buttons are hidden to save room.
- **Tabs:** Home · Vans · Services · Fuel · Tolls · Reports, each with a small picture. On a computer the blue bar and the tabs stay at the top while you scroll.
- **Two buttons beside the tabs:** **+ Log incident** and **+ Log service**, the two things you do most, on every tab. On a van's own page the same two buttons sit at the top, already set to that van.
- Dates on Home, Services and the van pages show the day of the week too (for example Tue 06-10-2026).
- Every form opens as a pop-up over the page you're on. Close it with ✕, Cancel or the Esc key. Clicking outside it does nothing, so a stray click never loses what you've typed.

## Home

Start here each day.

- **Amber warning line (only when something is wrong):** at the very top, for things that fail quietly. **Google Drive isn't connected** or **sign-in has expired** means photos and PDFs are waiting on the orders PC instead of going to Drive (it says how many, and when the last backup reached Drive); the fix is to double-click **drive_sign_in.bat** in the fleet-maintenance folder on the orders PC and sign in with the office Google account. **Backup problem** means the evening backup hasn't run well for more than 2 days (it gives the last good date), and **backups are being saved on this PC but not copied to Google Drive** means they never reach Drive. Nothing shows when all is well.
- **Three numbers:** how many things need doing, how many jobs are **booked or at the mechanic** (the note underneath names them), and what's been spent this month (services + fuel card + tolls; the thin bar shows the share of each, darkest = services, lightest = tolls).
- **Your vans:** one small box per van with its status and the km to its next service (green edge = OK, amber = due soon, red = needs attention, grey = off the road). Click a box to open that van.
- **Needs doing (left):** only things that need action, in three groups, **Do first** (red), **Coming up** (amber) and **When there's time** (blue), most urgent first: services or tyres due or overdue (once one is booked it leaves this list, and only comes back if the booked date passes without the work being done), rego dates running out within 60 days, a driver's licence expired or expiring within 30 days, open incidents, invoices that are late (more than 6 weeks after the service), and missing rego dates. Each line has a button for the next step.
- **Notes:** the third box on Home. Type a short note (for example "Van 4 at the tyre shop Monday") and press **Add**. Everyone using the login sees it, with the date it was added. Press **Edit** to change the wording (then **Save**) or **Done** to remove it.
- **Not urgent:** a **Scheduled service due** line has a **Not urgent** button next to Open. Pick **1 week, 2 weeks or 1 month** and that van's service warning is hidden (from this list, the van's Due soon/Overdue badge and the red count) until that date, then it comes back by itself. The van's box on Your vans says "service warning off until dd-mm". To bring it back early, open the van and click **Show warning again**. **Tyre replacement due** lines have the same button, and it works separately (hiding the tyre warning does not hide the service one). Rego, fines and licences are not affected, and if you book the service the usual booked line shows.
- **Booked & at the mechanic (right):** work not finished yet. Change its status right there.
- **Waiting for invoices (right):** finished work. The mechanic sends each invoice about a month after the service, so this shows when each one is expected. When it arrives, click **Invoice arrived**, type the cost, and it's done.

## Services

### Booking a service
1. Click **+ Log service**.
2. Pick the **Van** and **What** (e.g. Scheduled service), the **Date** and **Status = Booked**.
3. Pick the **Mechanic**. For someone new, choose **+ Add new mechanic…** and type the name.
4. Click **+ More** to write **Issues for the mechanic** (e.g. "right brake light"). They show on Home and on the job. Underneath, **+ Add photo** adds photos of the problem (on a phone it can open the camera); click a photo to see it full size. They're kept in Google Drive in **Fleet Maintenance Photos › Services › van** (incidents: **› Incidents › van**), named **SER-VAN6-12102026.jpg** (service, van, date; a second photo that day ends **(2)**). You can **drag photos onto the box** or click the dashed square (**Open in Google Drive ↗**). A photo you drop into that folder in Drive, named in that style (or just with the job's date, as older photos are), shows up on that job too. Incidents have the same thing for **Photos of the damage**.
5. **Save record**.

### When the work is done
Change the job's status (on Home, the Services list or the van's page) to **Waiting for invoice** or **Done**. A small box asks for:
- **Odometer when serviced**: the next service is worked out for you (**km + 10,000**) and the van's odometer is updated.
- **Cost from the invoice**: keeps the spending figures right.
- **Mechanic**.

Don't have the figures yet? Click **Just change the status**, and fill them in later by opening the job.

### Statuses
**Booked** (blue) → **At mechanic** (yellow) → **Waiting for invoice** (orange) → **Done** (green).

### The Services tab
- **Services:** every service, newest first, with columns Van, What, **Mechanic** (who did it), Status and Cost. Pick a van or search; more filters (type, status, mechanic, dates) are under **Filters ▾**. Click a row to see the details and which van it is.
- **Incidents:** accidents, breakdowns and damage. **The mechanic's invoice:** once the work is done, open the incident and use the **Files: invoice or quote** box at the bottom of the form (a nudge in the green Resolved section points to it). Attach a photo, PDF or HEIC; the type is preset to Invoice. It's kept in Google Drive under **Documents › the van** and also shows on that van's Documents tab, and the incident list shows a **📎** with the number of files. (Damage photos have their own strip higher up and aren't counted.) **One repair, one price:** if the repair was also entered as a service job (for example a tyre replacement), open the incident and pick that job in **Fixed by a service job?** (lists that van's service jobs; it is greyed out with "Pick the van first" until a van is chosen, or "No service jobs for this van yet" when there are none: log the repair with **+ Log service** first). The service job's price is then the only one counted in the spending figures, and the incident shows "on service job" instead of a cost. Without the link, the same repair entered in both places is added up twice. **Log incident** to add one. The form is in four parts: **What happened** (van, type, date, time, location, severity, a big description box and photos), **Driver**, **Other party** (opens by itself for an Accident; otherwise press **+ Another car or person was involved**) and **Status & cost** (pick the **Driver** who was driving, filled in with the van's usual driver, and the **Time** it happened, both optional; they show in the list and the incident's details. Also **Weather** (Clear / sunny, Cloudy, Light rain, Heavy rain / storm, Fog, Strong wind, Other), **Was our driver at fault?** (Yes / No / Not sure; Yes shows a red **at fault** tag in the list) and the **other party's** name, rego and phone if another car or person was involved. The **Driver** filter above the list shows one driver's incidents, and search finds the other party's name or rego); add **Photos of the damage** under the description (kept in Google Drive in **Fleet Maintenance Photos › Incidents › van**, named like **INC-VAN6-12102026.jpg**); open one to add follow-up notes, and to say what was done when it's resolved.
- **Mechanics:** the workshops you use, with their phone number, number of jobs, total spent and last job. **See jobs** lists everything a workshop did.
- **Fines:** speeding, parking, camera and toll fines. **+ Add fine** takes the van, what it was for, the date it happened, the amount, the **name the driver by** date (leave blank if the notice doesn't ask), the **pay by** date, who was driving (it suggests the van's usual driver) and the notice number. Each fine then shows what to do next with its deadline and days left: **Name the driver** (pick who was driving, then **Driver named**), then **Mark paid** (**Undo paid** if ticked by mistake). **notice photo** attaches a photo or PDF of the notice, kept in Google Drive in **Fines › van**, named like **FIN-VAN4-13102026.jpg**. A fine whose next deadline is within 7 days, or past, shows in Home's **Needs doing** (red within 3 days or overdue). Fines are added to each van's cost in **Reports → Money** (their own Fines column) and in the Google Sheet's **Fines** tab.
- **Stock:** spare parts you keep, for example **Headlight bulb H4 12V**. Type the part's name, how many you have and the number to **order when below** (2 unless you change it), then **+ Add part**. Each time one is used press **Used 1** and the count goes down (it never goes below 0). **+ Add stock** puts more on when you buy them. When a part drops below its order level it turns amber with **Order now** (red at 0), a yellow bar at the top of the list names it, and Home's **Needs doing** shows "Order now" until you add stock. **history** lists every change with the date, **edit** corrects the count after you've counted the shelf, **remove** deletes a part. The Google Sheet has a **Stock** tab too.

## Vans

- The list is in order of **next service, soonest first**. Overdue vans are at the top.
- Under each van's km it says **as of** the date that km was last confirmed: a fill-up, a finished service, or the day you typed the km in yourself (van → **Details → Edit details → Odometer**, for example from the driver's photo of the dash). A km you type in is kept until a newer, higher reading arrives; a fuel statement with older fill-ups does not undo it. The van's **Details** also show **Km at last fill-up**: the km typed at the pump on the newest fill-up, its date, and how far the van has been driven since. If that is more than 5 weeks ago it turns amber and says "km is N days old", and Home lists the van under **Km old**, because its next service countdown may be wrong.
- **Next service** shows the km it's due at, with how far away it is underneath. The small bar fills up as the van gets closer to its service: green, then amber under 2,000 km to go, then red once it is overdue.
- Click a van to open its page:
  - **History:** services, fuel and incidents in one list. Use the buttons to show just one kind.
  - **Fuel:** that van's fill-ups and card charges.
  - **Documents:** attach rego papers, invoices and photos (PDF, photo, Word or Excel, up to 20 MB). Files attached to a service or incident show here too. They're kept in Google Drive in **Documents › van**, named like **DOC-VAN6-12102026 - invoice.pdf** (the original name is kept after the dash). Toll statement PDFs are named like **TOL-29082026-28092026.pdf**.
  - **Details:** rego, VIN, fuel card, **toll tag** (filled in by the first toll statement that shows one tag for the van; you can type or change it under Edit details), intervals, tyres, rego expiry, usual driver, and the **change history** (who changed what, and when). **Edit details** and **Delete van** are here.
- At the top of the Vans list there is a **Drivers** button (next to + Add vehicle) and links:
  - **Rego dates:** type or pick each van's rego date once; it saves when you click out of the box (or press Enter). Home then warns 60 days before one expires. (Insurance isn't tracked.)
  - **Drivers:** the list of drivers with their usual van, licence, licence expiry, demerit points and, **Licence photos** (✓ Uploaded with the number of files, or None yet), then at the far right **Updated**, and a small **PDF ↓** (or **Word ↓**) button that downloads the licence (the last time that driver's details or licence photos were changed; the date joined is on the driver's own page), and under it **Who drives which van** (pick each van's usual driver). **Add driver** opens the form. **Known as** on the driver form is the short name shown around the app (for example **Bigyan** for Bigyan Karki): on vans, incidents, fines, Home and in the driver lists. Leave it empty to show the full name. The full name stays on the driver's own page and in the Google Sheet.
    - **Click a driver** for their page: licence expiry, demerit points, date joined and date of birth at the top, then the licence details and the **licence photos** (front and back; a phone photo or a PDF scan). Photos are kept in Google Drive in **Licences › driver's name**, named like **Sam Example - licence.jpg** (the second photo, usually the back, ends **(2)**). Once a photo is there, the **download button** (top right of the box) gives both photos together on one A4 page (one photo with both sides goes on its own page; a PDF scan or Word file is handed back as it is). Photos, PDF scans and **Word files** are all accepted, so one file with front and back on it is fine.
    - **Edit details** is the form for everything: name, mobile, date of birth, date joined, licence number, class, state and expiry, **demerit points** and the date you checked them (you type the points in; nothing looks them up), and notes. Untick **Still driving for us** when someone leaves, to keep their record.
    - A licence shows **due soon 30 days before it expires** and **expired** after, on the list, on the driver's page and on Home.
  - **Tyres:** when each van last had new tyres and when the next set is due. Set how many km a set lasts; **Log new tyres** records a tyre change.
  - **QR stickers:** print a sticker for each van. A driver scans it with their phone (on the office Wi-Fi) to **report a problem**, with no login. Reports appear under Services → Incidents and on Home.
- **Off the road:** for a van that is parked and not being driven (for example after an accident), open it → **Details → Edit details → On the road?** → *Off the road*. It gets an **Off the road** grey badge and no more km-old, service or tyre warnings. Rego warnings stay. Switch it back to *On the road* when it drives again.
- **+ Add vehicle** is at the top of the Vans list.

## Fuel

The fuel card is billed once a month by Metro Petroleum (WEX Motorpass). The statement comes with two files: a PDF and a **MPDATA….TXT** file.

### Importing the monthly statement
1. Fuel tab → **Import statement**.
2. Choose the **MPDATA….TXT** file in the first box. In the second box you can also choose the statement **PDF**. The figures are always read from the TXT file; the PDF is only kept so you can open it later.
3. Check the preview. Each fuel card is matched to its van, the total should match the statement, odd odometer readings are marked, and anything already imported is skipped. The **Van's km** column shows what each van's km will become (for example 233,741 → 234,512 km, with the date of the fill-up it comes from). A yellow or red line under a van is a **km warning**: for example no km was typed at the pump, a reading looks wrong and is ignored, the statement's km is lower than the app's, or the van's km is a long way behind its latest fill-up. Check those: they decide when the next service shows as due.
4. Click **Import**.

Both files are kept in Google Drive, in **Fleet Maintenance Photos › Fuel**, named by the statement's end date: **FUE-08102026.txt** and **FUE-08102026.pdf** (statement to 08-10-2026).

After you click **Import**, each van's km becomes the km on its **newest believable reading**: the latest fill-up with a sensible km, or the last finished service if that is newer. The next service reminder (last scheduled service km + the van's interval) then counts from it. A km typed in when a job was only booked is a guess, so it is not used as a reading. The result box lists every van whose km changed, and repeats any warnings.

Fill-ups, card fees and AdBlue are all imported, so each van's total matches the statement to the cent. Litres, $/L and L/100km count diesel only.

### Reading the Fuel tab
- **Red lines:** in a van's fill-ups, in the **Every line** list (which now has a **Station** column) and in the import preview, a fill-up at a station other than Metro Petroleum Sydenham has its **whole line shaded red** with a red edge.
- **Other station column:** the van table has an **Other station** column. A van with fill-ups at other stations shows a red pill such as **16 elsewhere**; click it to open that van's list showing only those fill-ups (**Show all** goes back to every fill-up). The bottom row adds up all vans.
- **Other stations:** a fill-up at any station other than **Metro Petroleum Sydenham** is marked with a red **Other station** badge. A red bar at the top of the Fuel page counts them for the statement you're looking at and names the vans (**Show the list** gives each date, station, litres and cost). The same fill-ups are listed under **Reports → Fuel → Fuel — worth checking**, and the import preview marks them before you click Import. Only fill-ups imported from a statement are checked (a fill-up you log by hand has no station).
- It opens on the **latest statement**, showing exactly the lines on that statement, so its total matches the statement to the cent (the fuel company's statements overlap by a day: a few late-posted fill-ups are dated the day the last one ended, and they belong to the newer one). Use **‹ ›** for earlier statements, or **All time**.
- One row per van: fill-ups, litres, average $/L, L/100km, **Fuel | Card fees | Total (as on statement)**. Click a van to see its fill-ups. Every date on the Fuel pages has the day of the week in front of it (for example **Tue 06-10-2026**).
- **Filters ▾** has van, dates, search, and "Every line" for the full list.
- **Open the PDF ↗** beside the statement opens that statement's PDF. If it says **+ Add the PDF** instead, the PDF hasn't been saved for that statement yet: click it and choose the PDF (this is how to add the PDFs of statements imported before October 2026). Their TXT files were not kept.
- **Log fill-up** adds one by hand (rarely needed).
- A fill-up made on a **Saturday or Sunday** has an amber **Weekend** tag, and the van's row says how many of its fill-ups were on a weekend. They are also listed in Reports → Fuel under "worth checking". Card fees aren't tagged.

## Reports

- **Money:** the one place that adds everything up. Four boxes (all money spent, maintenance, fuel card, tolls), then **Full running cost by van** (maintenance + fuel card + tolls for each van, then **km driven** and **$ per km**; a van costing 30% or more than the fleet average per km is shaded amber; the km come from fill-up and service readings, and the figure shows — when there are under 200 km of readings), then maintenance spend by month, by van and by type of work. (This tab was called Spending before 20-10-2026.)
- **Fuel:** **Fuel by van, month by month** (dollars on the fuel card and litres of diesel for every van in every month, darker blue = more, with totals), then fuel use by van (vans using 15% more than the fleet average are highlighted), fuel checks worth asking about (two fill-ups in a day, premium diesel, odometer typos), monthly fuel card spend, and month-by-month trends with price per litre and the cheapest stations.
- **Tolls:** **Tolls by van, month by month** (dollars and number of trips for every van in every month, with totals) and a monthly chart. The month is the date of each trip, so a statement that runs from 29-08 to 28-09 is split across August and September.
- **Budget:** set a monthly budget for fuel and for maintenance, and see each month against it.
- **Download (Excel / CSV):** everything as a spreadsheet.

The **Vehicle / Date from / Date to** filters at the top change every figure on the page.

## Tolls

Each month, when the **E-Toll Statement / Tax Invoice** PDF arrives by email:

1. Open the **Tolls** tab and click **Import statement**.
2. Choose the PDF. You'll see the period, the number of trips and a total for each van.
3. Click **Import**. Importing the same statement twice doesn't double anything; it just replaces it. The PDF itself is kept in Google Drive, in the **Tolls** folder.

The page then shows, for that statement:
- **Three boxes:** the total, up or down on the last statement, and **money you can get back or stop losing** (double charges to claim, plus fees for tags that weren't read).
- **To do:** only things that need you to act, most important first. For example "Fix Van 11's toll tag", "Claim back $6.06 for Van 2" (with the date to ring E-Toll by) or "Ask about Van 8 on Sundays". **Show trips** jumps to the trips behind it, and **✓ Done** ticks it off (it stays ticked; **Done (1)** at the bottom has an **Undo**).
- **Vans:** each van's tolls, trips and usual day, with what's flagged in words (red: tag didn't beep, charged twice, weekend, big toll days; grey: a new run, trips after 12 pm). Click a heading (**Van, Tolls, Trips, Usual day, What's flagged**) to sort the table by it; click again to flip the order. Click a van to see its trips **by day**. Use the buttons to show only **Weekend**, **After 12 pm**, **Big toll days**, **Double charges** or **Tag didn't beep**. A flagged trip's whole row is coloured: red for a weekend or a possible double charge, yellow for after 12 pm or a tag that didn't beep. The van's page also has its usual run and most-used toll points. Below the table is **By toll road**.
- **More detail:** the extra views start tucked away under a **More detail ▾** button below the To do list (it shows a red number when there are double charges or late and weekend trips); **Hide ▴** puts them away again. They are **Double charges, Late & weekend trips, Usual runs**, Days and Compare months: buttons with the full lists. *Double charges* are the same van at the same toll point again within 15 minutes (click one to see the van's trips). *Late & weekend trips* are trips at or after 12 pm or on a weekend, van by van (click a van to see them). *Usual runs* show each van's usual day, the run it repeats and the toll points it uses most.
- **Days:** a bar for each day; **Big toll days** (a van's tolls at least 1.5 times its usual day and $10 or more above it); and **Each van, each day**, a grid with big toll days in red. Click a square to see that van's trips that day, or a date to see every van that day. If a van's whole run changes part-way through the month (it says "new run from 14-09"), its days are judged against each part, not the whole month.
- **Compare months:** each van against the statement before (from the second statement on).

The rules for flags: a **double charge** is the same van at the same toll point again within 15 minutes (disputes are open for 90 days); **after 12 pm** is any trip at or after midday; **weekend** is any trip on a Saturday or Sunday.

Tolls also count in Home's **Spent this month**, and **Reports → Money** has **Full running cost by van**: maintenance + fuel card + tolls.

Only the fleet vans are shown. Other vehicles on the toll account are left out, and a small note says how much of the statement's total they were. Use the **Statement** box to look at an earlier month, and **Open the PDF** to see the original.

## Google Sheet

The **Google Sheet** button opens a copy of all the data that updates by itself after every change. It's for viewing only: changes made in the sheet are overwritten. Its tabs are Vehicles, Service History, Incidents, Fuel Log, **Drivers** (name, mobile, date of birth, date joined, licence number, class, state and expiry, demerit points, usual van) and **Tolls** (one row per toll trip, with the day, time, road, amount, whether it was a fee, and **Weekend?** / **After 12 pm?** flags; it refreshes after each toll statement import).

## If the app won't open

1. **Wait 5 minutes and try again.** The app checks itself every 5 minutes and restarts if it has stopped.
2. Check you're using the right address (see "Opening the app") and that Tailscale is on.
3. Make sure the orders PC is on and plugged in.
4. Still not working? Restart the orders PC and **sign in to Windows**. The app starts by itself a few minutes after that.

After a restart or a power cut the app (and the evening backup) only come back once someone signs in to Windows on the orders PC. That is how it is set up today. Changing it means setting the scheduled tasks "Fleet Maintenance Keep Alive" and "Fleet Maintenance Backup" to **"Run whether user is logged on or not"**, which needs the Microsoft account password for that PC (the screen PIN does not work for this).

## Backups

Every evening at 8 pm the orders PC saves a copy of everything typed into the app (vans, services, fuel, tolls, drivers, history) to Google Drive, in **Fleet Maintenance Photos › Backups**, as a file named like **BACKUP-2026-10-14.dump**. It keeps every one of the last 7 days, plus one a week for the 4 weeks before that (about 11 files), and removes the rest by itself. Photos and PDFs are not in that file because they are already in Drive.

- Nothing shows in the app. To check it is working, open that Drive folder: the newest file should be from yesterday or today.
- If the PC was off at 8 pm, the copy is made when it is next on and signed in.
- Don't rename or move the files. Getting data back from one is a job for whoever looks after the app.
