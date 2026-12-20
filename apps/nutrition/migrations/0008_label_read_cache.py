# создано средствами Django 5.2.7, дата: 2026-10-24 23:43

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nutrition', '0007_food_energy_is_estimated'),
    ]

    operations = [
        migrations.CreateModel(
            name='LabelReadCache',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('key', models.CharField(max_length=128, unique=True)),
                ('kind', models.CharField(choices=[('photo', 'Фото этикетки'), ('page', 'Страница магазина')], max_length=10)),
                ('source', models.CharField(max_length=100)),
                ('result', models.JSONField()),
            ],
            options={
                'abstract': False,
            },
        ),
    ]
