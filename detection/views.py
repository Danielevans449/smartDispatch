import base64
import io
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Max
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from PIL import Image, ImageDraw, ImageOps
from ultralytics import YOLO

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import SetPasswordForm
from django.db.models import Max, Q
from .models import PermintaanReset  # gabung ke import models yang udah ada

from .models import (AnggotaDistribusi, DeliveryOrder, Distribusi, ItemDO,
                     NOMOR_DO_AWAL, Verifikasi)
from datetime import date
from functools import wraps
from django.utils import timezone
from .models import Profile


ML_DIR = Path(__file__).resolve().parent / "ml"

# satu model, dua class (Hollow dan Pipe)
model = YOLO(str(ML_DIR / "Training.pt"))
print("CLASS MODEL:", model.names)

CONF = 0.68
WARNA = {"pipe": (0, 200, 0), "hollow": (255, 140, 0)}


def role_user(user):
    try:
        return user.profile.role
    except Exception:
        return "admin" if user.is_superuser else "petugas"

def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def w(request, *a, **k):
            if not request.user.is_authenticated:
                return redirect(f"{settings.LOGIN_URL}?next={request.path}")
            if role_user(request.user) not in roles:
                return redirect("beranda")
            return fn(request, *a, **k)
        return w
    return deco


def no_urut_berikut():
    m = DeliveryOrder.objects.aggregate(m=Max("no_urut"))["m"]
    return NOMOR_DO_AWAL if m is None else m + 1


STATUS = (("menunggu", "Menunggu"), ("dikirim", "Dikirim"), ("selesai", "Selesai"))


def _daftar_do(user, q="", sebagai="pengirim"):
    if sebagai == "penerima":
        qs = DeliveryOrder.objects.filter(
            distribusi__anggota__user=user, distribusi__anggota__peran="penerima")
    elif sebagai == "semua":
        qs = DeliveryOrder.objects.filter(
            Q(pengirim=user) | Q(distribusi__anggota__user=user))
    else:
        qs = DeliveryOrder.objects.filter(pengirim=user)
    qs = qs.select_related("distribusi").distinct().order_by("-id")

    angka = "".join(c for c in q if c.isdigit())
    if angka:
        qs = qs.filter(no_urut=int(angka))
    daftar = list(qs)

    total = {}
    for v in Verifikasi.objects.filter(do__in=daftar):
        total[v.do_id] = total.get(v.do_id, 0) + v.total_final

    for do in daftar:
        do.kode = f"DO-{do.no_urut:04d}"
        do.total_barang = total.get(do.id, 0)
        if do.status == "selesai":
            do.status_ui = "selesai"
        else:
            do.status_ui = "dikirim" if do.id in total else "menunggu"  # sementara
        do.selisih = False  # nanti diisi dari data penerimaan
    return daftar


def _kelompok(daftar, pilih):
    groups = []
    for kode, judul in STATUS:
        if pilih and kode not in pilih:
            continue
        items = [d for d in daftar if d.status_ui == kode]
        if items:
            groups.append((judul, kode, items))
    return groups

@role_required("petugas")
def penerima(request):
    q = request.GET.get("q", "").strip()
    pilih = request.GET.getlist("status")
    daftar = _daftar_do(request.user, q, sebagai="penerima")
    return render(request, "detection/penerima.html",
                  {"groups": _kelompok(daftar, pilih), "q": q, "pilih": pilih})


FILTER_RIWAYAT = (("semua", "Semua"), ("selesai", "Selesai"), ("selisih", "Selisih"))

@role_required("petugas")
def riwayat(request):
    q = request.GET.get("q", "").strip()
    f = request.GET.get("f", "semua")
    daftar = _daftar_do(request.user, q, sebagai="semua")
    if f == "selesai":
        daftar = [d for d in daftar if d.status_ui == "selesai"]
    elif f == "selisih":
        daftar = [d for d in daftar if d.selisih]
    return render(request, "detection/riwayat.html",
                  {"daftar": daftar, "q": q, "f": f, "filters": FILTER_RIWAYAT})


@login_required
def profil(request):
    return render(request, "detection/profil.html",
                  {"profile": getattr(request.user, "profile", None)})


@login_required
def index(request):
    role = role_user(request.user)
    if role == "admin":
        return _beranda_admin(request)
    if role == "driver":
        return _beranda_driver(request)
    if role != "petugas":
        return HttpResponse(f"Beranda {role} (belum dibuat)")

    
    daftar = _daftar_do(request.user)
    hitung = {k: sum(1 for d in daftar if d.status_ui == k) for k, _ in STATUS}
    return render(request, "detection/beranda_petugas.html", {
        "nama": request.user.first_name or request.user.get_username(),
        "hitung": hitung,
        "aktif": hitung["menunggu"] + hitung["dikirim"],
        "total_barang": sum(d.total_barang for d in daftar),
        "terbaru": daftar[:3],
    })


@role_required("petugas")
def pengirim(request):
    q = request.GET.get("q", "").strip()
    pilih = request.GET.getlist("status")
    daftar = _daftar_do(request.user, q)

    groups = []
    for kode, judul in STATUS:
        if pilih and kode not in pilih:
            continue
        items = [d for d in daftar if d.status_ui == kode]
        if items:
            groups.append((judul, kode, items))
    return render(request, "detection/pengirim.html",
                  {"groups": groups, "q": q, "pilih": pilih})

@role_required("petugas")
def kirim(request):
    petugas = User.objects.filter(profile__role="petugas").exclude(id=request.user.id)
    if request.method == "POST":
        p = request.POST
        konsignee = p.get("konsignee", "").strip()
        d = Distribusi.objects.create(
            kapal=p.get("kapal", "").strip(),
            shipper=p.get("shipper", "").strip(),
            konsignee=konsignee,
            tujuan=konsignee,                 # tujuan = consignee, sesuai formulir
            eta=p.get("eta") or None,
            dibuat_oleh=request.user,
        )
        AnggotaDistribusi.objects.create(distribusi=d, user=request.user, peran="pengirim")
        for peran in ("pengirim", "penerima"):
            for uid in p.getlist(peran):
                AnggotaDistribusi.objects.get_or_create(distribusi=d, user_id=uid, peran=peran)
        return redirect(f"/buat-do/?distribusi={d.id}")
    return render(request, "detection/kirim.html", {"petugas": petugas})


@role_required("petugas")
def buat_do(request):
    if not (request.GET.get("distribusi") or "").isdigit():
        return redirect("kirim")
    d = get_object_or_404(Distribusi, id=request.GET["distribusi"],
                          anggota__user=request.user, anggota__peran="pengirim")
    drivers = User.objects.filter(profile__role="driver").select_related("profile")
    error = ""

    if request.method == "POST":
        p = request.POST
        angka = "".join(c for c in p.get("no_do", "") if c.isdigit())
        no_urut = int(angka) if angka else no_urut_berikut()

        if DeliveryOrder.objects.filter(no_urut=no_urut).exists():
            error = f"Nomor D/O {no_urut} sudah dipakai. Gunakan nomor lain."
        else:
            do = DeliveryOrder.objects.create(
                distribusi=d, pengirim=request.user, no_urut=no_urut,
                nomor_trip=d.do_set.count() + 1,
                palka=p.get("palka", "").strip().upper(),
                no_truk=p.get("no_truk", "").strip().upper(),
                driver_id=p.get("driver") or None,
                tanggal_kirim=p.get("tanggal") or None,
                jam_kirim=p.get("jam") or None,
            )
            for desk, jml, sat, ket in zip(p.getlist("deskripsi"), p.getlist("jumlah"),
                                           p.getlist("satuan"), p.getlist("keterangan")):
                if desk.strip():
                    ItemDO.objects.create(
                        do=do, deskripsi=desk.strip(),
                        jumlah=int(jml) if jml.isdigit() else 0,
                        satuan=sat.strip().upper() or "PKGS",
                        keterangan=ket.strip(),
                    )
            return redirect(f"/ambil-foto/?do={do.id}")

    return render(request, "detection/buat_do.html", {
        "d": d, "trip": d.do_set.count() + 1,
        "no_do": no_urut_berikut(),
        "drivers": drivers, "error": error,
        "hari_ini": date.today().isoformat(),
        "nilai": request.POST if request.method == "POST" else {},
    })


@role_required("petugas")
def ambil_foto(request):
    if not (request.GET.get("do") or "").isdigit():
        return redirect("beranda")
    do = get_object_or_404(DeliveryOrder, id=request.GET["do"], pengirim=request.user)
    return render(request, "detection/ambil_foto.html", {"do": do})


@csrf_exempt  # sementara buat testing
@role_required("petugas")
def simpan(request):
    if request.method != "POST" or "foto" not in request.FILES:
        return JsonResponse({"error": "Kirim foto lewat key 'foto' via POST"}, status=400)
    do = get_object_or_404(DeliveryOrder, id=request.POST.get("batch"), pengirim=request.user)
    v = Verifikasi.objects.create(
        batch=do.no_do, do=do,
        pipe_ai=int(request.POST.get("pipe_ai", 0)),
        hollow_ai=int(request.POST.get("hollow_ai", 0)),
        pipe_final=int(request.POST.get("pipe_final", 0)),
        hollow_final=int(request.POST.get("hollow_final", 0)),
        foto=request.FILES["foto"],
        foto_hasil=request.FILES.get("foto_hasil"),
    )
    return JsonResponse({"id": v.id, "total": v.total_final})


@login_required
def detail_do(request, id):
    do = get_object_or_404(DeliveryOrder, id=id)
    boleh = (role_user(request.user) == "admin"
             or do.driver_id == request.user.id
             or (do.distribusi and do.distribusi.anggota.filter(user=request.user).exists()))
    if not boleh:
        return HttpResponse("Tidak punya akses", status=403)
    return render(request, "detection/do_digital.html", {"do": do})


@csrf_exempt  # sementara buat testing
@role_required("petugas")
def detect(request):
    if request.method != "POST" or "image" not in request.FILES:
        return JsonResponse({"error": "Kirim file dengan key 'image' via POST"}, status=400)

    # exif_transpose biar foto dari HP nggak miring/kebalik
    img = ImageOps.exif_transpose(Image.open(request.FILES["image"])).convert("RGB")

    r = model.predict(img, conf=CONF, imgsz=1280, verbose=False)[0]

    draw = ImageDraw.Draw(img)
    tebal = max(3, img.width // 250)
    jumlah = {"pipe": 0, "hollow": 0}

    for box, cls, skor in zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist()):
        nama = r.names[int(cls)].lower()  # "Hollow" -> "hollow"
        if nama not in jumlah:
            continue
        jumlah[nama] += 1
        draw.rectangle(box, outline=WARNA[nama], width=tebal)
        draw.text((box[0], box[1] - 14), f"{skor:.2f}", fill=WARNA[nama])

    # kecilkan biar ringan dikirim balik
    img.thumbnail((1280, 1280))

    # kecilkan biar ringan dikirim balik
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    data_url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

    return JsonResponse({
        "total": jumlah["pipe"] + jumlah["hollow"],
        "per_jenis": {"steel_pipe": jumlah["pipe"], "steel_hollow": jumlah["hollow"]},
        "image": data_url,
    })

def splash(request):
    if request.user.is_authenticated:
        return redirect("beranda")
    return render(request, "detection/splash.html")


def lupa_sandi(request):
    terkirim = False
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        if user and not PermintaanReset.objects.filter(user=user, status="baru").exists():
            PermintaanReset.objects.create(email=email, user=user)
        terkirim = True  # pesan sama walau email nggak terdaftar, biar nggak bocorin data akun
    return render(request, "detection/lupa_sandi.html", {"terkirim": terkirim})


@login_required
def ganti_sandi(request):
    berhasil = False
    form = SetPasswordForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        update_session_auth_hash(request, request.user)  # biar nggak ke-logout
        berhasil = True
        form = SetPasswordForm(request.user)
    return render(request, "detection/ganti_sandi.html", {"form": form, "berhasil": berhasil})

def admin_required(fn):
    @login_required
    @wraps(fn)
    def w(request, *a, **k):
        if role_user(request.user) != "admin":
            return HttpResponse("Tidak punya akses", status=403)
        return fn(request, *a, **k)
    return w


def _do_admin(q="", status=""):
    qs = DeliveryOrder.objects.select_related("distribusi").prefetch_related("items").order_by("-id")
    angka = "".join(c for c in q if c.isdigit())
    if angka:
        qs = qs.filter(no_urut=int(angka))
    daftar = list(qs)

    total = {}
    for v in Verifikasi.objects.filter(do__in=daftar):
        total[v.do_id] = total.get(v.do_id, 0) + v.total_final

    for do in daftar:
        do.kode = f"DO-{do.no_urut:04d}"
        do.total_barang = total.get(do.id, 0)
        do.status_ui = "selesai" if do.status == "selesai" else ("dikirim" if do.id in total else "menunggu")
        do.selisih_abs = abs(do.total_selisih)
    if status:
        daftar = [d for d in daftar if d.status_ui == status]
    return daftar


def _beranda_admin(request):
    daftar = _do_admin()
    hari = timezone.localdate()
    perlu_do = [d for d in daftar if d.selisih_pending]
    reset = list(PermintaanReset.objects.filter(status="baru")[:5])
    return render(request, "detection/beranda_admin.html", {
        "nama": request.user.first_name or "Admin",
        "bulan_ini": DeliveryOrder.objects.filter(
            dibuat__year=hari.year, dibuat__month=hari.month).count(),
        "dikirim": sum(1 for d in daftar if d.status_ui == "dikirim"),
        "selisih": len(perlu_do),
        "reset_baru": PermintaanReset.objects.filter(status="baru").count(),
        "perlu_do": perlu_do[:3],
        "reset": reset[:2],
        "aktivitas": daftar[:3],
    })


FILTER_DO = (("", "Semua"), ("menunggu", "Menunggu"), ("dikirim", "Dikirim"), ("selesai", "Selesai"))


@admin_required
def do_list(request):
    q = request.GET.get("q", "").strip()
    st = request.GET.get("status", "")
    return render(request, "detection/do_list.html", {
        "daftar": _do_admin(q, st), "q": q, "st": st, "filters": FILTER_DO})


@admin_required
def persetujuan(request, id):
    do = get_object_or_404(DeliveryOrder.objects.select_related("distribusi"), id=id)
    if request.method == "POST":
        aksi = request.POST.get("aksi")
        if aksi == "setujui":
            do.selisih_status, do.status = "disetujui", "selesai"
        elif aksi == "ulang":
            do.selisih_status = "cek_ulang"
        do.save()
        return redirect("do_list")

    rows = list(do.items.all())
    for i in rows:
        i.selisih = None if i.jumlah_terima is None else i.jumlah_terima - i.jumlah
    return render(request, "detection/persetujuan.html", {
        "do": do, "rows": rows,
        "tot_kirim": sum(i.jumlah for i in rows),
        "tot_terima": sum(i.jumlah_terima or 0 for i in rows),
        "tot_selisih": do.total_selisih,
        "verif": do.verifikasi.first(),
    })


@admin_required
def pengguna(request):
    q = request.GET.get("q", "").strip()
    qs = User.objects.select_related("profile").filter(profile__isnull=False).order_by("first_name", "username")
    if q:
        qs = qs.filter(Q(first_name__icontains=q) | Q(username__icontains=q) | Q(email__icontains=q))
    return render(request, "detection/pengguna.html", {"daftar": qs, "q": q})


@admin_required
def tambah_pengguna(request):
    error, nilai = "", request.POST if request.method == "POST" else {}
    if request.method == "POST":
        p = request.POST
        nama, email = p.get("nama", "").strip(), p.get("email", "").strip().lower()
        role, sandi = p.get("role", "petugas"), p.get("sandi", "")
        if not nama or not email:
            error = "Nama dan email wajib diisi."
        elif role not in ("admin", "petugas", "driver"):
            error = "Role tidak valid."
        elif len(sandi) < 8:
            error = "Kata sandi minimal 8 karakter."
        elif User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            error = "Email sudah terdaftar."
        else:
            u = User.objects.create_user(username=email, email=email, password=sandi, first_name=nama)
            Profile.objects.update_or_create(user=u, defaults={"role": role, "no_hp": p.get("hp", "").strip()})
            return redirect("pengguna")
    return render(request, "detection/tambah_pengguna.html", {"error": error, "nilai": nilai})

# ===================== DRIVER =====================

FASE_UI = {
    "siap": ("menunggu", "Siap Berangkat"),
    "jalan": ("dikirim", "Dalam Perjalanan"),
    "selesai": ("selesai", "Selesai"),
}


def _siapkan_do(do):
    do.kode = f"DO-{do.no_urut:04d}" if do.no_urut is not None else f"DO-{do.id}"
    do.total_barang = sum(i.jumlah for i in do.items.all())
    if do.status == "selesai":
        do.fase = "selesai"
    elif do.foto_driver:
        do.fase = "jalan"
    else:
        do.fase = "siap"
    do.badge, do.fase_label = FASE_UI[do.fase]
    return do


def _do_driver(user):
    qs = (DeliveryOrder.objects.filter(driver=user)
          .select_related("distribusi").prefetch_related("items").order_by("-id"))
    return [_siapkan_do(d) for d in qs]


def _do_milik_driver(request, id):
    do = get_object_or_404(
        DeliveryOrder.objects.select_related("distribusi").prefetch_related("items"),
        id=id, driver=request.user)
    return _siapkan_do(do)


def _beranda_driver(request):
    daftar = _do_driver(request.user)
    aktif = [d for d in daftar if d.fase != "selesai"]
    aktif.sort(key=lambda d: d.fase != "jalan")  # yang sedang jalan paling atas
    return render(request, "detection/beranda_driver.html", {
        "nama": request.user.first_name or request.user.get_username(),
        "utama": aktif[0] if aktif else None,
        "lainnya": aktif[1:],
        "jumlah_aktif": len(aktif),
        "jumlah_selesai": sum(1 for d in daftar if d.fase == "selesai"),
        "menu": "beranda",
    })


@role_required("driver")
def driver_detail(request, id):
    do = _do_milik_driver(request, id)
    return render(request, "detection/driver_detail.html", {"do": do, "menu": "beranda"})


@role_required("driver")
def driver_foto(request, id):
    do = _do_milik_driver(request, id)
    if do.fase == "selesai":
        return redirect("driver_detail", id=do.id)
    if request.method == "POST" and request.FILES.get("foto"):
        do.foto_driver = request.FILES["foto"]
        do.status = "dikirim"
        do.save()
        return redirect("driver_jalan", id=do.id)
    return render(request, "detection/driver_foto.html", {"do": do, "menu": "beranda"})


@role_required("driver")
def driver_jalan(request, id):
    do = _do_milik_driver(request, id)
    if do.fase == "selesai":
        return redirect("driver_selesai", id=do.id)
    if do.fase == "siap":
        return redirect("driver_foto", id=do.id)
    if request.method == "POST":
        do.status = "selesai"
        do.konfirmasi_kirim = True
        do.save()
        return redirect("driver_selesai", id=do.id)
    return render(request, "detection/driver_jalan.html", {
        "do": do, "verif": do.verifikasi.first(), "menu": "beranda"})


@role_required("driver")
def driver_selesai(request, id):
    do = _do_milik_driver(request, id)
    if do.fase != "selesai":
        return redirect("driver_detail", id=do.id)
    return render(request, "detection/driver_selesai.html", {"do": do})


@role_required("driver")
def driver_riwayat(request):
    daftar = [d for d in _do_driver(request.user) if d.fase == "selesai"]
    return render(request, "detection/driver_riwayat.html", {"daftar": daftar, "menu": "riwayat"})