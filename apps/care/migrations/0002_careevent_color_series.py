from django.core.validators import RegexValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("care", "0001_initial")]

    operations = [
        migrations.AddField("careevent", "series_id", models.UUIDField(null=True, blank=True, db_index=True, editable=False)),
        migrations.AddField("careevent", "color", models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", "Выберите цвет в формате #RRGGBB.")])),
    ]
