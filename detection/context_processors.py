from django.urls import reverse, NoReverseMatch

# (label, ikon, nama url) -> nama url None = halaman belum dibuat
MENU = {
    "petugas": [
        ("Beranda", "bi-house", "beranda"),
        ("Pengirim", "bi-send", "distribusi_baru"),
        ("Penerima", "bi-box-arrow-in-down", None),
        ("Riwayat", "bi-clock-history", None),
        ("Profil", "bi-person", None),
    ],
    "admin": [
        ("Beranda", "bi-house", "beranda"),
        ("DO", "bi-file-earmark-text", None),
        ("Pengguna", "bi-people", None),
        ("Profil", "bi-person", None),
    ],
    "driver": [
        ("Tugas", "bi-house", "beranda"),
        ("Riwayat", "bi-clock-history", None),
        ("Profil", "bi-person", None),
    ],
}


def app_context(request):
    if not request.user.is_authenticated:
        return {}
    try:
        role = request.user.profile.role
    except Exception:
        role = "admin" if request.user.is_superuser else "petugas"

    menu = []
    for label, icon, name in MENU.get(role, MENU["petugas"]):
        try:
            url = reverse(name) if name else "#"
        except NoReverseMatch:
            url = "#"
        menu.append({"label": label, "icon": icon, "url": url, "name": name})
    return {"role": role, "menu": menu}