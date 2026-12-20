from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("reminders", "0001_initial"), ("care", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="reminder",
            name="event_type",
            field=models.CharField(
                max_length=30,
                default="other",
                choices=[
                    ("vaccination", "Прививка"),
                    ("parasite_treatment", "Обработка от паразитов"),
                    ("medication", "Приём лекарства"),
                    ("vet_visit", "Визит к ветеринару"),
                    ("feeding", "Кормление"),
                    ("activity", "Активность"),
                    ("other", "Другое"),
                ],
            ),
        ),
        migrations.AddField(
            model_name="reminder",
            name="completed_event",
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="reminder", to="care.careevent",
            ),
        ),
    ]
