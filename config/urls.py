
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views

from detection.views import (
    detect,
    ganti_sandi,
    index,
    ambil_foto,
    lupa_sandi,
    simpan,
    kirim,
    buat_do,
    detail_do,
    splash,
)
from detection.views import (
    detect, ganti_sandi, index, ambil_foto, lupa_sandi, simpan,
    kirim, buat_do, detail_do, splash, pengirim,
)
from detection.views import (
    # ...yang lama...
    penerima, riwayat, profil,
)

from detection.views import do_list, persetujuan, pengguna, tambah_pengguna

from detection.views import (
    driver_detail, driver_foto, driver_jalan, driver_selesai, driver_riwayat,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    # Halaman utama langsung Splash
    path("", index, name="beranda"),
    path("mulai/", splash, name="splash"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="detection/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("do/", do_list, name="do_list"),
    path("do/<int:id>/selisih/", persetujuan, name="persetujuan"),
    path("pengguna/", pengguna, name="pengguna"),
    path("pengguna/tambah/", tambah_pengguna, name="tambah_pengguna"),


    # di urlpatterns:
    path("pengirim/", pengirim, name="pengirim"),

    path("penerima/", penerima, name="penerima"),
    path("riwayat/", riwayat, name="riwayat"),
    path("profil/", profil, name="profil"),
    
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),



    path("driver/riwayat/", driver_riwayat, name="driver_riwayat"),
    path("driver/do/<int:id>/", driver_detail, name="driver_detail"),
    path("driver/do/<int:id>/foto/", driver_foto, name="driver_foto"),
    path("driver/do/<int:id>/jalan/", driver_jalan, name="driver_jalan"),
    path("driver/do/<int:id>/selesai/", driver_selesai, name="driver_selesai"),

    path("kirim/", kirim, name="kirim"),
    path("buat-do/", buat_do, name="buat_do"),
    path("lupa-sandi/", lupa_sandi, name="lupa_sandi"),
    path("ganti-sandi/", ganti_sandi, name="ganti_sandi"),
    path("detail-do/<int:id>/", detail_do, name="detail_do"),
    path("do/<int:id>/", detail_do, name="do_digital"),

    path("ambil-foto/", ambil_foto, name="ambil_foto"),
    path("api/detect/", detect, name="detect"),
    path("api/simpan/", simpan, name="simpan"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
