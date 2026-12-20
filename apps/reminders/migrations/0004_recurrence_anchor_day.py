from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("reminders", "0003_vaccination_schedule")]
    operations = [
        migrations.AddField(
            model_name="reminder",
            name="recurrence_anchor_day",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
    ]
