from django.contrib import admin
from .models import Verifikasi, Profile, Distribusi, AnggotaDistribusi, DeliveryOrder

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "perusahaan", "no_hp")
    list_filter = ("role",)

class AnggotaInline(admin.TabularInline):
    model = AnggotaDistribusi
    extra = 0


@admin.register(Distribusi)
class DistribusiAdmin(admin.ModelAdmin):
    list_display = ("kapal", "tujuan", "shipper", "konsignee")
    inlines = [AnggotaInline]


@admin.register(DeliveryOrder)
class DOAdmin(admin.ModelAdmin):
    list_display = ("no_urut", "distribusi", "nomor_trip", "pengirim", "penerima", "status")


admin.site.register(Verifikasi)

from .models import PermintaanReset
admin.site.register(PermintaanReset)