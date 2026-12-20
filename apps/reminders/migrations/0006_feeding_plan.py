import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("reminders", "0005_reminder_color_series"), ("nutrition", "0010_feeding_plan")]
    operations = [migrations.AddField("reminder", "feeding_plan", models.ForeignKey(
        on_delete=django.db.models.deletion.SET_NULL, null=True, blank=True,
        related_name="reminders", to="nutrition.feedingplan",
    ))]
