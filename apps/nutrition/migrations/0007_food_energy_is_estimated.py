# создано средствами Django 5.2.7, дата: 2026-10-24 22:24

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nutrition', '0006_food_source_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='food',
            name='energy_is_estimated',
            field=models.BooleanField(default=False),
        ),
    ]
