# создано средствами Django 5.2.7, дата: 2026-10-17 14:54

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nutrition', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='food',
            name='is_for_neutered',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='food',
            name='life_stage',
            field=models.CharField(choices=[('all', 'Для всех возрастов'), ('junior', 'Для растущих животных'), ('adult', 'Для взрослых животных'), ('senior', 'Для пожилых животных')], default='all', max_length=10),
        ),
        migrations.AddField(
            model_name='food',
            name='owner',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='foods', to=settings.AUTH_USER_MODEL),
        ),
    ]
