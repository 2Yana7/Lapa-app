from django.db import migrations, models


def mark_initial_weights(apps, schema_editor):
    Pet = apps.get_model("pets", "Pet")
    WeightRecord = apps.get_model("pets", "WeightRecord")
    database = schema_editor.connection.alias
    records = WeightRecord.objects.using(database)

    for pet in Pet.objects.using(database).only("pk", "created_at", "current_weight_kg").iterator():
        first_saved = records.filter(pet_id=pet.pk).order_by("created_at", "pk").first()
        if first_saved:
            records.filter(pk=first_saved.pk).update(is_initial=True)
        else:
            records.create(
                pet_id=pet.pk,
                measured_at=pet.created_at,
                weight_kg=pet.current_weight_kg,
                is_initial=True,
            )


class Migration(migrations.Migration):
    dependencies = [("pets", "0005_pet_weight_goal_start")]

    operations = [
        migrations.AddField(model_name="weightrecord", name="is_initial", field=models.BooleanField(default=False)),
        migrations.RunPython(mark_initial_weights, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="weightrecord",
            constraint=models.UniqueConstraint(
                fields=("pet",), condition=models.Q(is_initial=True), name="one_initial_weight_per_pet",
            ),
        ),
    ]
