import uuid

from django.core.validators import RegexValidator
from django.db import migrations, models


def assign_series(apps, schema_editor):
    Reminder = apps.get_model("reminders", "Reminder")
    CareEvent = apps.get_model("care", "CareEvent")
    for reminder in Reminder.objects.using(schema_editor.connection.alias).all().iterator():
        series = uuid.uuid4()
        Reminder.objects.using(schema_editor.connection.alias).filter(pk=reminder.pk).update(series_id=series)
        if reminder.completed_event_id and reminder.recurrence_rule:
            CareEvent.objects.using(schema_editor.connection.alias).filter(pk=reminder.completed_event_id).update(series_id=series)


class Migration(migrations.Migration):
    dependencies = [("care", "0002_careevent_color_series"), ("reminders", "0004_recurrence_anchor_day")]

    operations = [
        migrations.AddField("reminder", "series_id", models.UUIDField(null=True, db_index=True, editable=False)),
        migrations.AddField("reminder", "color", models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "Выберите цвет в формате #RRGGBB.")])),
        migrations.RunPython(assign_series, migrations.RunPython.noop),
        migrations.AlterField("reminder", "series_id", models.UUIDField(default=uuid.uuid4, db_index=True, editable=False)),
    ]
