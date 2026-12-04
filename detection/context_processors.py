from django.urls import reverse, NoReverseMatch

# (label, nama_url, ikon lucide)
MENU = {
    'petugas': [
        ('Beranda', 'beranda', 'home'),
        ('Pengirim', 'pengirim', 'truck'),
        ('Penerima', 'penerima', 'package'),
        ('Riwayat', 'riwayat', 'clock'),
        ('Profil', 'profil', 'user'),
    ],
    'admin': [
        ('Beranda', 'beranda', 'home'),
        ('DO', 'do_list', 'file-text'),
        ('Pengguna', 'pengguna', 'users'),
        ('Profil', 'profil', 'user'),
    ],
    'driver': [
        ('Tugas', 'beranda', 'home'),
        ('Riwayat', 'riwayat', 'clock'),
        ('Profil', 'profil', 'user'),
    ],
}

TURUNAN = {
    'pengirim': ['/kirim/', '/buat-do/', '/ambil-foto/', '/detail-do/', '/do/'],
}

def menu(request):
    if not request.user.is_authenticated:
        return {}
    profile = getattr(request.user, 'profile', None)
    role = getattr(profile, 'role', 'petugas')
    items = []
    for label, name, icon in MENU.get(role, []):
        try:
            url = reverse(name)
        except NoReverseMatch:
            url = '#'  # halaman belum dibuat, biar nggak error
        items.append({
            'label': label, 'url': url, 'icon': icon,
            'active': url != '#' and request.path.startswith(url) and (url != '/' or request.path == '/'),
        })
    return {'menu_items': items, 'role': role}