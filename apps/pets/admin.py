from django.contrib import admin

from .models import Allergy, ChronicCondition, Pet, WeightRecord

admin.site.register(Pet)
admin.site.register(Allergy)
admin.site.register(ChronicCondition)
admin.site.register(WeightRecord)

