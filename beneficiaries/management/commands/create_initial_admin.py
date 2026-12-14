import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "إنشاء حساب المسؤول المبدئي من متغيرات البيئة (ADMIN_USERNAME, ADMIN_PASSWORD) بشكل idempotent."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME", "").strip()
        password = os.environ.get("ADMIN_PASSWORD", "").strip()
        email = os.environ.get("ADMIN_EMAIL", "").strip()

        if not username or not password:
            raise CommandError(
                "يجب ضبط متغيرات البيئة ADMIN_USERNAME و ADMIN_PASSWORD قبل تشغيل الأمر."
            )

        User = get_user_model()
        existing_user = User.objects.filter(username=username).first()

        if existing_user is not None:
            updated_fields = []
            if not existing_user.is_staff:
                existing_user.is_staff = True
                updated_fields.append("is_staff")
            if not existing_user.is_superuser:
                existing_user.is_superuser = True
                updated_fields.append("is_superuser")
            if not existing_user.is_active:
                existing_user.is_active = True
                updated_fields.append("is_active")
            if updated_fields:
                existing_user.save(update_fields=updated_fields)

            self.stdout.write(
                self.style.SUCCESS(f"حساب المسؤول '{username}' موجود بالفعل وجاهز.")
            )
            return

        User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(
            self.style.SUCCESS(f"تم إنشاء حساب المسؤول '{username}' بنجاح.")
        )
