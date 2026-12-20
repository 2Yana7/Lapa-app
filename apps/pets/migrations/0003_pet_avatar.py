from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pets", "0002_alter_pet_current_weight_kg_and_more")]

    operations = [
        migrations.AddField(
            model_name="pet",
            name="avatar",
            field=models.TextField(blank=True),
        ),
    ]
