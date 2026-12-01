from django.contrib import admin

from procurement.models import CropPrice, Procurement, ProcurementCentre, Slot

admin.site.register(ProcurementCentre)
admin.site.register(Slot)
admin.site.register(CropPrice)
admin.site.register(Procurement)
