# создано средствами Django 5.2.7, дата: 2026-10-17 13:43

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('nutrition', '0001_initial'),
        ('pets', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='FoodRecommendation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('score', models.PositiveSmallIntegerField()),
                ('verdict', models.CharField(choices=[('suitable', 'Подходит'), ('conditional', 'Условно подходит'), ('unsuitable', 'Не рекомендуется')], max_length=20)),
                ('explanation', models.TextField()),
                ('rule_results', models.JSONField(default=list)),
                ('ruleset_version', models.CharField(max_length=100)),
                ('food', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='recommendations', to='nutrition.food')),
                ('pet', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='recommendations', to='pets.pet')),
            ],
            options={
                'ordering': ['-created_at'],
            },
        ),
    ]
