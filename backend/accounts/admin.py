from django.contrib import admin

from accounts.models import FarmerProfile, StaffProfile, User

admin.site.register(User)
admin.site.register(FarmerProfile)
admin.site.register(StaffProfile)
