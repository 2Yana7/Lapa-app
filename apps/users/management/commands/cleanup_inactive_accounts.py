from calendar import monthrange
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from apps.users.models import AccountPrivacy
from apps.users.privacy import erase, registration_ready

class Command(BaseCommand):
    help = "Проверяет неактивные аккаунты. Без --apply ничего не меняет и не отправляет."
    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
    def handle(self, *args, **options):
        apply = options["apply"]
        if apply and (not settings.ACCOUNT_RETENTION_ENABLED or not registration_ready()):
            raise CommandError("Очистка выключена или юридические документы не утверждены.")
        now = timezone.now()
        year = now.year - 2
        cutoff = now.replace(year=year, day=min(now.day, monthrange(year, now.month)[1]))
        candidates = AccountPrivacy.objects.filter(last_seen_at__lte=cutoff, consent_at__isnull=False, user__is_staff=False, user__is_superuser=False)
        ids = list(candidates.values_list("user_id", flat=True))
        self.stdout.write(f"Кандидатов: {len(ids)}. Применение: {apply}")
        if not apply:
            return
        for user_id in ids:
            try:
                with transaction.atomic():
                    user = get_user_model().objects.select_for_update().filter(pk=user_id, is_staff=False, is_superuser=False).first()
                    if user is None:
                        continue
                    record = AccountPrivacy.objects.select_for_update().get(user=user)
                    if record.last_seen_at > cutoff or not record.consent_at:
                        continue
                    if record.warned_at is None:
                        self.notify(user, 30)
                        record.warned_at = now
                        record.save(update_fields=["warned_at"])
                    elif now >= record.warned_at + timedelta(days=30):
                        # без успешно отправленного повторного предупреждения удаление не выполняется
                        if record.reminded_at is None:
                            self.notify(user, 7)
                            record.reminded_at = now
                            record.save(update_fields=["reminded_at"])
                        elif now >= record.reminded_at + timedelta(days=7):
                            erase(user)
                    elif now >= record.warned_at + timedelta(days=23) and record.reminded_at is None:
                        self.notify(user, 7)
                        record.reminded_at = now
                        record.save(update_fields=["reminded_at"])
            except Exception as error:
                # сбой почты не запускает отсчёт и не удаляет аккаунт
                self.stderr.write(f"Аккаунт {user_id}: {type(error).__name__}; действие отложено")
    def notify(self, user, days):
        count = send_mail("Лапа: предупреждение об удалении неактивного аккаунта", f"Вы не пользовались аккаунтом два года. Не ранее чем через {days} дней аккаунт и связанные записи будут удалены. Войдите в приложение и откройте любой раздел, чтобы отменить удаление.", settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
        if count != 1:
            raise RuntimeError("Письмо не принято почтовым сервером")
