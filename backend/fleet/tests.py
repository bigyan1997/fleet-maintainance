import json
from django.utils import timezone
import tempfile
from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from . import drive
from .models import ISSUE_PHOTO, Attachment, Incident, ServiceRecord, Vehicle

JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


class FakeDrive:
    """Stands in for DriveClient: one folder per create_folder, files kept in memory."""

    def __init__(self):
        self.folders, self.files, self.trashed, self.uploads = {}, {}, [], 0

    def root_folder_id(self):
        return "root-folder"

    def get_or_create_folder(self, name, parent_id):
        found = [k for k, v in self.folders.items() if v == (name, parent_id)]
        return found[0] if found else self.create_folder(name, parent_id)

    def create_folder(self, name, parent_id):
        folder_id = f"folder{len(self.folders) + 1}"
        self.folders[folder_id] = (name, parent_id)
        return folder_id

    def path(self, folder_id):
        name, parent = self.folders[folder_id]
        return f"{self.path(parent)}/{name}" if parent in self.folders else name

    def folder_is_live(self, folder_id):
        return folder_id in self.folders

    def upload(self, folder_id, name, content, mime_type):
        self.uploads += 1
        meta = {"id": f"file{self.uploads}", "name": name, "mimeType": mime_type, "parents": [folder_id],
                "size": str(len(content)), "modifiedTime": "2026-10-06T01:00:00Z"}
        self.files[meta["id"]] = (meta, content)
        return meta

    def list_images(self, folder_id):
        return [m for m, _ in self.files.values() if folder_id in m["parents"]]

    def download(self, file_id):
        return self.files[file_id][1]

    def thumbnail(self, file_id, size):
        return b"thumb"

    def trash(self, file_id):
        self.trashed.append(file_id)
        self.files.pop(file_id, None)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class IssuePhotoTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van = Vehicle.objects.create(make="Toyota", model="HiAce", rego="ABC123")
        self.service = ServiceRecord.objects.create(vehicle=self.van, service_type="Brake service", date=date(2026, 10, 7))
        self.incident = Incident.objects.create(vehicle=self.van, incident_type="Damage", date=date(2026, 10, 5), severity="Minor")

    def upload(self, **job):
        photo = SimpleUploadedFile("brakes.jpg", JPEG, content_type="image/jpeg")
        return self.api.post("/api/attachments/", {"file": photo, "kind": ISSUE_PHOTO, **job}, format="multipart")

    def test_without_drive_photo_is_kept_on_disk(self):
        with mock.patch.object(drive, "enabled", return_value=False):
            res = self.upload(service=self.service.pk)
        self.assertEqual(res.status_code, 201)
        att = Attachment.objects.get()
        self.assertTrue(att.file)
        self.assertIsNone(att.drive_file_id)
        self.assertEqual(self.api.get(res.data["url"]).status_code, 200)

    def test_service_photo_goes_to_its_drive_folder(self):
        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            res = self.upload(service=self.service.pk)
            self.assertEqual(res.status_code, 201)
            att = Attachment.objects.get()
            self.assertFalse(att.file)
            self.assertEqual(att.drive_file_id, "file1")
            self.service.refresh_from_db()
            self.assertEqual(fake.path(self.service.drive_folder_id), f"Services/{self.van}")
            self.assertEqual(att.original_name, drive.date_name(self.service) + ".jpg")
            self.assertRegex(att.original_name, r"^SER-[A-Z0-9]+-07102026\.jpg$")
            # A second photo the same day gets its own name.
            self.assertEqual(self.upload(service=self.service.pk).data["original_name"], drive.date_name(self.service) + " (2).jpg")
            self.assertTrue(res.data["driveFolderUrl"].endswith(self.service.drive_folder_id))

            # Full size comes from Drive, the tile from Drive's preview.
            self.assertEqual(self.api.get(res.data["url"]).content, JPEG)
            self.assertEqual(self.api.get(res.data["thumb"]).content, b"thumb")

            # Removing it sends it to Drive's Bin.
            self.assertEqual(self.api.delete(f"/api/attachments/{att.pk}/").status_code, 204)
            self.assertEqual(fake.trashed, ["file1"])
            self.assertEqual(Attachment.objects.count(), 1)

    def test_incident_photo_and_drive_sync(self):
        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            self.assertEqual(self.upload(incident=self.incident.pk).status_code, 201)
            self.incident.refresh_from_db()
            folder = self.incident.drive_folder_id
            self.assertEqual(fake.path(folder), f"Incidents/{self.van}")

            # Photos dropped into the van folder in Drive join the incident
            # with that date; other dates stay out; one deleted in Drive goes.
            name = drive.date_name(self.incident)
            fake.upload(folder, f"{name} (2).jpg", JPEG, "image/jpeg")
            fake.upload(folder, "INC-OTHER-01092026.jpg", JPEG, "image/jpeg")
            fake.upload(folder, "05-10-2026 (3).jpg", JPEG, "image/jpeg")  # the old date-only name still counts
            fake.files.pop("file1")
            names = [d["original_name"] for d in self.api.get("/api/attachments/", {"incident": self.incident.pk}).data]
            self.assertEqual(sorted(names), sorted([f"{name} (2).jpg", "05-10-2026 (3).jpg"]))

    def test_drive_failure_keeps_photo_on_disk(self):
        broken = mock.Mock(side_effect=RuntimeError("Drive down"))
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", broken):
            self.assertEqual(self.upload(service=self.service.pk).status_code, 201)
        att = Attachment.objects.get()
        self.assertTrue(att.file)
        self.assertIsNone(att.drive_file_id)


TOLL_TEXT = """
Statement/Tax Invoice
28/09/2026 Total toll charges -$31.94
Account No
2457457
Issue Date
01 Oct 2026
Statement Period
29 Aug 2026 - 28 Sep 2026
Invoice No
100077951923
Summary use of toll charges for this period
Tag Reference LPN State Total Trips Total Tolls $ Total Fees $ ___TOTAL $
6123405 Van 9  YLS91M 2 9.14 0 9.14
10780800 CZ78BV  Discov 1 4.55 0 4.55
YNUO5R NSW 2 17.15 1.10 18.25
Payments, account fees and adjustments
26/09/2026 Pre-Paid Account Top-up 300.00
Detailed statement
Tag Number: 10780800 Total Trips: 1
08/09/2026 16:48 SHB and SHT (100) -- Sydney Harbour Bridge (South) 4.55
Total for Tag 4.55
Licence Plate No: YNUO5R Total Trips: 2
21/09/2026 09:46 M5 South West Motorway (105) -- Henry Lawson Drive Car 6.06
21/09/2026 09:46 M5 South West Motorway (105) -- Video Matching Fee Car 0.55
Page 3 of 14
Detailed statement
Licence Plate No: YNUO5R - continued Total Trips: 2
15/09/2026 08:28 WestConnex (140) -- KGR (M5W ML) - Princes Hwy Car 11.09
15/09/2026 08:28 WestConnex (140) -- Video Matching Fee Car 0.55
Total for Vehicle 18.25
Tag Number: 6123405 Total Trips: 2
28/09/2026 09:50 WestConnex (140) -- Silverwater Rd-Homebush Bay Dr 3.78
25/09/2026 09:43 WestConnex (140) -- Silverwater Rd-Concord/Strath 5.36
Total for Tag 9.14
"""


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class TollImportTests(TestCase):
    def setUp(self):
        from . import toll_import

        self.toll_import = toll_import
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van9 = Vehicle.objects.create(make="Van 9", model="HiAce", rego="YLS91M")
        self.van5 = Vehicle.objects.create(make="Van 5", model="HiAce", rego="YNU05R")
        Vehicle.objects.create(make="Van 1", model="HiAce", rego="FRL47Y")

    def post(self, **extra):
        pdf = SimpleUploadedFile("toll.pdf", b"%PDF-fake", content_type="application/pdf")
        with mock.patch.object(self.toll_import, "pdf_text", return_value=TOLL_TEXT):
            return self.api.post("/api/toll-import/", {"file": pdf, **extra}, format="multipart")

    def test_preview_matches_vans_and_leaves_other_vehicles_out(self):
        data = self.post().data
        self.assertEqual(data["checks"], [])
        self.assertEqual(str(data["total"]), "27.39")
        self.assertEqual(str(data["statementTotal"]), "31.94")
        # The plate YNUO5R (letter O) is Van 5's YNU05R.
        self.assertEqual([(v["vehicle"], v["trips"], str(v["fees"])) for v in data["vehicles"]],
                         [(self.van5.pk, 2, "1.10"), (self.van9.pk, 2, "0")])
        self.assertEqual([v["label"] for v in data["leftOut"]], ["CZ78BV Discov"])

    def test_import_analysis_and_reimport(self):
        self.assertEqual(self.post(confirm="1").status_code, 201)
        self.assertEqual(self.post(confirm="1").data["replaced"], True)  # same invoice: replaced, not doubled
        data = self.api.get("/api/tolls/").data
        current = data["current"]
        self.assertEqual((str(current["total"]), current["trips"], str(current["fees"]), str(current["otherTotal"])),
                         ("27.39", 4, "1.10", "4.55"))
        self.assertEqual([v["label"] for v in current["vans"]], ["Van 5", "Van 9"])
        self.assertEqual(current["roads"][0]["road"], "WestConnex")
        self.assertEqual([(t["title"], t["tone"], t["filter"]) for t in current["todo"]], [("Fix Van 5's toll tag", "warn", "tag")])
        self.assertIn("2 trips were charged by number plate", current["todo"][0]["text"])
        self.assertEqual(current["quiet"], ["Van 1"])
        self.assertNotIn("Discov", str(current))
        self.assertEqual((str(current["claim"]), str(current["fees"])), ("0", "1.10"))
        self.assertEqual(len(current["daily"]), 31)
        self.assertIsNone(current["compare"])
        self.assertEqual([r["label"] for r in current["runs"]], ["Van 5", "Van 9"])

        self.assertEqual(self.api.delete(f"/api/tolls/{current['statement']['id']}/").status_code, 204)
        self.assertIsNone(self.api.get("/api/tolls/").data["current"])

    def test_wrong_file_is_refused(self):
        pdf = SimpleUploadedFile("other.pdf", b"%PDF-fake", content_type="application/pdf")
        with mock.patch.object(self.toll_import, "pdf_text", return_value="Some other document"):
            res = self.api.post("/api/toll-import/", {"file": pdf}, format="multipart")
        self.assertEqual(res.status_code, 400)

    def test_double_charges_odd_times_and_running_cost(self):
        from datetime import time

        from . import services
        from .models import TollStatement, TollTrip

        st = TollStatement.objects.create(invoice_number="1", period_start=date(2026, 9, 1), period_end=date(2026, 9, 30), total=30)
        def trip(day, at, detail="Hammondville (Main)"):
            return TollTrip.objects.create(statement=st, vehicle=self.van9, source="tag", date=date(2026, 9, day),
                                           time=time(*at), road="M5 South West Motorway", detail=detail, amount=6)
        trip(3, (11, 14)); trip(3, (11, 19))      # Thursday, 5 minutes apart: a double charge
        trip(3, (12, 0), "River Road")            # at 12 pm: flagged as late
        trip(5, (9, 0)); trip(7, (9, 0))          # Saturday: flagged as weekend; Monday morning: fine
        a = self.toll_import.analysis(st)
        self.assertEqual([(d["label"], d["times"], float(d["extra"])) for d in a["doubles"]], [("Van 9", ["11:14", "11:19"], 6.0)])
        self.assertEqual((float(a["claim"]), a["vans"][0]["late"], a["vans"][0]["weekend"], a["vans"][0]["doubles"]), (6.0, 1, 1, 2))
        # To do: claim the double charge first (red), then ask about the Saturday trip (yellow).
        self.assertEqual([(t["title"], t["tone"]) for t in a["todo"]],
                         [("Claim back $6.00 for Van 9", "due"), ("Ask about Van 9 on Saturdays", "warn")])
        self.assertIn("before 29-12-2026", a["todo"][0]["text"])  # no issue date: 90 days from the period end
        # 3 trips ($18) on the 3rd against a usual $6 day: a heavy day.
        self.assertEqual([(h["label"], str(h["date"]), h["trips"], h["times"]) for h in a["heavy"]], [("Van 9", "2026-09-03", 3, 3.0)])
        self.assertTrue(a["grid"][0]["cells"]["2026-09-03"]["heavy"])
        self.assertFalse(a["grid"][0]["cells"]["2026-09-07"]["heavy"])
        row = next(r for r in services.analytics()["runningCost"] if r["id"] == self.van9.pk)
        self.assertEqual((row["tolls"], row["total"]), (30.0, 30.0))

    def test_ticking_off_a_to_do_item_is_remembered(self):
        self.post(confirm="1")
        current = self.api.get("/api/tolls/").data["current"]
        key = current["todo"][0]["key"]
        sid = current["statement"]["id"]
        self.api.post(f"/api/tolls/{sid}/done/", {"key": key, "done": True}, format="json")
        again = self.api.get("/api/tolls/").data["current"]["todo"]
        self.assertEqual([t["done"] for t in again], [True])
        self.api.post(f"/api/tolls/{sid}/done/", {"key": key, "done": False}, format="json")
        self.assertEqual([t["done"] for t in self.api.get("/api/tolls/").data["current"]["todo"]], [False])

    def test_a_van_whose_run_changed_is_judged_in_two_parts(self):
        from datetime import time

        from .models import TollStatement, TollTrip

        st = TollStatement.objects.create(invoice_number="2", period_start=date(2026, 9, 1), period_end=date(2026, 9, 30), total=0)
        for day in range(1, 31):
            amount = 10 if day < 15 else 50
            if day in (8, 9, 22):  # one dearer day in each part of the month
                amount += 30
            TollTrip.objects.create(statement=st, vehicle=self.van9, source="tag", date=date(2026, 9, day), time=time(8, 0),
                                    road="WestConnex", detail="Church St", amount=amount)
        a = self.toll_import.analysis(st)
        self.assertEqual(str(a["vans"][0]["shift"]["date"]), "2026-09-15")
        # Days 15-21 cost $50, five times the old usual day, but are not heavy: $50 is the new usual.
        self.assertEqual(sorted(str(h["date"]) for h in a["heavy"]), ["2026-09-08", "2026-09-09", "2026-09-22"])


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class PdfAndDocumentDriveTests(TestCase):
    """Toll PDFs and van documents go to Drive too, and files saved on disk
    earlier move there once Drive is connected."""

    def setUp(self):
        from . import toll_import

        self.toll_import = toll_import
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van = Vehicle.objects.create(make="Van 9", model="HiAce", rego="YLS91M")
        self.service = ServiceRecord.objects.create(vehicle=self.van, service_type="Brake service", date=date(2026, 10, 7))
        self.fake = FakeDrive()
        self.on = mock.patch.object(drive, "enabled", return_value=True)
        self.client_patch = mock.patch.object(drive, "DriveClient", return_value=self.fake)

    def toll_post(self):
        pdf = SimpleUploadedFile("toll.pdf", b"%PDF-1.4 toll", content_type="application/pdf")
        with mock.patch.object(self.toll_import, "pdf_text", return_value=TOLL_TEXT):
            return self.api.post("/api/toll-import/", {"file": pdf, "confirm": "1"}, format="multipart")

    def test_a_document_goes_to_drive_under_documents_and_stays_when_the_job_syncs(self):
        with self.on, self.client_patch:
            pdf = SimpleUploadedFile("invoice.pdf", b"%PDF-1.4 invoice", content_type="application/pdf")
            res = self.api.post("/api/attachments/", {"file": pdf, "kind": "Invoice", "service": self.service.pk}, format="multipart")
            self.assertEqual(res.status_code, 201)
            att = Attachment.objects.get()
            self.assertEqual((att.file.name, att.drive_file_id, att.original_name), ("", "file1", f"DOC-{drive.van_code(self.van)}-{timezone.localdate():%d%m%Y} - invoice.pdf"))
            self.assertEqual(self.fake.path(self.fake.files["file1"][0]["parents"][0]), f"Documents/{self.van}")
            # A real PDF comes back, not a picture of its first page.
            got = self.api.get(res.data["url"])
            self.assertEqual((got.content, got["Content-Type"]), (b"%PDF-1.4 invoice", "application/pdf"))
            # Opening the job's photos must not drop the invoice just because it isn't in the photo folder.
            self.service.drive_folder_id = self.fake.create_folder("x", "root-folder")
            self.service.save()
            self.api.get("/api/attachments/", {"service": self.service.pk})
            self.assertEqual(Attachment.objects.count(), 1)

    def test_toll_import_fills_in_a_vans_tag_number_once(self):
        van = self.van  # Van 9, YLS91M
        with self.on, self.client_patch:
            self.assertEqual(self.toll_post().status_code, 201)
        van.refresh_from_db()
        self.assertEqual(van.toll_tag_number, "6123405")
        van.toll_tag_number = "TYPED-IN"  # a typed-in number is never overwritten
        van.save()
        with self.on, self.client_patch:
            self.toll_post()
        van.refresh_from_db()
        self.assertEqual(van.toll_tag_number, "TYPED-IN")

    def test_toll_pdf_goes_to_the_tolls_folder_and_is_served_and_trashed(self):
        Vehicle.objects.create(make="Van 5", model="HiAce", rego="YNU05R")
        with self.on, self.client_patch:
            self.assertEqual(self.toll_post().status_code, 201)
            st = self.toll_import.TollStatement.objects.get()
            self.assertEqual((st.file.name, st.drive_file_id), ("", "file1"))
            meta = self.fake.files["file1"][0]
            self.assertEqual((self.fake.path(meta["parents"][0]), meta["name"]), ("Tolls", "TOL-29082026-28092026.pdf"))
            current = self.api.get("/api/tolls/").data["current"]["statement"]
            self.assertEqual(self.api.get(current["fileUrl"]).content, b"%PDF-1.4 toll")
            self.assertEqual(self.toll_post().data["replaced"], True)  # re-import replaces: the old PDF goes to the Bin
            self.assertEqual(self.fake.trashed, ["file1"])
            sid = self.api.get("/api/tolls/").data["current"]["statement"]["id"]
            self.assertEqual(self.api.delete(f"/api/tolls/{sid}/").status_code, 204)
            self.assertEqual(self.fake.trashed, ["file1", "file2"])

    def test_files_saved_on_disk_earlier_move_to_drive_once_it_is_connected(self):
        with mock.patch.object(drive, "enabled", return_value=False):
            pdf = SimpleUploadedFile("rego.pdf", b"%PDF-1.4 rego", content_type="application/pdf")
            self.api.post("/api/attachments/", {"file": pdf, "kind": "Registration", "vehicle": self.van.pk}, format="multipart")
            photo = SimpleUploadedFile("dent.jpg", JPEG, content_type="image/jpeg")
            self.api.post("/api/attachments/", {"file": photo, "kind": ISSUE_PHOTO, "service": self.service.pk}, format="multipart")
            self.toll_post()
        self.assertEqual(Attachment.objects.exclude(file="").count(), 2)
        with self.on, self.client_patch:
            self.assertEqual(drive.move_local_files(force=True), 3)
            self.assertEqual(Attachment.objects.exclude(file="").count(), 0)
            names = sorted(a.original_name for a in Attachment.objects.all())
            from django.utils import timezone
            self.assertEqual(names, sorted([drive.date_name(self.service) + ".jpg", f"DOC-{drive.van_code(self.van)}-{timezone.localdate():%d%m%Y} - rego.pdf"]))  # renamed: photo by job, document by van and day
            self.assertEqual(self.toll_import.TollStatement.objects.get().file.name, "")
            self.assertEqual(drive.move_local_files(force=True), 0)  # nothing left to move

    def test_links_say_whether_drive_is_connected(self):
        with mock.patch.object(drive, "enabled", return_value=False):
            self.assertEqual(self.api.get("/api/links/").data["driveFolder"], None)
        with self.on, self.client_patch:
            self.assertIs(self.api.get("/api/links/").data["drive"], True)
            # The blue bar's Google Drive button opens the top folder.
            self.assertEqual(self.api.get("/api/links/").data["driveFolder"], "https://drive.google.com/drive/folders/root-folder")


class InsuranceIgnoredTests(TestCase):
    """Insurance dates are not tracked: they never warn and never change a van's status."""

    def test_an_expired_insurance_date_is_ignored_but_rego_still_counts(self):
        from datetime import timedelta

        from django.utils import timezone

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 3", model="HiAce", rego="ABC123", insurance_expiry=today - timedelta(days=30), rego_expiry=today + timedelta(days=400))
        self.assertEqual(services.vehicle_status_badge(van), "ok")
        self.assertEqual(services.alerts(), [])
        self.assertEqual(services.dashboard_summary()["due_count"], 0)
        van.rego_expiry = today - timedelta(days=1)
        van.save()
        self.assertEqual(services.vehicle_status_badge(van), "attention")
        self.assertEqual([a["title"] for a in services.alerts()], ["Registration expires"])


class OffRoadTests(TestCase):
    """A parked van (e.g. after an accident) gets no service, tyre or wash warnings; rego still counts."""

    def test_off_road_van_is_left_out_of_warnings_but_rego_still_counts(self):
        from datetime import timedelta

        from django.utils import timezone

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 6", model="HiAce", rego="FWF88G", odometer=100000, rego_expiry=today + timedelta(days=5))
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today - timedelta(days=200), status="Invoiced", odometer=80000)
        self.assertIn("Scheduled service due", [a["title"] for a in services.alerts()])
        van.off_road = True
        van.save()
        self.assertEqual([a["title"] for a in services.alerts()], ["Registration expires"])
        self.assertEqual(services.vehicle_status_badge(van), "off_road")


class TollSheetTabTests(TestCase):
    def test_tolls_tab_has_a_row_per_trip_with_weekend_and_afternoon_flags(self):
        from datetime import date, time
        from decimal import Decimal

        from . import sheets_sync
        from .models import TollStatement, TollTrip

        van = Vehicle.objects.create(make="Van 9", model="HiAce", rego="YLS91M")
        st = TollStatement.objects.create(invoice_number="X1", period_start=date(2026, 8, 29), period_end=date(2026, 9, 28), total=Decimal("9.50"))
        TollTrip.objects.create(statement=st, vehicle=van, source="tag", date=date(2026, 9, 5), time=time(14, 30), road="M5", detail="d", amount=Decimal("5.00"))  # a Saturday, after 12
        TollTrip.objects.create(statement=st, vehicle=van, source="plate", date=date(2026, 9, 7), time=time(9, 0), road="M2", detail="d", amount=Decimal("4.50"))  # a Monday morning
        header, rows = sheets_sync.TABS["Tolls"]()
        self.assertEqual(len(rows), 2)
        col = {h: i for i, h in enumerate(header)}
        sat, mon = rows
        self.assertEqual((sat[col["Day"]], sat[col["Weekend?"]], sat[col["After 12 pm?"]]), ("Sat", "Yes", "Yes"))
        self.assertEqual((mon[col["Day"]], mon[col["Weekend?"]], mon[col["After 12 pm?"]]), ("Mon", "", ""))
        self.assertIn("didn't beep", mon[col["Charged to"]])
        self.assertEqual(sheets_sync.MODEL_TABS["TollStatement"], ["Tolls"])


class DriveDownTests(TestCase):
    def test_a_revoked_drive_sign_in_does_not_break_the_tolls_page(self):
        from . import drive as drive_module
        from .models import TollStatement

        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        TollStatement.objects.create(
            invoice_number="D1", period_start=date(2026, 8, 29), period_end=date(2026, 9, 28), total=1,
            file=SimpleUploadedFile("t.pdf", b"%PDF-1.4", content_type="application/pdf"),
        )
        with mock.patch.object(drive_module, "enabled", return_value=True), mock.patch.object(drive_module, "DriveClient", side_effect=RuntimeError("invalid_grant")):
            self.assertEqual(drive_module.move_local_files(force=True), 0)
            self.assertEqual(api.get("/api/tolls/").status_code, 200)


class ServiceRetrieveTests(TestCase):
    def test_one_job_can_be_fetched_whole_for_the_edit_form(self):
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")
        job = ServiceRecord.objects.create(vehicle=van, service_type="Brake service", date=date(2026, 10, 21), status="In service", issues="squealing", notes="pads", cost=120)
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        data = api.get(f"/api/services/{job.pk}/").data
        self.assertEqual((data["issues"], data["notes"], data["vehicle"]), ("squealing", "pads", van.pk))
        self.assertEqual(api.get("/api/services/99999/").status_code, 404)


class BookedServiceBadgeTests(TestCase):
    def test_a_van_already_at_the_mechanic_is_not_due_soon(self):
        from datetime import timedelta

        from django.utils import timezone

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE", odometer=118000, rego_expiry=today + timedelta(days=400))
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today - timedelta(days=200), status="Invoiced", odometer=108000)
        self.assertEqual(services.vehicle_status_badge(van), "due_soon")  # 2,000 km to go
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today, status="In service")
        self.assertEqual(services.vehicle_status_badge(van), "ok")  # being serviced now


class ServiceDoneWithoutKmTests(TestCase):
    def test_a_finished_service_without_km_says_so_instead_of_due_soon(self):
        from datetime import timedelta

        from django.utils import timezone

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE", odometer=118000, rego_expiry=today + timedelta(days=400))
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today - timedelta(days=200), status="Invoiced", odometer=108000)
        self.assertIsNone(services.next_service_due(van)["km_missing"])
        self.assertEqual(services.vehicle_status_badge(van), "due_soon")  # 2,000 km to go
        job = ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today, status="Completed, awaiting invoice")
        due = services.next_service_due(van)
        self.assertEqual(due["km_missing"]["id"], job.pk)
        self.assertEqual(services.vehicle_status_badge(van), "ok")  # not "due soon" again
        self.assertEqual([a["title"] for a in services.alerts()], [])
        job.odometer = 118200  # once the km is typed in, the countdown moves on
        job.save()
        due = services.next_service_due(van)
        self.assertEqual((due["km_missing"], due["due_at"]), (None, 128200))


class StockTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))

    def make(self, name="Headlight bulb H4 12V", quantity=5, **extra):
        res = self.api.post("/api/stock/", {"name": name, "quantity": quantity, **extra}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def test_add_use_and_the_order_now_status(self):
        item = self.make(quantity=3)
        self.assertEqual((item["quantity"], item["order_below"], item["status"]), (3, 2, "ok"))
        used = self.api.post(f"/api/stock/{item['id']}/use/", {}, format="json").data
        self.assertEqual((used["quantity"], used["status"]), (2, "ok"))  # 2 is not below 2
        used = self.api.post(f"/api/stock/{item['id']}/use/", {}, format="json").data
        self.assertEqual((used["quantity"], used["status"]), (1, "low"))  # below 2: order now
        used = self.api.post(f"/api/stock/{item['id']}/use/", {}, format="json").data
        self.assertEqual((used["quantity"], used["status"]), (0, "out"))
        again = self.api.post(f"/api/stock/{item['id']}/use/", {}, format="json")
        self.assertEqual(again.status_code, 400)  # never goes below zero
        added = self.api.post(f"/api/stock/{item['id']}/add/", {"amount": 10}, format="json").data
        self.assertEqual((added["quantity"], added["status"]), (10, "ok"))
        moves = self.api.get(f"/api/stock/{item['id']}/moves/").data
        self.assertEqual([m["change"] for m in moves], [10, -1, -1, -1, 3])  # newest first, with the starting stock
        self.assertEqual(moves[0]["quantity_after"], 10)

    def test_name_rules_edit_and_correction(self):
        item = self.make("Wiper blades", 2, order_below=4)
        self.assertEqual(item["status"], "low")  # 2 is below 4
        self.assertEqual(self.api.post("/api/stock/", {"name": "wiper BLADES", "quantity": 1}, format="json").status_code, 400)  # no duplicates
        self.assertEqual(self.api.post("/api/stock/", {"name": "  ", "quantity": 1}, format="json").status_code, 400)
        fixed = self.api.patch(f"/api/stock/{item['id']}/", {"quantity": 9, "order_below": 3, "name": "Wiper blades (front)"}, format="json").data
        self.assertEqual((fixed["quantity"], fixed["order_below"], fixed["name"], fixed["status"]), (9, 3, "Wiper blades (front)", "ok"))
        self.assertEqual(self.api.post(f"/api/stock/{item['id']}/add/", {"amount": "x"}, format="json").status_code, 400)
        self.assertEqual(self.api.delete(f"/api/stock/{item['id']}/").status_code, 204)
        self.assertEqual(self.api.get("/api/stock/").data, [])

    def test_stock_tab_in_the_sheet_mirror(self):
        from . import sheets_sync

        self.make("AdBlue 10L", 1)
        header, rows = sheets_sync.TABS["Stock"]()
        self.assertEqual((rows[0][1], rows[0][2], rows[0][4]), ("AdBlue 10L", 1, "Order now"))
        self.assertEqual(sheets_sync.MODEL_TABS["StockItem"], ["Stock"])


class CostPerKmTests(TestCase):
    def test_km_driven_and_cost_per_km_for_the_period(self):
        from datetime import timedelta

        from django.utils import timezone

        from . import services
        from .models import FuelLog

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 4", model="HiAce", rego="YKG89N", odometer=102000)
        # Readings: 100,000 a long time ago (before the window), then 101,000 and 102,000 inside it.
        FuelLog.objects.create(vehicle=van, date=today - timedelta(days=500), litres=50, cost=100, odometer=100000)
        FuelLog.objects.create(vehicle=van, date=today - timedelta(days=60), litres=50, cost=100, odometer=101000)
        FuelLog.objects.create(vehicle=van, date=today - timedelta(days=5), litres=50, cost=100, odometer=102000)
        # A mistyped reading (10,000 instead of 101,500) is ignored.
        FuelLog.objects.create(vehicle=van, date=today - timedelta(days=30), litres=50, cost=100, odometer=10000)
        start = today - timedelta(days=330)
        # 100,000 was 500 days ago and 101,000 was 60 days ago, so on the start date (330 days ago)
        # the van was at about 100,000 + 1,000 x 170/440 = 100,386.
        self.assertEqual(services.km_driven(van, start, today), 102000 - 100386)
        only_recent = today - timedelta(days=20)
        # 101,000 was 60 days ago and 102,000 5 days ago: about 101,727 on the start date.
        self.assertEqual(services.km_driven(van, only_recent, today), 273)
        self.assertIsNone(services.km_driven(van, today + timedelta(days=1), today + timedelta(days=30)))
        # The Money table carries both figures.
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today - timedelta(days=10), status="Invoiced", cost=500, odometer=101900)
        row = [r for r in services.analytics()["runningCost"] if r["id"] == van.pk][0]
        window_start = services._month_range(None, None)[0]  # the same 12 months the charts show
        self.assertEqual(row["km"], services.km_driven(van, window_start, today))
        self.assertAlmostEqual(row["perKm"], row["total"] / row["km"], places=3)
        self.assertEqual(row["total"], 300 + 500)  # three fill-ups inside the 12 months (the 500-day-old one is outside) plus the service

class FineTests(TestCase):
    def setUp(self):
        from .models import Driver

        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.driver = Driver.objects.create(name="Sam Example")
        self.van = Vehicle.objects.create(make="Van 4", model="HiAce", rego="YKG89N", driver=self.driver)

    def post(self, **extra):
        data = {"vehicle": self.van.pk, "date": "2026-10-14", "kind": "Speeding", "amount": "277.00", **extra}
        res = self.api.post("/api/fines/", data, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def test_status_follows_naming_the_driver_then_paying(self):
        from datetime import timedelta

        from django.utils import timezone

        today = timezone.localdate()
        fine = self.post(name_driver_by=str(today + timedelta(days=6)), pay_by=str(today + timedelta(days=30)))
        self.assertEqual((fine["status"], fine["daysLeft"]), ("to_name", 6))  # the earlier deadline is the one that matters
        named = self.api.patch(f"/api/fines/{fine['id']}/", {"driver": self.driver.pk, "named_on": str(today)}, format="json").data
        self.assertEqual((named["status"], named["daysLeft"], named["driverName"]), ("to_pay", 30, "Sam Example"))
        paid = self.api.patch(f"/api/fines/{fine['id']}/", {"paid_on": str(today)}, format="json").data
        self.assertEqual((paid["status"], paid["deadline"], paid["daysLeft"]), ("paid", None, None))
        reopened = self.api.patch(f"/api/fines/{fine['id']}/", {"paid_on": None}, format="json").data
        self.assertEqual(reopened["status"], "to_pay")  # undo a paid tick by mistake

    def test_a_parking_fine_with_no_naming_date_only_needs_paying(self):
        fine = self.post(kind="Parking", amount="110", pay_by="2026-10-30")
        self.assertEqual((fine["status"], fine["deadline"]), ("to_pay", "2026-10-30"))

    def test_bad_input_and_a_van_with_fines_cannot_be_deleted(self):
        res = self.api.post("/api/fines/", {"vehicle": self.van.pk, "date": "2026-10-14", "amount": "-5"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.api.post("/api/fines/", {"vehicle": self.van.pk, "date": "0026-10-14", "amount": "5"}, format="json")
        self.assertEqual(res.status_code, 400)  # a half-typed year
        self.post()
        self.assertEqual(self.api.delete(f"/api/vehicles/{self.van.pk}/").status_code, 409)

    def test_fine_notice_goes_to_the_fines_folder_in_drive_and_fines_count_in_the_money_table(self):
        fine = self.post()
        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            photo = SimpleUploadedFile("scan.jpg", JPEG, content_type="image/jpeg")
            res = self.api.post("/api/attachments/", {"file": photo, "kind": "Fine notice", "fine": fine["id"]}, format="multipart")
            self.assertEqual(res.status_code, 201, res.data)
            meta = fake.files[Attachment.objects.get().drive_file_id][0]
            self.assertEqual(fake.path(meta["parents"][0]), f"Fines/{self.van}")
            self.assertRegex(Attachment.objects.get().original_name, r"^FIN-.+-14102026\.jpg$")
        self.assertEqual(len(self.api.get("/api/attachments/", {"fine": fine["id"]}).data), 1)
        self.assertEqual(self.api.get("/api/fines/").data[0]["noticeCount"], 1)
        from . import services

        self.post(date=str(__import__("django").utils.timezone.localdate()), amount="100.00")
        row = [r for r in services.analytics()["runningCost"] if r["id"] == self.van.pk][0]
        self.assertEqual((row["fines"], row["total"]), (377.0, 377.0))  # both fines are inside the last 12 months

    def test_fines_tab_in_the_sheet_mirror(self):
        from . import sheets_sync

        self.post(reference="INF-123")
        header, rows = sheets_sync.TABS["Fines"]()
        self.assertEqual((rows[0][2], rows[0][6], rows[0][13], rows[0][14]), ("Van 4", "Speeding", "To pay", "INF-123"))
        self.assertEqual(sheets_sync.MODEL_TABS["Fine"], ["Fines"])


class IncidentLinkedToServiceTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")
        self.today = __import__("django").utils.timezone.localdate()

    def test_a_job_entered_as_an_incident_and_a_service_counts_once_when_linked(self):
        from . import services

        incident = Incident.objects.create(vehicle=self.van, incident_type="Breakdown", date=self.today, severity="Minor", cost=400, status="Resolved", resolution="New tyre")
        job = ServiceRecord.objects.create(vehicle=self.van, service_type="Tyre replacement", date=self.today, status="Invoiced", cost=400)
        row = lambda: [r for r in services.analytics()["runningCost"] if r["id"] == self.van.pk][0]
        self.assertEqual(row()["maintenance"], 800)  # entered twice and not linked: counted twice
        res = self.api.patch(f"/api/incidents/{incident.pk}/", {"vehicle": self.van.pk, "incident_type": "Breakdown", "date": str(self.today), "severity": "Minor", "status": "Resolved", "resolution": "New tyre", "cost": "400", "fixed_by_service": job.pk}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["fixedByLabel"], f"Tyre replacement {self.today:%d-%m-%Y}")
        self.assertEqual(row()["maintenance"], 400)  # linked: the service's price only
        data = services.analytics()
        self.assertEqual((data["totalSpend"], data["openIncidentCost"]), (400, 0))
        full = {"vehicle": self.van.pk, "incident_type": "Breakdown", "date": str(self.today), "severity": "Minor", "status": "Resolved", "resolution": "New tyre", "cost": "400"}
        res = self.api.patch(f"/api/incidents/{incident.pk}/", {**full, "fixed_by_service": None}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(row()["maintenance"], 800)  # unlinking brings the incident's cost back

    def test_the_service_job_must_be_for_the_same_van(self):
        other = Vehicle.objects.create(make="Van 5", model="HiAce", rego="YNU05R")
        job = ServiceRecord.objects.create(vehicle=other, service_type="Tyre replacement", date=self.today, status="Invoiced", cost=400)
        res = self.api.post("/api/incidents/", {"vehicle": self.van.pk, "incident_type": "Breakdown", "date": str(self.today), "severity": "Minor", "fixed_by_service": job.pk}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("fixed_by_service", res.data)


class OtherStationTests(TestCase):
    def test_a_fill_up_at_another_station_is_flagged_but_the_usual_one_and_hand_logged_are_not(self):
        from datetime import date

        from . import services
        from .models import FuelLog

        van = Vehicle.objects.create(make="Van 4", model="HiAce", rego="YKG89N")
        base = dict(vehicle=van, litres=40, cost=80, odometer=1000)
        FuelLog.objects.create(date=date(2026, 10, 12), notes="Metro Petroleum Sydenham · imported from fuel statement 14-10-2026", statement=date(2026, 10, 14), **base)
        FuelLog.objects.create(date=date(2026, 10, 13), notes="METRO PETROLEUM  SYDENHAM · imported from fuel statement 14-10-2026", statement=date(2026, 10, 14), **{**base, "odometer": 1400})
        FuelLog.objects.create(date=date(2026, 10, 9), notes="Shell Mascot · imported from fuel statement 14-10-2026", statement=date(2026, 10, 14), **{**base, "odometer": 900})
        FuelLog.objects.create(date=date(2026, 10, 8), notes="topped up at the depot", **{**base, "odometer": 800})  # logged by hand: no station known
        flags = [f for f in services.fuel_insights(FuelLog.objects.all())["fuelFlags"] if f["kind"] == "Other station"]
        self.assertEqual([(f["date"], f["text"]) for f in flags], [("2026-10-09", "40.00 L at Shell Mascot, not Metro Petroleum Sydenham")])
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        rows = {r["date"]: r["otherStation"] for r in api.get("/api/fuel-logs/", {"page_size": 50}).data["results"]}
        self.assertEqual(rows, {"2026-10-12": False, "2026-10-13": False, "2026-10-09": True, "2026-10-08": False})


class BatteryReplacementTests(TestCase):
    def test_battery_replacement_can_be_logged_as_a_service(self):
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")
        res = api.post("/api/services/", {"vehicle": van.pk, "service_type": "Battery replacement", "date": "2026-11-09", "status": "Invoiced", "cost": "220"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(api.get("/api/services/", {"service_type": "Battery replacement"}).data["results"][0]["service_type"], "Battery replacement")


class PhonePhotoNameTests(TestCase):
    """Phones give pictures odd or missing extensions; any picture is accepted."""

    def test_pictures_with_unusual_names_upload_and_non_pictures_are_still_refused(self):
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")
        incident = Incident.objects.create(vehicle=van, incident_type="Damage", date=date(2026, 11, 11), severity="Minor")

        def up(name, ctype, content=JPEG):
            return api.post("/api/attachments/", {"file": SimpleUploadedFile(name, content, content_type=ctype), "kind": "Issue photo", "incident": incident.pk}, format="multipart")

        with mock.patch.object(drive, "enabled", return_value=False):
            for name, ctype in (("IMG_1.JPG", "image/jpeg"), ("photo.heif", "image/heif"), ("pic.jfif", "image/jpeg"), ("image", "image/jpeg"), ("blob", "image/png"), ("x.avif", "image/avif")):
                self.assertEqual(up(name, ctype).status_code, 201, name)
            names = sorted(a.original_name for a in Attachment.objects.all())
            self.assertIn("image.jpg", names)  # a missing extension is filled in from the picture type
            self.assertIn("blob.png", names)
            # A HEIC picked on Windows has no known type (the browser sends "application/octet-stream").
            self.assertEqual(up("IMG_0123.HEIC", "application/octet-stream").status_code, 201)
            self.assertEqual(up("IMG_0124.heic", "").status_code, 201)
            refused = up("virus.exe", "application/octet-stream", b"MZ")
            self.assertEqual(refused.status_code, 400)  # a program is still refused
            self.assertIn("virus.exe", refused.data["detail"])  # and the message names the file and its type
            self.assertEqual(up("notes.txt", "text/plain", b"hi").status_code, 201)  # text is a document type


class IncidentInvoiceFilesTests(TestCase):
    def test_an_invoice_attached_to_an_incident_is_kept_in_drive_documents_and_counted(self):
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")
        incident = Incident.objects.create(vehicle=van, incident_type="Breakdown", date=date(2026, 11, 15), severity="Minor", status="Resolved", resolution="New tyre")
        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            for name, ctype, body in (("invoice.pdf", "application/pdf", b"%PDF-1.4 inv"), ("IMG_9.HEIC", "image/heic", JPEG)):
                res = api.post("/api/attachments/", {"file": SimpleUploadedFile(name, body, content_type=ctype), "kind": "Invoice", "incident": incident.pk}, format="multipart")
                self.assertEqual(res.status_code, 201, res.data)
            metas = [m for m, _ in fake.files.values()]
            self.assertTrue(all(fake.path(m["parents"][0]) == f"Documents/{van}" for m in metas))
            self.assertTrue(all(m["name"].startswith(f"DOC-{drive.van_code(van)}-") for m in metas))
        # the damage photo strip is separate: only invoices and other files are counted
        Attachment.objects.create(vehicle=van, incident=incident, kind=ISSUE_PHOTO, original_name="damage.jpg")
        row = api.get("/api/incidents/").data["results"][0]
        self.assertEqual(row["fileCount"], 2)
        listed = api.get("/api/attachments/", {"incident": incident.pk}).data
        self.assertEqual(sorted(d["kind"] for d in listed), ["Invoice", "Invoice", "Issue photo"])


class HealthLineTests(TestCase):
    """The amber line on Home: only when Drive is disconnected or backups stopped."""

    def setUp(self):
        from . import health

        self.health = health
        health._drive_cache.update(at=0.0, reason=None)  # forget any earlier check
        self.van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE")

    def log(self, lines):
        import pathlib

        path = pathlib.Path(tempfile.mkdtemp()) / "backup.log"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_drive_down_with_files_waiting_names_the_count_and_the_last_drive_copy(self):
        from datetime import date

        Attachment.objects.create(vehicle=self.van, kind="Invoice", original_name="a.pdf", size=1, file="attachments/x/a.pdf")
        Attachment.objects.create(vehicle=self.van, kind="Invoice", original_name="b.pdf", size=1, file="attachments/x/b.pdf")
        log = self.log(["2026-11-12 20:00:03  BACKUP-2026-11-12.dump: 24 tables, 310 KB. Copied to Google Drive (Backups)."])
        with mock.patch.object(drive, "enabled", return_value=False):
            lines = self.health.problems(today=date(2026, 11, 13), log_path=log)
        self.assertEqual([p["kind"] for p in lines], ["drive"])
        self.assertEqual(lines[0]["text"], "Google Drive isn't connected: 2 files are waiting on this PC. Last backup copied to Drive: 12-11-2026.")

    def test_all_well_is_silent_and_a_stopped_backup_is_called_out(self):
        from datetime import date

        fresh = self.log(["2026-11-18 20:00:03  BACKUP-2026-11-18.dump: 24 tables, 310 KB. Copied to Google Drive (Backups)."])
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "_get_credentials", return_value=object()):
            self.assertEqual(self.health.problems(today=date(2026, 11, 19), log_path=fresh), [])
            stale = self.log(["2026-11-12 20:00:03  BACKUP-2026-11-12.dump: 24 tables, 310 KB. Copied to Google Drive (Backups)."])
            lines = self.health.problems(today=date(2026, 11, 19), log_path=stale)
            self.assertEqual([p["text"] for p in lines], ["Backup problem. Last good backup: 12-11-2026 (7 days ago)."])
            failed = self.log(["2026-11-18 20:00:03  FAILED: pg_dump failed: connection refused"])
            self.assertIn("the last run failed", self.health.problems(today=date(2026, 11, 19), log_path=failed)[0]["text"])
            # saved here but never reaching Drive
            local_only = self.log(["2026-11-18 20:00:03  BACKUP-2026-11-18.dump: 24 tables, 310 KB. Saved on this computer only: Google Drive isn't connected."])
            self.assertIn("not copied to Google Drive", self.health.problems(today=date(2026, 11, 19), log_path=local_only)[0]["text"])

    def test_an_expired_sign_in_is_reported_and_the_pc_without_backups_set_up_is_not_nagged(self):
        from datetime import date
        import pathlib

        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "_get_credentials", side_effect=RuntimeError("invalid_grant")):
            lines = self.health.problems(today=date(2026, 11, 19), log_path=pathlib.Path(tempfile.mkdtemp()) / "nothing.log")
        self.assertEqual([p["text"] for p in lines], ["Google Drive sign-in has expired."])  # no backup log here: no backup nag

    def test_the_health_endpoint_returns_the_lines(self):
        api = APIClient()
        api.force_authenticate(get_user_model().objects.create_user("office"))
        with mock.patch.object(drive, "enabled", return_value=False):
            data = api.get("/api/health/").data
        self.assertTrue(any(p["kind"] == "drive" for p in data["problems"]))


FUEL_TEXT = "\n".join([
    "METRO PETROLEUM CARD",
    "VEHICLE REPORT AND STATEMENT TO 08 SEP 26",
    "Vehicle\tCard No.\teGrant\tDate\tSupplier\tABN\tOur Ref\tCust Ref\tOdometer\tProduct\tLitres\tNett\tGST\tGross",
    "",
    "AAA111 HIACE\t1111 2222",
    "\t\t\t10/08/2026\tMETRO SYDENHAM\t99610577896\t1\tAAA111\t182000\tDIESEL\t40.00\t80.00\t8.00\t88.00",
    "\t\t\t07/09/2026\tMETRO SYDENHAM\t99610577896\t2\tAAA111\t183361\tDIESEL\t30.00\t60.00\t6.00\t66.00",
    "BBB222 HIACE\t3333 4444",
    "\t\t\t04/09/2026\tMETRO SYDENHAM\t99610577896\t3\tBBB222\t56101\tDIESEL\t35.00\t70.00\t7.00\t77.00",
    "CCC333 HIACE\t5555 6666",
    "\t\t\t10/08/2026\tMETRO SYDENHAM\t99610577896\t4\tCCC333\t100000\tDIESEL\t35.00\t70.00\t7.00\t77.00",
    "\t\t\t05/09/2026\tMETRO SYDENHAM\t99610577896\t5\tCCC333\t2000000\tDIESEL\t35.00\t70.00\t7.00\t77.00",
    "\t\t\t07/09/2026\tMETRO SYDENHAM\t99610577896\t6\tCCC333\t\tDIESEL\t20.00\t40.00\t4.00\t44.00",
    "DDD444 HIACE\t7777 8888",
    "\t\t\t05/09/2026\tMETRO SYDENHAM\t99610577896\t7\tDDD444\t\tDIESEL\t20.00\t40.00\t4.00\t44.00",
    "EEE555 HIACE\t9999 0000",
    "\t\t\t05/09/2026\tMETRO SYDENHAM\t99610577896\t8\tEEE555\t150000\tDIESEL\t20.00\t40.00\t4.00\t44.00",
])


class FuelStatementOdometerTests(TestCase):
    """A fuel statement moves each van's km to its newest believable reading,
    and the next-service reminder (last service km + interval) follows it."""

    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        # Van A: 188,000 is a guess typed when a service was booked. Its last real service was at 175,000.
        self.a = Vehicle.objects.create(make="Van 1", model="HiAce", rego="AAA111", odometer=188000, service_interval_km=10000)
        ServiceRecord.objects.create(vehicle=self.a, service_type="Scheduled service", date=date(2026, 8, 1), odometer=175000, status="Invoiced")
        ServiceRecord.objects.create(vehicle=self.a, service_type="Scheduled service", date=date(2026, 10, 7), odometer=188000, status="Booked")
        # Van B: serviced on 30-09 at 61,218, after its last fill-up (56,101 on 04-09), so the service km is the newest reading.
        self.b = Vehicle.objects.create(make="Van 2", model="HiAce", rego="BBB222", odometer=61218, service_interval_km=10000)
        ServiceRecord.objects.create(vehicle=self.b, service_type="Scheduled service", date=date(2026, 9, 30), odometer=61218, status="Invoiced")
        # Van C: a typo reading and a latest fill-up with no km at all.
        self.c = Vehicle.objects.create(make="Van 3", model="HiAce", rego="CCC333", odometer=90000, service_interval_km=10000)
        # Van D: nobody ever types the km at the pump. Van E: a reading 100,000 km above its last service.
        self.d = Vehicle.objects.create(make="Van 4", model="HiAce", rego="DDD444", odometer=40000, service_interval_km=10000)
        self.e = Vehicle.objects.create(make="Van 5", model="HiAce", rego="EEE555", odometer=50000, service_interval_km=10000)
        ServiceRecord.objects.create(vehicle=self.e, service_type="Scheduled service", date=date(2026, 8, 1), odometer=50000, status="Invoiced")

    def upload(self, **extra):
        file = SimpleUploadedFile("MPDATA080926.TXT", FUEL_TEXT.encode(), content_type="text/plain")
        return self.api.post("/api/fuel-import/", {"file": file, **extra}, format="multipart")

    def test_preview_says_what_each_vans_km_will_become(self):
        cards = {c["label"].split()[0]: c["odometer"] for c in self.upload().data["cards"]}
        self.assertEqual({k: cards["AAA111"][k] for k in ("before", "after", "date", "changed", "lower")},
                         {"before": 188000, "after": 183361, "date": "2026-09-07", "changed": True, "lower": True})
        self.assertFalse(cards["BBB222"]["changed"])  # the service at 61,218 is newer than the fill-up
        self.assertEqual((cards["CCC333"]["after"], cards["CCC333"]["changed"]), (100000, True))  # the 2,000,000 typo is ignored

    def test_import_updates_km_and_the_next_service_reminder(self):
        from . import services

        before = services.next_service_due(self.a)["km_left"]
        assignments = json.dumps({"1111 2222": self.a.pk, "3333 4444": self.b.pk, "5555 6666": self.c.pk, "7777 8888": self.d.pk, "9999 0000": self.e.pk})
        result = self.upload(assignments=assignments).data
        self.assertEqual(sorted((o["label"], o["before"], o["after"]) for o in result["odometers"]),
                         [("Van 1", 188000, 183361), ("Van 3", 90000, 100000)])
        for v in (self.a, self.b, self.c, self.d, self.e):
            v.refresh_from_db()
        self.assertEqual((self.a.odometer, self.b.odometer, self.c.odometer), (183361, 61218, 100000))
        self.assertEqual((self.d.odometer, self.e.odometer), (40000, 50000))  # nothing usable on the statement: left alone
        # Van A: last service at 175,000 + 10,000 = due at 185,000, so 1,639 km to go. With the guessed km it looked 3,000 km overdue.
        self.assertEqual((before, services.next_service_due(self.a)["km_left"]), (-3000, 1639))
        # Van B: its own last service km (61,218) is what the reminder counts from.
        self.assertEqual(services.next_service_due(self.b), {"due_at": 71218, "km_left": 10000, "booked": None, "km_missing": None, "snoozed_until": None})

    def test_anything_odd_about_the_km_is_flagged(self):
        flags = {c["label"].split()[0]: [(f[0], f[1]) for f in c["odometer"]["flags"]] for c in self.upload().data["cards"]}
        text = lambda key: " | ".join(x[1] for x in flags[key])
        self.assertEqual(flags["BBB222"], [])  # a clean van has no flags
        self.assertIn("lower than the km in the app", text("AAA111"))
        self.assertIn("1 km reading on this statement looked wrong", text("CCC333"))
        self.assertIn("km is from 10-08-2026, but it was last filled up on 07-09-2026", text("CCC333"))  # Van 3's newest fill-up has no km
        self.assertIn("No km was typed at the pump", text("DDD444"))
        self.assertEqual(flags["EEE555"][0][0], "red")  # 150,000 km in 35 days can't be right
        self.assertIn("Every km reading on this statement looks wrong", text("EEE555"))
        # after importing, the same warnings come back in the result
        assignments = json.dumps({"1111 2222": self.a.pk, "7777 8888": self.d.pk, "9999 0000": self.e.pk})
        result = self.upload(assignments=assignments).data
        self.assertEqual(sorted(f["label"] for f in result["odometerFlags"]), ["Van 1", "Van 4", "Van 5"])
        self.e.refresh_from_db()
        self.assertEqual(self.e.odometer, 50000)

    def test_each_van_says_when_its_km_was_last_confirmed(self):
        from .serializers import VehicleSerializer

        asof = {v["rego"]: v["odometerAsOf"] for v in VehicleSerializer(Vehicle.objects.all(), many=True).data}
        self.assertEqual(asof["BBB222"], "2026-09-30")  # the service at 61,218
        self.assertEqual(asof["AAA111"], "2026-08-01")  # the 188,000 on the booked job is only a guess, so the last real reading counts
        self.assertIsNone(asof["DDD444"])  # nothing but a number typed in by hand



class VanMonthsTests(TestCase):
    """Reports: each van's fuel and tolls, month by month."""

    def test_each_van_month_by_month(self):
        from datetime import time, timedelta

        from django.utils import timezone

        from . import services
        from .models import FuelLog, TollStatement, TollTrip

        today = timezone.localdate()
        last_day_of_last_month = today.replace(day=1) - timedelta(days=1)
        van = Vehicle.objects.create(make="Van 1", model="HiAce", rego="AAA111")
        FuelLog.objects.create(vehicle=van, date=today, litres=50, cost=100, product="")  # diesel
        FuelLog.objects.create(vehicle=van, date=today, litres=0, cost=10, product="Card fee")  # a card charge: dollars, no litres
        FuelLog.objects.create(vehicle=van, date=last_day_of_last_month, litres=30, cost=60, product="")
        st = TollStatement.objects.create(invoice_number="9", period_start=last_day_of_last_month, period_end=today, total=0)
        for day, amount, fee in ((today, "5.00", False), (today, "0.55", True), (last_day_of_last_month, "3.00", False)):
            TollTrip.objects.create(statement=st, vehicle=van, source="tag", date=day, time=time(8, 0), road="WestConnex", detail="Church St", amount=amount, is_fee=fee)

        data = services.analytics()["vanMonths"]
        this_key, last_key = today.strftime("%Y-%m"), last_day_of_last_month.strftime("%Y-%m")
        self.assertEqual([m["key"] for m in data["months"]][-2:], [last_key, this_key])
        fuel = data["fuel"][0]
        self.assertEqual((fuel["label"], fuel["months"][this_key], fuel["months"][last_key]), ("Van 1", {"cost": 110.0, "litres": 50.0}, {"cost": 60.0, "litres": 30.0}))
        self.assertEqual(fuel["total"], {"cost": 170.0, "litres": 80.0})
        toll = data["tolls"][0]
        self.assertEqual((toll["months"][this_key], toll["months"][last_key]), ({"cost": 5.55, "trips": 1.0}, {"cost": 3.0, "trips": 1.0}))
        self.assertEqual(toll["total"], {"cost": 8.55, "trips": 2.0})


class FuelStatementPeriodTests(TestCase):
    """Fuel statements overlap by a day (late-posted fill-ups). Each statement shows exactly its own lines."""

    HEADER = "Vehicle\tCard No.\teGrant\tDate\tSupplier\tABN\tOur Ref\tCust Ref\tOdometer\tProduct\tLitres\tNett\tGST\tGross"
    ROW = "\t\t\t{d}\tMETRO SYDENHAM\t99610577896\t{n}\tAAA111\t{odo}\tDIESEL\t{l}\t0.00\t0.00\t{c}"

    def setUp(self):
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van = Vehicle.objects.create(make="Van 1", model="HiAce", rego="AAA111")

    def statement(self, to, rows):
        text = "\n".join(["METRO PETROLEUM CARD", f"VEHICLE REPORT AND STATEMENT TO {to}", self.HEADER, "", "AAA111 HIACE\t1111 2222"] + rows)
        file = SimpleUploadedFile("MPDATA.TXT", text.encode(), content_type="text/plain")
        res = self.api.post("/api/fuel-import/", {"file": file, "assignments": json.dumps({"1111 2222": self.van.pk})}, format="multipart")
        self.assertEqual(res.status_code, 201)

    def test_a_statement_shows_exactly_its_own_lines(self):
        from .models import FuelLog

        self.statement("08 SEP 26", [self.ROW.format(d="10/08/2026", n=1, odo=182000, l="40.00", c="88.00"), self.ROW.format(d="07/09/2026", n=2, odo=183361, l="30.00", c="66.00")])
        FuelLog.objects.create(vehicle=self.van, date=date(2026, 9, 20), litres=10, cost=30)  # logged by hand between the two statements
        # The next statement lists a fill-up dated 08-09, the day the last one ended.
        self.statement("08 OCT 26", [self.ROW.format(d="08/09/2026", n=3, odo=183500, l="20.00", c="50.00"), self.ROW.format(d="05/10/2026", n=4, odo=184000, l="30.00", c="60.00")])

        listed = self.api.get("/api/fuel-statements/").data
        self.assertEqual([(str(s["date"]), s["lines"], float(s["total"])) for s in listed], [("2026-10-08", 2, 110.0), ("2026-09-08", 2, 154.0)])

        def costs(statement):
            rows = self.api.get("/api/fuel-logs/", {"statement": statement, "page_size": 100}).data["results"]
            return sorted(float(r["cost"]) for r in rows)

        self.assertEqual(costs("2026-09-08"), [66.0, 88.0])  # not the 50.00 dated 08-09
        self.assertEqual(costs("2026-10-08"), [30.0, 50.0, 60.0])  # its own two lines, plus the one logged by hand in between


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class DriverDetailsTests(TestCase):
    """Licence details, the expiry warning, licence photos and the Sheet's Drivers tab."""

    def setUp(self):
        from datetime import timedelta

        from .models import Driver

        self.Driver, self.days = Driver, lambda n: timezone.localdate() + timedelta(days=n)
        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.driver = Driver.objects.create(name="Sam Example", phone="0400 000 001")
        self.fake = FakeDrive()

    def photo(self, name="licence.jpg"):
        return SimpleUploadedFile(name, JPEG, content_type="image/jpeg")

    def test_licence_details_are_saved_and_the_warning_starts_30_days_out(self):
        res = self.api.patch(f"/api/drivers/{self.driver.pk}/", {
            "date_of_birth": "1990-05-04", "date_joined": "2022-03-12", "licence_number": "1234 5678",
            "licence_class": "C", "licence_state": "NSW", "licence_expiry": self.days(45).isoformat(),
            "demerit_points": 3, "points_checked": self.days(-10).isoformat(),
        }, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.data["licenceStatus"], res.data["licenceDaysLeft"], res.data["demerit_points"]), ("ok", 45, 3))
        for days, status in ((29, "due_soon"), (0, "due_soon"), (-1, "expired")):
            res = self.api.patch(f"/api/drivers/{self.driver.pk}/", {"licence_expiry": self.days(days).isoformat()}, format="json")
            self.assertEqual((res.data["licenceStatus"], res.data["licenceDaysLeft"]), (status, days))
        res = self.api.patch(f"/api/drivers/{self.driver.pk}/", {"licence_expiry": None}, format="json")
        self.assertEqual(res.data["licenceStatus"], "")

    def test_a_half_typed_year_or_silly_points_are_refused(self):
        for bad in ({"licence_expiry": "0002-05-04"}, {"date_of_birth": self.days(1).isoformat()}, {"demerit_points": 99}):
            self.assertEqual(self.api.patch(f"/api/drivers/{self.driver.pk}/", bad, format="json").status_code, 400)

    def test_licence_photo_goes_to_the_drivers_drive_folder_and_is_binned_when_removed(self):
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=self.fake):
            first = self.api.post("/api/driver-files/", {"file": self.photo(), "driver": self.driver.pk}, format="multipart")
            second = self.api.post("/api/driver-files/", {"file": self.photo("back.jpg"), "driver": self.driver.pk}, format="multipart")
            self.assertEqual((first.status_code, second.status_code), (201, 201))
            self.assertEqual([first.data["original_name"], second.data["original_name"]], ["Sam Example - licence.jpg", "Sam Example - licence (2).jpg"])
            meta = self.fake.files[self.driver.files.first().drive_file_id][0]
            self.assertEqual(self.fake.path(meta["parents"][0]), "Licences/Sam Example")
            self.assertEqual(len(self.api.get("/api/driver-files/", {"driver": self.driver.pk}).data), 2)
            self.assertEqual(self.api.get(first.data["url"]).content, JPEG)
            self.assertEqual(self.api.delete(f"/api/driver-files/{first.data['id']}/").status_code, 204)
            self.assertEqual(len(self.fake.trashed), 1)
            # Removing the driver bins what is left.
            self.assertEqual(self.api.delete(f"/api/drivers/{self.driver.pk}/").status_code, 204)
            self.assertEqual(len(self.fake.trashed), 2)

    def test_front_and_back_download_as_one_pdf_page(self):
        import io

        from PIL import Image
        from pypdf import PdfReader

        def png(color):
            buf = io.BytesIO()
            Image.new("RGB", (600, 380), color).save(buf, format="PNG")
            return SimpleUploadedFile("lic.png", buf.getvalue(), content_type="image/png")

        with mock.patch.object(drive, "enabled", return_value=False):
            self.assertEqual(self.api.get("/api/driver-files/combined/", {"driver": self.driver.pk}).status_code, 400)  # nothing yet
            for color in ("red", "blue"):
                self.api.post("/api/driver-files/", {"file": png(color), "driver": self.driver.pk}, format="multipart")
            res = self.api.get("/api/driver-files/combined/", {"driver": self.driver.pk})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertIn("Sam Example - licence.pdf", res["Content-Disposition"])
        self.assertEqual(len(PdfReader(io.BytesIO(res.content)).pages), 1)

    def test_adding_a_licence_photo_bumps_the_drivers_updated_time(self):
        from datetime import timedelta

        from .models import Driver

        old = timezone.now() - timedelta(days=30)
        Driver.objects.filter(pk=self.driver.pk).update(updated_at=old)
        with mock.patch.object(drive, "enabled", return_value=False):
            self.api.post("/api/driver-files/", {"file": self.photo(), "driver": self.driver.pk}, format="multipart")
        data = [d for d in self.api.get("/api/drivers/").data if d["id"] == self.driver.pk][0]
        self.assertIn("updated_at", data)
        self.driver.refresh_from_db()
        self.assertGreater(self.driver.updated_at, old + timedelta(days=29))

    def test_one_file_with_both_sides_downloads_as_it_is_or_on_one_page(self):
        import io

        from PIL import Image
        from pypdf import PdfReader

        def png():
            buf = io.BytesIO()
            Image.new("RGB", (800, 500), "green").save(buf, format="PNG")
            return SimpleUploadedFile("both.png", buf.getvalue(), content_type="image/png")

        with mock.patch.object(drive, "enabled", return_value=False):
            def post(upload):
                return self.api.post("/api/driver-files/", {"file": upload, "driver": self.driver.pk}, format="multipart")

            def listed():
                return [d for d in self.api.get("/api/drivers/").data if d["id"] == self.driver.pk][0]

            self.assertEqual((listed()["licenceFileCount"], listed()["licenceDownload"]), (0, ""))
            # A Word file is accepted and handed back unchanged.
            docx = b"PK-fake-word"
            self.assertEqual(post(SimpleUploadedFile("licence.docx", docx, content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")).status_code, 201)
            self.assertEqual(listed()["licenceDownload"], "word")
            res = self.api.get("/api/driver-files/combined/", {"driver": self.driver.pk})
            self.assertEqual((res.status_code, res.content), (200, docx))
            self.assertIn("Sam Example - licence.docx", res["Content-Disposition"])
            # A PDF scan is handed back unchanged and wins over Word.
            post(SimpleUploadedFile("scan.pdf", b"%PDF-1.4 scan", content_type="application/pdf"))
            self.assertEqual(listed()["licenceDownload"], "pdf")
            self.assertEqual(self.api.get("/api/driver-files/combined/", {"driver": self.driver.pk}).content, b"%PDF-1.4 scan")
            # One photo goes on its own page.
            post(png())
            self.assertEqual((listed()["licenceFileCount"], listed()["licenceDownload"]), (3, "combined"))
            res = self.api.get("/api/driver-files/combined/", {"driver": self.driver.pk})
            self.assertEqual(len(PdfReader(io.BytesIO(res.content)).pages), 1)

    def test_without_drive_the_photo_waits_on_disk_then_moves(self):
        from .models import DriverFile

        with mock.patch.object(drive, "enabled", return_value=False):
            res = self.api.post("/api/driver-files/", {"file": self.photo(), "driver": self.driver.pk}, format="multipart")
            self.assertEqual(res.status_code, 201)
            self.assertEqual(self.api.post("/api/driver-files/", {"file": SimpleUploadedFile("x.exe", b"x"), "driver": self.driver.pk}, format="multipart").status_code, 400)
        saved = DriverFile.objects.get()
        self.assertTrue(saved.file and not saved.drive_file_id)
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=self.fake):
            self.assertEqual(drive.move_local_files(force=True), 1)
        saved.refresh_from_db()
        self.assertTrue(saved.drive_file_id and not saved.file)

    def test_licence_photos_need_a_login(self):
        with mock.patch.object(drive, "enabled", return_value=False):
            res = self.api.post("/api/driver-files/", {"file": self.photo(), "driver": self.driver.pk}, format="multipart")
        anonymous = APIClient()
        self.assertIn(anonymous.get(res.data["url"]).status_code, (401, 403))
        self.assertIn(anonymous.get("/api/drivers/").status_code, (401, 403))

    def test_sheet_gets_a_drivers_tab(self):
        from . import sheets_sync

        van = Vehicle.objects.create(make="Van 4", model="HiAce", rego="YKG89N", driver=self.driver)
        self.Driver.objects.filter(pk=self.driver.pk).update(licence_number="1234 5678", licence_class="C", licence_state="NSW", licence_expiry=date(2026, 11, 18), demerit_points=3)
        header, rows = sheets_sync.TABS["Drivers"]()
        row = dict(zip(header, rows[0]))
        self.assertEqual((row["Name"], row["Licence number"], row["Licence expiry"], row["Demerit points"], row["Usual van"], row["Still driving for us"]),
                         ("Sam Example", "1234 5678", "18-11-2026", "3", str(van), "Yes"))
        self.assertIn("Drivers", sheets_sync.MODEL_TABS["Driver"])
        self.assertIn("Drivers", sheets_sync.MODEL_TABS["Vehicle"])  # changing a van's usual driver refreshes it


class WeekendFillUpTests(TestCase):
    def test_a_fill_up_on_a_saturday_or_sunday_is_worth_checking_but_a_card_fee_is_not(self):
        from decimal import Decimal

        from . import services
        from .models import FuelLog

        van = Vehicle.objects.create(make="Van 9", model="HiAce", rego="YLS91M")
        for day, product in ((date(2026, 10, 9), "Diesel"), (date(2026, 10, 10), "Diesel"), (date(2026, 10, 11), ""), (date(2026, 10, 11), "Card fee")):
            FuelLog.objects.create(vehicle=van, date=day, litres=Decimal("40"), cost=Decimal("90"), product=product, odometer=1000)
        weekend = [f for f in services.fuel_insights(FuelLog.objects.all())["fuelFlags"] if f["kind"] == "Weekend fill-up"]
        self.assertEqual([(f["date"], f["text"]) for f in weekend], [("2026-10-11", "40.00 L on a Sunday"), ("2026-10-10", "40.00 L on a Saturday")])


class DatabaseBackupTests(TestCase):
    """The nightly backup keeps the last 7 days plus one a week for 4 weeks, and
    never clears old copies unless today's copy was made."""

    def run_backup(self, fake, dump):
        from . import backup

        folder = tempfile.mkdtemp()
        with mock.patch.object(backup, "local_folder", return_value=backup.Path(folder)), \
             mock.patch.object(backup, "dump_database", side_effect=dump), \
             mock.patch.object(drive, "enabled", return_value=True), \
             mock.patch.object(drive, "DriveClient", return_value=fake):
            return backup, backup.run()

    def drive_with_old_copies(self):
        from datetime import timedelta

        from . import backup as backup_module

        fake = FakeDrive()
        folder_id = fake.get_or_create_folder("Backups", "root-folder")
        fake.list_files = lambda fid: [
            # Names are built from today's date, so the test never goes stale as the calendar moves on.
            {"id": "old", "name": backup_module.backup_name(timezone.localdate() - timedelta(days=40)), "createdTime": (timezone.now() - timedelta(days=40)).isoformat()},
            {"id": "recent", "name": backup_module.backup_name(timezone.localdate() - timedelta(days=4)), "createdTime": (timezone.now() - timedelta(days=4)).isoformat()},
            {"id": "notours", "name": "holiday.jpg", "createdTime": (timezone.now() - timedelta(days=400)).isoformat()},
        ] if fid == folder_id else []
        fake.trash = fake.trashed.append
        return fake

    def test_the_keep_rule_is_seven_daily_then_one_a_week(self):
        from datetime import date, timedelta

        from . import backup

        today = date(2026, 10, 14)
        items = [(i, today - timedelta(days=i)) for i in range(1, 45)]  # one backup for each of the last 44 days
        kept = sorted(set(k for k, _ in items) - set(backup.to_remove(items, today)))
        self.assertEqual(kept[:6], [1, 2, 3, 4, 5, 6])  # with today's, that is the last 7 days
        weekly = kept[6:]
        self.assertEqual(len(weekly), 4)  # one for each of the 4 weeks before
        self.assertTrue(all(7 <= k < 35 for k in weekly))
        self.assertEqual(backup.date_from_name("BACKUP-14102026.dump"), date(2026, 10, 14))  # older name style still read
        self.assertEqual(backup.date_from_name("BACKUP-2026-10-14.dump"), date(2026, 10, 14))
        self.assertEqual(backup.backup_name(date(2026, 10, 4)), "BACKUP-2026-10-04.dump")

    def test_todays_copy_goes_to_drive_and_only_copies_past_the_keep_rule_are_binned(self):
        fake = self.drive_with_old_copies()

        def dump(dest):
            dest.write_bytes(b"x" * 2048)
            return 24

        backup, message = self.run_backup(fake, dump)
        (meta, content), = fake.files.values()
        self.assertEqual((meta["name"], len(content)), (backup.backup_name(), 2048))
        self.assertEqual(fake.path(meta["parents"][0]), "Backups")
        self.assertEqual(fake.trashed, ["old"])
        self.assertIn("24 tables", message)

    def test_a_failed_backup_removes_nothing(self):
        from . import backup as backup_module

        fake = self.drive_with_old_copies()

        def dump(dest):
            raise backup_module.BackupError("pg_dump failed")

        with self.assertRaises(backup_module.BackupError):
            self.run_backup(fake, dump)
        self.assertEqual((fake.trashed, fake.files), ([], {}))


class FuelStatementFileTests(FuelStatementPeriodTests):
    """The imported TXT and the statement's PDF are kept in Drive's Fuel folder."""

    ROWS = [FuelStatementPeriodTests.ROW.format(d="07/09/2026", n=2, odo=183361, l="30.00", c="66.00")]

    def pdf(self, content=b"%PDF-1.4 fuel"):
        return SimpleUploadedFile("statement.pdf", content, content_type="application/pdf")

    def names(self, fake):
        return sorted(f"{fake.path(meta['parents'][0])}/{meta['name']}" for meta, _ in fake.files.values() if meta["id"] not in fake.trashed)

    def test_import_keeps_the_txt_and_the_pdf_can_be_added_opened_and_replaced(self):
        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            self.statement("08 SEP 26", self.ROWS)
            self.assertEqual(self.names(fake), ["Fuel/FUE-08092026.txt"])
            self.assertEqual(self.api.get("/api/fuel-statements/").data[0]["pdfUrl"], "")

            url = "/api/fuel-statements/2026-09-08/pdf/"
            self.assertEqual(self.api.post(url, {"file": SimpleUploadedFile("x.pdf", b"not a pdf")}, format="multipart").status_code, 400)
            self.assertEqual(self.api.post(url, {"file": self.pdf()}, format="multipart").status_code, 201)
            self.assertEqual(self.api.get("/api/fuel-statements/").data[0]["pdfUrl"], url)
            self.assertEqual(self.api.get(url).content, b"%PDF-1.4 fuel")
            self.assertIn(APIClient().get(url).status_code, (401, 403))  # not without a login

            # A second PDF replaces the first: one in the folder, the old one in the Bin.
            self.assertEqual(self.api.post(url, {"file": self.pdf(b"%PDF-1.4 newer")}, format="multipart").status_code, 201)
            self.assertEqual(self.names(fake), ["Fuel/FUE-08092026.pdf", "Fuel/FUE-08092026.txt"])
            self.assertEqual(self.api.get(url).content, b"%PDF-1.4 newer")
            # No PDF for a statement that was never imported.
            self.assertEqual(self.api.post("/api/fuel-statements/2026-01-01/pdf/", {"file": self.pdf()}, format="multipart").status_code, 404)

    def test_files_wait_on_disk_without_drive_then_move(self):
        from .models import FuelStatementFile

        text = "\n".join(["METRO PETROLEUM CARD", "VEHICLE REPORT AND STATEMENT TO 08 SEP 26", self.HEADER, "", "AAA111 HIACE\t1111 2222"] + self.ROWS)
        res = self.api.post("/api/fuel-import/", {
            "file": SimpleUploadedFile("MPDATA.TXT", text.encode(), content_type="text/plain"),
            "pdf": self.pdf(), "assignments": json.dumps({"1111 2222": self.van.pk}),
        }, format="multipart")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(sorted(FuelStatementFile.objects.exclude(file="").values_list("kind", flat=True)), ["pdf", "txt"])
        self.assertEqual(self.api.get("/api/fuel-statements/2026-09-08/pdf/").getvalue(), b"%PDF-1.4 fuel")

        fake = FakeDrive()
        with mock.patch.object(drive, "enabled", return_value=True), mock.patch.object(drive, "DriveClient", return_value=fake):
            self.assertEqual(drive.move_local_files(force=True), 2)
            self.assertEqual(self.names(fake), ["Fuel/FUE-08092026.pdf", "Fuel/FUE-08092026.txt"])
            self.assertEqual(FuelStatementFile.objects.exclude(file="").count(), 0)
            self.assertEqual(self.api.get("/api/fuel-statements/2026-09-08/pdf/").content, b"%PDF-1.4 fuel")


class TypedKmTests(TestCase):
    """A km typed on the van's form counts as today's reading."""

    def setUp(self):
        from .models import FuelLog

        self.api = APIClient()
        self.api.force_authenticate(get_user_model().objects.create_user("office"))
        self.van = Vehicle.objects.create(make="Van 11", model="HiAce", rego="KKK111", odometer=126156)
        FuelLog.objects.create(vehicle=self.van, date=date(2026, 10, 1), litres=40, cost=90, odometer=126156)

    def as_of(self):
        return self.api.get(f"/api/vehicles/{self.van.pk}/").data["odometerAsOf"]

    def test_typing_the_km_moves_as_of_to_today_but_other_edits_do_not(self):
        self.assertEqual(self.as_of(), "2026-10-01")
        self.assertEqual(self.api.patch(f"/api/vehicles/{self.van.pk}/", {"notes": "new tyres soon"}, format="json").status_code, 200)
        self.assertEqual(self.as_of(), "2026-10-01")
        self.assertEqual(self.api.patch(f"/api/vehicles/{self.van.pk}/", {"odometer": 127126}, format="json").status_code, 200)
        self.assertEqual(self.as_of(), timezone.localdate().isoformat())
        # Typed again the same day: still one reading, with the newer km.
        self.api.patch(f"/api/vehicles/{self.van.pk}/", {"odometer": 127200}, format="json")
        self.assertEqual(list(self.van.odometer_readings.values_list("km", flat=True)), [127200])

    def test_a_statement_with_an_older_fill_up_does_not_undo_the_typed_km(self):
        from . import fuel_import

        self.api.patch(f"/api/vehicles/{self.van.pk}/", {"odometer": 127126}, format="json")
        older = (timezone.localdate() - __import__("datetime").timedelta(days=3)).strftime("%d/%m/%Y")
        text = "\n".join([
            "METRO PETROLEUM CARD", "VEHICLE REPORT AND STATEMENT TO 08 OCT 26", FuelStatementPeriodTests.HEADER, "", "KKK111 HIACE\t1111 2222",
            FuelStatementPeriodTests.ROW.format(d=older, n=9, odo=126900, l="30.00", c="66.00").replace("AAA111", "KKK111"),
        ])
        fuel_import.import_statement(text.encode(), {"1111 2222": self.van.pk})
        self.van.refresh_from_db()
        self.assertEqual(self.van.odometer, 127126)
        self.assertEqual(self.as_of(), timezone.localdate().isoformat())

    def test_the_van_says_the_km_at_its_last_fill_up(self):
        from .models import FuelLog

        FuelLog.objects.create(vehicle=self.van, date=date(2026, 10, 5), litres=0, cost=5, product="Card fee")  # no km: not a reading
        self.assertEqual(self.api.get(f"/api/vehicles/{self.van.pk}/").data["lastFillUp"], {"date": "2026-10-01", "km": 126156})


class ServiceSnoozeTests(TestCase):
    def test_not_urgent_hides_the_service_warning_until_the_date_then_it_returns(self):
        from datetime import timedelta

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(make="Van 2", model="iLoad", rego="CT06HE", odometer=119000, rego_expiry=today + timedelta(days=400))
        ServiceRecord.objects.create(vehicle=van, service_type="Scheduled service", date=today - timedelta(days=200), status="Invoiced", odometer=108000)
        self.assertEqual([a["title"] for a in services.alerts()], ["Scheduled service due"])
        self.assertEqual(services.vehicle_status_badge(van), "attention")  # 1,000 km overdue

        user = get_user_model().objects.create_user("office", password="x")
        client = APIClient()
        client.force_authenticate(user)
        until = today + timedelta(days=7)
        res = client.patch(f"/api/vehicles/{van.pk}/", {"service_snoozed_until": until.isoformat()}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["nextServiceDue"]["snoozed_until"], until)
        self.assertEqual(res.data["nextServiceDue"]["km_left"], -1000)  # the countdown itself is untouched
        self.assertEqual(services.alerts(), [])
        van.refresh_from_db()
        self.assertEqual(services.vehicle_status_badge(van), "ok")
        self.assertEqual(services.dashboard_summary()["due_count"], 0)

        van.service_snoozed_until = today  # the day it runs out: back on
        van.save()
        self.assertEqual([a["title"] for a in services.alerts()], ["Scheduled service due"])
        self.assertEqual(services.vehicle_status_badge(van), "attention")

    def test_not_urgent_hides_the_tyre_warning_separately_from_the_service_one(self):
        from datetime import timedelta

        from . import services

        today = timezone.localdate()
        van = Vehicle.objects.create(
            make="Van 3", model="iLoad", rego="CT07HE", odometer=100000, rego_expiry=today + timedelta(days=400),
            tyre_interval_km=40000,
        )
        ServiceRecord.objects.create(vehicle=van, service_type="Tyre replacement", date=today - timedelta(days=300), status="Invoiced", odometer=61000)
        self.assertEqual([a["title"] for a in services.alerts()], ["Tyre replacement due"])

        user = get_user_model().objects.create_user("office", password="x")
        client = APIClient()
        client.force_authenticate(user)
        until = today + timedelta(days=14)
        res = client.patch(f"/api/vehicles/{van.pk}/", {"tyre_snoozed_until": until.isoformat()}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["nextTyreDue"]["snoozed_until"], until)
        self.assertEqual(services.alerts(), [])
        van.refresh_from_db()
        self.assertEqual(services.vehicle_status_badge(van), "ok")

        van.tyre_snoozed_until = today  # back on that day
        van.save()
        self.assertEqual([a["title"] for a in services.alerts()], ["Tyre replacement due"])


class HomeNoteTests(TestCase):
    def test_notes_can_be_added_listed_and_removed_by_anyone_signed_in(self):
        client = APIClient()
        self.assertIn(client.get("/api/home-notes/").status_code, (401, 403))
        client.force_authenticate(get_user_model().objects.create_user("office", password="x"))
        self.assertEqual(client.post("/api/home-notes/", {"text": "   "}, format="json").status_code, 400)
        res = client.post("/api/home-notes/", {"text": " Van 4 at the tyre shop Monday "}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["text"], "Van 4 at the tyre shop Monday")
        self.assertEqual([n["text"] for n in client.get("/api/home-notes/").data], ["Van 4 at the tyre shop Monday"])
        edited = client.patch(f"/api/home-notes/{res.data['id']}/", {"text": "Van 4 back Tuesday"}, format="json")
        self.assertEqual((edited.status_code, edited.data["text"]), (200, "Van 4 back Tuesday"))
        self.assertEqual(client.patch(f"/api/home-notes/{res.data['id']}/", {"text": " "}, format="json").status_code, 400)
        self.assertEqual(client.delete(f"/api/home-notes/{res.data['id']}/").status_code, 204)
        self.assertEqual(client.get("/api/home-notes/").data, [])


class IncidentDriverTimeTests(TestCase):
    def test_incident_saves_who_was_driving_and_the_time(self):
        from .models import Driver

        van = Vehicle.objects.create(make="Van 5", model="HiAce", rego="AB12CD", odometer=50000)
        driver = Driver.objects.create(name="Sam")
        client = APIClient()
        client.force_authenticate(get_user_model().objects.create_user("office", password="x"))
        res = client.post("/api/incidents/", {
            "vehicle": van.pk, "incident_type": "Damage", "date": "2026-12-09", "time": "14:30",
            "driver": driver.pk, "severity": "Minor", "description": "Scraped mirror", "status": "Open",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["time"], res.data["driverName"]), ("14:30:00", "Sam"))
        first = res.data["id"]
        base = {"vehicle": van.pk, "incident_type": "Damage", "date": "2026-12-09", "severity": "Minor", "status": "Open", "driver": driver.pk}
        res = client.put(f"/api/incidents/{first}/", {
            **base, "weather": "Light rain", "at_fault": "No", "other_party_name": "J Smith", "other_party_rego": "XYZ99A", "other_party_phone": "0400 000 000",
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["at_fault"], res.data["weather"]), ("No", "Light rain"))
        self.assertEqual(client.put(f"/api/incidents/{first}/", {**base, "weather": "Snow"}, format="json").status_code, 400)
        self.assertEqual(client.put(f"/api/incidents/{first}/", {**base, "at_fault": "Maybe"}, format="json").status_code, 400)
        self.assertEqual([r["id"] for r in client.get(f"/api/incidents/?driver={driver.pk}").data["results"]], [first])
        self.assertEqual([r["id"] for r in client.get("/api/incidents/?search=XYZ99").data["results"]], [first])
        res = client.post("/api/incidents/", {
            "vehicle": van.pk, "incident_type": "Other", "date": "2026-12-09", "severity": "Minor", "status": "Open",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["time"], res.data["driver"], res.data["driverName"]), (None, None, ""))


class DriverKnownAsTests(TestCase):
    def test_known_as_is_the_name_shown_on_vans_and_incidents(self):
        from .models import Driver

        driver = Driver.objects.create(name="Bigyan Karki", known_as="Bigyan")
        plain = Driver.objects.create(name="Sam Example")
        self.assertEqual((driver.short_name, plain.short_name), ("Bigyan", "Sam Example"))
        van = Vehicle.objects.create(make="Van 7", model="HiAce", rego="ZZ11ZZ", odometer=1000, driver=driver)
        client = APIClient()
        client.force_authenticate(get_user_model().objects.create_user("office", password="x"))
        self.assertEqual(client.get(f"/api/vehicles/{van.pk}/").data["driverName"], "Bigyan")
        row = [d for d in client.get("/api/drivers/").data if d["id"] == driver.pk][0]
        self.assertEqual((row["name"], row["known_as"], row["shortName"]), ("Bigyan Karki", "Bigyan", "Bigyan"))
