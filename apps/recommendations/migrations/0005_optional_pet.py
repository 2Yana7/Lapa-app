# создано средствами Django 5.2.7, дата: 2026-10-24 23:49

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('pets', '0002_alter_pet_current_weight_kg_and_more'),
        ('recommendations', '0004_foodrecommendation_analysis_report'),
    ]

    operations = [
        migrations.AlterField(
            model_name='foodrecommendation',
            name='pet',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='recommendations', to='pets.pet'),
        ),
    ]
