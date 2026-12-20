from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("nutrition", "0010_feeding_plan")]
    operations = [migrations.AddField("food", "is_favorite", models.BooleanField(default=False))]
