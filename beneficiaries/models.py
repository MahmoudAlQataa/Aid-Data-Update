from django.conf import settings
from django.db import models


class BaseLookup(models.Model):
    """Abstract base model for dynamic dropdown lookup tables."""

    name_ar = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.name_ar


class Gender(BaseLookup):
    """Lookup table for head of household gender."""

    class Meta(BaseLookup.Meta):
        verbose_name = "الجنس"
        verbose_name_plural = "الأجناس"


class MaritalStatus(BaseLookup):
    """Lookup table for marital status."""

    class Meta(BaseLookup.Meta):
        verbose_name = "الحالة الاجتماعية"
        verbose_name_plural = "الحالات الاجتماعية"


class HousingStatus(BaseLookup):
    """Lookup table for housing status."""

    class Meta(BaseLookup.Meta):
        verbose_name = "وضع السكن"
        verbose_name_plural = "أوضاع السكن"


class SpecialCaseType(BaseLookup):
    """Lookup table for special case types."""

    class Meta(BaseLookup.Meta):
        verbose_name = "نوع الحالة الخاصة"
        verbose_name_plural = "أنواع الحالات الخاصة"


class InjuryType(BaseLookup):
    """Lookup table for injury types."""

    class Meta(BaseLookup.Meta):
        verbose_name = "نوع الإصابة"
        verbose_name_plural = "أنواع الإصابات"


class BaseFamilyData(models.Model):
    """Shared fields between approved Family records and staging UpdateRequest records."""

    head_full_name = models.CharField(max_length=150, null=True, blank=True)
    head_gender = models.ForeignKey(
        Gender, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    head_birth_date = models.DateField(null=True, blank=True)
    marital_status = models.ForeignKey(
        MaritalStatus, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    mobile_1 = models.CharField(max_length=10)
    mobile_2 = models.CharField(max_length=10, blank=True, null=True)
    family_size = models.PositiveSmallIntegerField(null=True, blank=True)
    male_children_count = models.PositiveSmallIntegerField(null=True, blank=True)
    female_children_count = models.PositiveSmallIntegerField(null=True, blank=True)
    housing_status = models.ForeignKey(
        HousingStatus, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    head_is_injured = models.BooleanField(default=False)
    head_injury_date = models.DateField(null=True, blank=True)
    head_injury_type = models.ForeignKey(
        InjuryType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    head_injury_notes = models.TextField(blank=True)
    head_is_special_case = models.BooleanField(default=False)
    head_special_case_type = models.ForeignKey(
        SpecialCaseType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    head_special_case_notes = models.TextField(blank=True)

    spouse_national_id = models.CharField(
        max_length=9, null=True, blank=True, db_index=True
    )
    spouse_full_name = models.CharField(max_length=150, blank=True)
    spouse_is_injured = models.BooleanField(default=False)
    spouse_injury_date = models.DateField(null=True, blank=True)
    spouse_injury_type = models.ForeignKey(
        InjuryType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    spouse_injury_notes = models.TextField(blank=True)
    spouse_is_martyr = models.BooleanField(default=False)
    spouse_martyrdom_date = models.DateField(null=True, blank=True)
    spouse_is_special_case = models.BooleanField(default=False)
    spouse_special_case_type = models.ForeignKey(
        SpecialCaseType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    spouse_special_case_notes = models.TextField(blank=True)

    class Meta:
        abstract = True


class Family(BaseFamilyData):
    """Original/approved family record (read-only from beneficiary UI)."""

    head_national_id = models.CharField(max_length=9, unique=True, db_index=True)
    last_updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "أسرة"
        verbose_name_plural = "الأسر"

    def __str__(self):
        return f"{self.head_full_name or '-'} ({self.head_national_id})"


class UpdateRequest(BaseFamilyData):
    """Staging update request submitted by head of household."""

    class Status(models.TextChoices):
        PENDING = "pending", "قيد المراجعة"
        APPROVED = "approved", "تم قبوله"
        REJECTED = "rejected", "مرفوض — يرجى التعديل"

    family = models.OneToOneField(
        Family, on_delete=models.CASCADE, related_name="update_request"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    rejection_note = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "طلب تعديل"
        verbose_name_plural = "طلبات التعديل"

    def __str__(self):
        return f"طلب {self.family.head_national_id} - {self.get_status_display()}"


class BaseMemberData(models.Model):
    """Shared fields for unified family member cards."""

    national_id = models.CharField(max_length=9)
    full_name = models.CharField(max_length=150)
    gender = models.ForeignKey(
        Gender,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    is_orphan = models.BooleanField(default=False)
    is_child = models.BooleanField(default=False)
    birth_date = models.DateField(null=True, blank=True)
    is_injured = models.BooleanField(default=False)
    injury_date = models.DateField(null=True, blank=True)
    injury_type = models.ForeignKey(
        InjuryType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    injury_notes = models.TextField(blank=True)
    is_martyr = models.BooleanField(default=False)
    martyrdom_date = models.DateField(null=True, blank=True)
    is_special_case = models.BooleanField(default=False)
    special_case_type = models.ForeignKey(
        SpecialCaseType,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    special_case_notes = models.TextField(blank=True)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.full_name} ({self.national_id})"


class FamilyMember(BaseMemberData):
    """Original/approved family member record."""

    family = models.ForeignKey(
        Family, on_delete=models.CASCADE, related_name="members"
    )

    class Meta:
        verbose_name = "فرد أسرة"
        verbose_name_plural = "أفراد الأسر"
        constraints = [
            models.UniqueConstraint(
                fields=["family", "national_id"],
                name="unique_family_member_national_id",
            )
        ]


class UpdateRequestMember(BaseMemberData):
    """Staging family member record within an update request."""

    update_request = models.ForeignKey(
        UpdateRequest, on_delete=models.CASCADE, related_name="members"
    )

    class Meta:
        verbose_name = "فرد في طلب التعديل"
        verbose_name_plural = "أفراد طلبات التعديل"
        constraints = [
            models.UniqueConstraint(
                fields=["update_request", "national_id"],
                name="unique_update_request_member_national_id",
            )
        ]


class LoginAttempt(models.Model):
    """Failed login counter per identifier or IP address (brute-force lockout)."""

    key = models.CharField(max_length=150, unique=True, db_index=True)
    failures = models.PositiveIntegerField(default=0)
    first_failure_at = models.DateTimeField(null=True, blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "محاولة دخول"
        verbose_name_plural = "محاولات الدخول"

    def __str__(self):
        return self.key
