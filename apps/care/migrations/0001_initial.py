# создано средствами Django 5.2.7, дата: 2026-10-17 13:43

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('pets', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='CareEvent',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('event_type', models.CharField(choices=[('vaccination', 'Прививка'), ('parasite_treatment', 'Обработка от паразитов'), ('medication', 'Приём лекарства'), ('vet_visit', 'Визит к ветеринару'), ('feeding', 'Кормление'), ('activity', 'Активность'), ('other', 'Другое')], max_length=30)),
                ('occurred_at', models.DateTimeField()),
                ('title', models.CharField(max_length=200)),
                ('description', models.TextField(blank=True)),
                ('metadata', models.JSONField(blank=True, default=dict)),
                ('pet', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='care_events', to='pets.pet')),
            ],
            options={
                'ordering': ['-occurred_at'],
            },
        ),
    ]
