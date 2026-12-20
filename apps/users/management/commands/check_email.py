from smtplib import SMTPException
from django.conf import settings
from django.core.mail import get_connection, send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Check SMTP connection; optionally send a test email using --to."

    def add_arguments(self, parser):
        parser.add_argument("--to", help="Recipient of an optional test message")

    def handle(self, *args, **options):
        if settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend":
            raise CommandError("SMTP is disabled. Set EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in .env.")
        if not settings.EMAIL_HOST or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            raise CommandError("SMTP credentials are incomplete. Set EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in .env.")
        try:
            with get_connection() as connection:
                if options["to"]:
                    sent = send_mail("Лапа: проверка почты", "Отправка почты подключена. Коды подтверждения будут приходить с этого адреса.",
                                     settings.DEFAULT_FROM_EMAIL, [options["to"]], connection=connection)
                    if sent != 1:
                        raise CommandError("SMTP did not accept the message.")
        except (SMTPException, OSError) as error:
            raise CommandError(f"SMTP connection failed ({type(error).__name__}). Check credentials, port and TLS/SSL.") from None
        self.stdout.write(self.style.SUCCESS("SMTP accepted the test message." if options["to"] else "SMTP authentication succeeded."))
