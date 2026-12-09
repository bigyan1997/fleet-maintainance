import re
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


FUEL_TYPE_CHOICES = [
    ("Unleaded 91", "Unleaded 91"),
    ("Unleaded 95", "Unleaded 95"),
    ("Unleaded 98", "Unleaded 98"),
    ("Diesel", "Diesel"),
    ("Premium diesel", "Premium diesel"),
    ("LPG", "LPG"),
    ("Electric", "Electric"),
    ("Hybrid", "Hybrid"),
]

SERVICE_TYPE_CHOICES = [
    ("Refrigeration unit", "Refrigeration unit"),
    ("Scheduled service", "Scheduled service"),
    ("Tyre rotation", "Tyre rotation"),
    ("Tyre replacement", "Tyre replacement"),
    ("Battery replacement", "Battery replacement"),
    ("Brake service", "Brake service"),
    ("Repair / parts", "Repair / parts"),
    ("Registration", "Registration"),
    ("Insurance", "Insurance"),
    ("Fuel log", "Fuel log"),
    ("Van wash", "Van wash"),
]

# A service job's progress, booking through to paid-up. Everything but
# "Invoiced" counts as in progress on the dashboard.
SERVICE_STATUS_CHOICES = [
    ("Booked", "Booked"),
    ("In service", "In service"),
    ("Completed, awaiting invoice", "Completed, awaiting invoice"),
    ("Invoiced", "Invoiced"),
]
SERVICE_STATUS_DONE = "Invoiced"

INCIDENT_TYPE_CHOICES = [
    ("Accident", "Accident"),
    ("Breakdown", "Breakdown"),
    ("Damage", "Damage"),
    ("Other", "Other"),
]

SEVERITY_CHOICES = [
    ("Minor", "Minor"),
    ("Moderate", "Moderate"),
    ("Major", "Major"),
]

INCIDENT_STATUS_CHOICES = [
    ("Open", "Open"),
    ("In progress", "In progress"),
    ("Resolved", "Resolved"),
]

DEFAULT_SERVICE_INTERVAL_KM = 10000


def new_report_token():
    return secrets.token_urlsafe(16)


LICENCE_CLASS_CHOICES = [
    ("C", "C (car)"),
    ("LR", "LR (light rigid)"),
    ("MR", "MR (medium rigid)"),
    ("HR", "HR (heavy rigid)"),
    ("HC", "HC (heavy combination)"),
    ("MC", "MC (multi combination)"),
]
LICENCE_STATE_CHOICES = [(s, s) for s in ("NSW", "VIC", "QLD", "ACT", "SA", "WA", "TAS", "NT", "Overseas")]
# A licence shows as "due soon" (and on Home's Needs doing) this many days
# before it expires. Shorter than rego's 60: the owner asked for 30.
LICENCE_DUE_SOON_DAYS = 30


class Driver(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    notes = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    date_of_birth = models.DateField(null=True, blank=True)
    date_joined = models.DateField(null=True, blank=True)
    licence_number = models.CharField(max_length=30, blank=True)
    licence_class = models.CharField(max_length=4, choices=LICENCE_CLASS_CHOICES, blank=True)
    licence_state = models.CharField(max_length=10, choices=LICENCE_STATE_CHOICES, blank=True)
    licence_expiry = models.DateField(null=True, blank=True)
    # Typed in by the office after the driver shows their Service NSW record;
    # nothing can look these up.
    demerit_points = models.PositiveSmallIntegerField(null=True, blank=True)
    points_checked = models.DateField(null=True, blank=True)
    # The short name shown around the app, e.g. "Bigyan" for "Bigyan Karki".
    known_as = models.CharField(max_length=60, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def short_name(self):
        return self.known_as.strip() or self.name

    @property
    def licence_days_left(self):
        return (self.licence_expiry - timezone.localdate()).days if self.licence_expiry else None

    @property
    def licence_status(self):
        """"expired", "due_soon" (within LICENCE_DUE_SOON_DAYS), "ok", or ""
        when no expiry date has been entered."""
        days = self.licence_days_left
        if days is None:
            return ""
        return "expired" if days < 0 else "due_soon" if days < LICENCE_DUE_SOON_DAYS else "ok"


class Vehicle(models.Model):
    make = models.CharField(max_length=100)
    model = models.CharField(max_length=100)
    year = models.PositiveIntegerField(null=True, blank=True)
    rego = models.CharField("Rego / plate", max_length=20, blank=True, db_index=True)
    vin = models.CharField("VIN", max_length=17, blank=True, db_index=True)
    vehicle_number = models.CharField(max_length=50, blank=True)
    fuel_card_number = models.CharField(max_length=50, blank=True)
    # The van's E-Toll tag number; filled in by the first toll statement that
    # shows exactly one tag for the van, or typed in.
    toll_tag_number = models.CharField(max_length=30, blank=True)
    fuel_type = models.CharField(max_length=20, choices=FUEL_TYPE_CHOICES, blank=True)
    odometer = models.PositiveIntegerField(default=0)
    rego_expiry = models.DateField(null=True, blank=True)
    insurance_expiry = models.DateField(null=True, blank=True)
    service_interval_km = models.PositiveIntegerField(default=DEFAULT_SERVICE_INTERVAL_KM)
    tyre_interval_km = models.PositiveIntegerField(null=True, blank=True)
    # False for vans a driver takes home after each run — they're not washed
    # by us, so the dashboard doesn't nag about them.
    wash_needed = models.BooleanField(default=True)
    # True while a van is parked and not being driven (e.g. after an accident):
    # no km, service, tyre or wash warnings until it is switched back on.
    off_road = models.BooleanField(default=False)
    # "Not urgent": the scheduled-service warning is hidden until this date, then
    # comes back by itself. The km countdown itself is untouched.
    service_snoozed_until = models.DateField(null=True, blank=True)
    # Same "Not urgent" switch, separately for the tyre replacement warning.
    tyre_snoozed_until = models.DateField(null=True, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name="vehicles")
    # Secret part of the van's QR-sticker link, so drivers can report a
    # problem or a wash without logging in (and without seeing anything else).
    report_token = models.CharField(max_length=32, unique=True, default=new_report_token)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Mirror bookkeeping — set once this vehicle has been pushed to the
    # Sheets mirror, same pattern as NPD's Product.sheet_row_synced_at.
    sheet_row_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["make", "model"]

    # Display only: the stored make/model keep their legacy spelling.
    MODEL_SPELLING = [
        (re.compile(r"hi-?ace", re.I), "HiAce"),
        (re.compile(r"\bswlb\b", re.I), "SLWB"),
        (re.compile(r"i-?load", re.I), "iLoad"),
    ]

    @property
    def short_name(self):
        """ "Van 4" from a make like "Van 4- Toyota"; vans without a number
        keep their full make + model."""
        m = re.match(r"\s*(van\s*\d+)", self.make, re.I)
        if m:
            return re.sub(r"\s+", " ", m.group(1)).title()
        return f"{self.make} {self.model}".strip() or f"Vehicle #{self.pk}"

    @property
    def subtitle(self):
        """ "Toyota HiAce SLWB · YKG89N": brand, model and plate."""
        brand = re.sub(r"^\s*van\s*\d+\s*[-:]?\s*", "", self.make, flags=re.I)
        brand = re.sub(r"\s*\b(19|20)\d\d\b", "", brand).strip()
        brand = {"Mercedez": "Mercedes-Benz"}.get(brand, brand)
        model = self.model
        for pattern, fixed in self.MODEL_SPELLING:
            model = pattern.sub(fixed, model)
        plate = re.sub(r"\s*\(.*\)", "", self.rego or "").strip()
        return " · ".join(p for p in [f"{brand} {model}".strip(), plate] if p)

    def __str__(self):
        return self.short_name


class OdometerReading(models.Model):
    """A km typed in by hand on the van's own form (for example from the
    driver's photo of the dash), dated the day it was typed. Fill-ups and
    services carry their own readings; this is the third kind."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="odometer_readings")
    date = models.DateField()
    km = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["vehicle", "date"], name="one_typed_km_per_van_per_day")]


class Mechanic(models.Model):
    """A mechanic or workshop that services the vans."""

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ServiceRecord(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="services")
    service_type = models.CharField(max_length=32, choices=SERVICE_TYPE_CHOICES)
    date = models.DateField()
    odometer = models.PositiveIntegerField(null=True, blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    next_due = models.CharField(max_length=100, blank=True)  # free text — a km figure or a date
    # What's wrong / needs checking, written when booking so it can be passed
    # on to the mechanic. `notes` is what was actually done.
    issues = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=32, choices=SERVICE_STATUS_CHOICES, default="Booked", db_index=True)
    mechanic = models.ForeignKey(Mechanic, on_delete=models.SET_NULL, null=True, blank=True, related_name="services")
    # Google Drive folder holding photos of the issues (see drive.py).
    drive_folder_id = models.CharField(max_length=128, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["vehicle", "date"])]


WEATHER_CHOICES = [("Clear / sunny", "Clear / sunny"), ("Cloudy", "Cloudy"), ("Light rain", "Light rain"), ("Heavy rain / storm", "Heavy rain / storm"), ("Fog", "Fog"), ("Strong wind", "Strong wind"), ("Other", "Other")]


class Incident(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="incidents")
    incident_type = models.CharField(max_length=16, choices=INCIDENT_TYPE_CHOICES)
    date = models.DateField()
    # Sydney time it happened, and who was driving (both optional).
    time = models.TimeField(null=True, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name="incidents")
    # Weather at the time (optional).
    weather = models.CharField(max_length=20, blank=True, default="", choices=WEATHER_CHOICES)
    # Was our driver at fault? "" = not answered.
    at_fault = models.CharField(max_length=10, blank=True, default="", choices=[("Yes", "Yes"), ("No", "No"), ("Not sure", "Not sure")])
    # The other car or person involved, if any (needed after an accident).
    other_party_name = models.CharField(max_length=120, blank=True, default="")
    other_party_rego = models.CharField(max_length=20, blank=True, default="")
    other_party_phone = models.CharField(max_length=30, blank=True, default="")
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES)
    location = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=16, choices=INCIDENT_STATUS_CHOICES, default="Open")
    # Running notes while Open / In progress live in IncidentUpdate (a dated log).
    resolution = models.TextField(blank=True)  # what was done — required once Resolved
    resolved_date = models.DateField(null=True, blank=True)
    # Google Drive folder holding photos of the damage (see drive.py).
    drive_folder_id = models.CharField(max_length=128, blank=True, default="")
    # The service job that fixed it. Its price is the one that counts, so the
    # incident's own cost is left out of the spending totals (no double count).
    fixed_by_service = models.ForeignKey("ServiceRecord", on_delete=models.SET_NULL, null=True, blank=True, related_name="fixes_incidents")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["vehicle", "date"])]


class IncidentUpdate(models.Model):
    """One dated entry in an incident's follow-up log."""

    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="updates")
    text = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)  # not auto_now_add, so migrated notes keep their date

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        stamp = timezone.localtime(self.created_at).strftime("%d-%m-%Y %H:%M")
        who = self.author.get_username() if self.author else ""
        return f"{stamp} {who}: {self.text}" if who else f"{stamp}: {self.text}"


# Words that make a fuel-card line fuel for the tank. Anything else on the
# statement (AdBlue, roadside assist, card/management fees) is a charge: it
# counts towards cost, but not litres, fill-ups or L/100km.
FUEL_PRODUCT_WORDS = ("diesel", "unleaded", "petrol", "lpg", "ulp", "e10")


def fuel_only_q(prefix=""):
    """Fuel-log rows that are actual fuel. Hand-logged rows have no product
    and are always fuel."""
    q = models.Q(**{f"{prefix}product": ""})
    for word in FUEL_PRODUCT_WORDS:
        q |= models.Q(**{f"{prefix}product__icontains": word})
    return q


class FuelLog(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="fuel_logs")
    date = models.DateField()
    litres = models.DecimalField(max_digits=8, decimal_places=2)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    # What the fuel card statement calls the line ("Diesel", "Premium diesel",
    # "AdBlue", "Card fee"...). Blank for fuel logged by hand.
    product = models.CharField(max_length=40, blank=True)
    odometer = models.PositiveIntegerField(null=True, blank=True)
    invoice_number = models.CharField(max_length=50, blank=True)
    notes = models.TextField(blank=True)
    # The fuel statement this line came from (its "statement to" date); blank
    # for fuel logged by hand. Statements overlap by a day (late-posted
    # fill-ups), so a statement's lines are not simply "its dates".
    statement = models.DateField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["vehicle", "date"])]

    @property
    def is_fuel(self):
        product = self.product.lower()
        return not product or any(word in product for word in FUEL_PRODUCT_WORDS)

    @property
    def price_per_litre(self):
        if self.litres and self.is_fuel:
            return round(self.cost / self.litres, 3)
        return None


# Photos of what's wrong with a van (a service's issues, an incident's
# damage). Kept in Google Drive when it's set up; see drive.py.
ISSUE_PHOTO = "Issue photo"

ATTACHMENT_KIND_CHOICES = [
    ("Invoice", "Invoice"),
    ("Quote", "Quote"),
    ("Registration", "Registration"),
    ("Insurance", "Insurance"),
    ("Photo", "Photo"),
    ("Issue photo", "Issue photo"),
    ("Fine notice", "Fine notice"),
    ("Other", "Other"),
]


def attachment_path(instance, filename):
    return f"attachments/{timezone.now():%Y/%m}/{secrets.token_hex(6)}-{filename}"


class Attachment(models.Model):
    """A file kept with a van, a service or an incident: the mechanic's
    invoice, rego papers, a photo of the damage."""

    file = models.FileField(upload_to=attachment_path, blank=True)  # empty when kept in Google Drive
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    kind = models.CharField(max_length=20, choices=ATTACHMENT_KIND_CHOICES, default="Other")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="attachments")
    service = models.ForeignKey(ServiceRecord, on_delete=models.CASCADE, null=True, blank=True, related_name="attachments")
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, null=True, blank=True, related_name="attachments")
    fine = models.ForeignKey("Fine", on_delete=models.CASCADE, null=True, blank=True, related_name="attachments")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    drive_file_id = models.CharField(max_length=128, null=True, blank=True, unique=True)
    drive_modified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


def driver_file_path(instance, filename):
    return f"driver_files/{secrets.token_hex(6)}-{filename}"


class DriverFile(models.Model):
    """A photo or scan of a driver's licence (front, back). Kept in Google
    Drive under Licences/<name>/; on the server's disk until Drive is connected."""

    driver = models.ForeignKey(Driver, on_delete=models.CASCADE, related_name="files")
    file = models.FileField(upload_to=driver_file_path, blank=True)  # empty when kept in Google Drive
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    drive_file_id = models.CharField(max_length=128, null=True, blank=True, unique=True)
    drive_modified_at = models.DateTimeField(null=True, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


def toll_statement_path(instance, filename):
    return f"toll_statements/{secrets.token_hex(6)}-{filename}"


def fuel_statement_path(instance, filename):
    return f"fuel_statements/{secrets.token_hex(6)}-{filename}"


class FuelStatementFile(models.Model):
    """A file that came with a monthly fuel card statement: the MPDATA TXT
    that was imported ("txt") or the PDF a person reads ("pdf"). Kept in
    Google Drive under Fuel/; on the server's disk until Drive is connected."""

    statement = models.DateField(db_index=True)  # the statement's "to" date, as on FuelLog.statement
    kind = models.CharField(max_length=3)
    file = models.FileField(upload_to=fuel_statement_path, blank=True)  # empty when kept in Google Drive
    drive_file_id = models.CharField(max_length=128, blank=True, default="")
    uploaded_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["statement", "kind"], name="one_fuel_file_per_kind")]


class TollStatement(models.Model):
    """One monthly E-Toll statement (see toll_import.py)."""

    invoice_number = models.CharField(max_length=40, unique=True)
    account_number = models.CharField(max_length=40, blank=True)
    period_start = models.DateField()
    period_end = models.DateField()
    issue_date = models.DateField(null=True, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)  # "Total toll charges" on the statement
    # Part of `total` that belongs to vehicles that aren't fleet vans (left out).
    other_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    file = models.FileField(upload_to=toll_statement_path, blank=True)  # empty when kept in Google Drive
    drive_file_id = models.CharField(max_length=128, blank=True, default="")
    # Keys of the "To do" items that have been ticked off for this statement.
    done = models.JSONField(default=list, blank=True)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-period_end"]


class TollTrip(models.Model):
    """A line of a toll statement: a trip, or a fee charged with one."""

    statement = models.ForeignKey(TollStatement, on_delete=models.CASCADE, related_name="trips")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="toll_trips")
    source = models.CharField(max_length=5)  # "tag", or "plate" when the tag wasn't read
    tag_number = models.CharField(max_length=20, blank=True)
    plate = models.CharField(max_length=12, blank=True)
    label = models.CharField(max_length=80, blank=True)  # the tag's name on the account, or the plate
    date = models.DateField()
    time = models.TimeField()
    road = models.CharField(max_length=80)
    detail = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    is_fee = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date", "-time"]
        indexes = [models.Index(fields=["vehicle", "date"])]


class ActivityLog(models.Model):
    """Who added, changed or deleted what — one line per change."""

    who = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    who_label = models.CharField(max_length=150, blank=True)  # kept if the user is deleted; "Driver (QR)" for sticker reports
    action = models.CharField(max_length=20)  # Added / Changed / Deleted / Imported
    kind = models.CharField(max_length=30)  # Service, Fuel, Wash, Incident, Van, Driver, Document, Budget, User
    summary = models.CharField(max_length=300)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]


BUDGET_CATEGORY_CHOICES = [("fuel", "Fuel card"), ("maintenance", "Maintenance")]


class Budget(models.Model):
    category = models.CharField(max_length=20, choices=BUDGET_CATEGORY_CHOICES, unique=True)
    monthly_amount = models.DecimalField(max_digits=10, decimal_places=2)
    updated_at = models.DateTimeField(auto_now=True)


class StockItem(models.Model):
    """A spare part kept in stock (e.g. "Headlight bulb H4 12V"): how many are
    left, and the number below which it is time to order more."""

    name = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField(default=0)
    order_below = models.PositiveIntegerField(default=2)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def status(self):
        """"out" at zero, "low" below the order level (time to order), else "ok"."""
        if self.quantity == 0:
            return "out"
        return "low" if self.quantity < self.order_below else "ok"


class StockMove(models.Model):
    """One change to a stock item: used some, added some, or a correction."""

    item = models.ForeignKey(StockItem, on_delete=models.CASCADE, related_name="moves")
    change = models.IntegerField()  # negative = used
    quantity_after = models.PositiveIntegerField()
    note = models.CharField(max_length=200, blank=True)
    who_label = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


FINE_KINDS = ["Speeding", "Parking", "Camera / red light", "Toll", "Other"]
FINE_SOON_DAYS = 7  # a fine deadline closer than this shows on Home


class Fine(models.Model):
    """A fine or infringement notice for a van. Some must be paid, and many
    must also name the driver by a date; both dates are watched on Home."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="fines")
    date = models.DateField()  # when it happened
    time = models.TimeField(null=True, blank=True)
    kind = models.CharField(max_length=30, default="Other")
    amount = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    name_driver_by = models.DateField(null=True, blank=True)  # blank when the notice doesn't ask who was driving
    pay_by = models.DateField(null=True, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name="fines")
    named_on = models.DateField(null=True, blank=True)  # the day the driver was named to the authority
    paid_on = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=60, blank=True)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["vehicle", "date"])]

    @property
    def status(self):
        """"paid", else "to_name" (a driver must still be named), else "to_pay"."""
        if self.paid_on:
            return "paid"
        if self.name_driver_by and not self.named_on:
            return "to_name"
        return "to_pay"

    @property
    def deadline(self):
        """The next date that matters, or None once paid (or no date was given)."""
        if self.status == "to_name":
            return self.name_driver_by
        if self.status == "to_pay":
            return self.pay_by
        return None


class HomeNote(models.Model):
    """A short note on the Home tab that everyone using the login can see
    ("what's happening"). Removed with its done button."""

    text = models.CharField(max_length=500)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.text
