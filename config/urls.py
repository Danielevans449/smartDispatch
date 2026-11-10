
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
    distribusi_baru,
    buat_do,
    detail_do,
    splash,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    # Halaman utama langsung Splash
    path("", splash, name="beranda"),
    path("mulai/", splash, name="splash"),

    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="detection/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),

    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("distribusi-baru/", distribusi_baru, name="distribusi_baru"),
    path("buat-do/", buat_do, name="buat_do"),
    path("lupa-sandi/", lupa_sandi, name="lupa_sandi"),
    path("ganti-sandi/", ganti_sandi, name="ganti_sandi"),
    path("detail-do/<int:id>/", detail_do, name="detail_do"),
    path("do/<int:id>/", detail_do, name="do_digital"),

    path("ambil-foto/", ambil_foto, name="ambil_foto"),
    path("api/detect/", detect, name="detect"),
    path("api/simpan/", simpan, name="simpan"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
