# Generated manually for InjuryType seed data

from django.db import migrations


INJURY_TYPES = [
    ("amputation", "بتر", 1),
    ("paralysis", "شلل", 2),
    ("burns", "حروق", 3),
    ("fractures_shrapnel", "كسور / شظايا", 4),
    ("mobility_impairment", "إعاقة حركية", 5),
    ("other", "أخرى", 6),
]


def seed_injury_types(apps, schema_editor):
    InjuryType = apps.get_model("beneficiaries", "InjuryType")
    for code, name_ar, sort_order in INJURY_TYPES:
        InjuryType.objects.get_or_create(
            code=code,
            defaults={
                "name_ar": name_ar,
                "sort_order": sort_order,
                "is_active": True,
            },
        )


def unseed_injury_types(apps, schema_editor):
    InjuryType = apps.get_model("beneficiaries", "InjuryType")
    codes = [code for code, _, _ in INJURY_TYPES]
    InjuryType.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("beneficiaries", "0003_add_injury_type"),
    ]

    operations = [
        migrations.RunPython(seed_injury_types, reverse_code=unseed_injury_types),
    ]
