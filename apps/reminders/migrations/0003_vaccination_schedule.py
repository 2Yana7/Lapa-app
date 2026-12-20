import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("reminders", "0002_diary_completion")]

    operations = [
        migrations.AddField(model_name="reminder", name="valid_until", field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name="reminder", name="is_rabies", field=models.BooleanField(default=False)),
        migrations.AddField(model_name="reminder", name="preparation_days", field=models.PositiveSmallIntegerField(blank=True, null=True)),
        migrations.AddField(
            model_name="reminder",
            name="preparation_for",
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name="preparation", to="reminders.reminder",
            ),
        ),
    ]
