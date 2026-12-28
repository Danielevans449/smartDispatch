from django.db import models
from django.contrib.auth.models import User

class Verifikasi(models.Model):
    batch = models.CharField(max_length=100, default="Batch 1")
    pipe_ai = models.PositiveIntegerField(default=0)
    hollow_ai = models.PositiveIntegerField(default=0)
    pipe_final = models.PositiveIntegerField(default=0)
    hollow_final = models.PositiveIntegerField(default=0)
    foto = models.ImageField(upload_to="verifikasi/")
    foto_hasil = models.ImageField(
        upload_to="verifikasi/hasil/",
        null=True,
        blank=True,
    )
    dibuat = models.DateTimeField(auto_now_add=True)
    do = models.ForeignKey("DeliveryOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="verifikasi")
    jenis_foto = models.CharField(max_length=10, choices=[("muat", "Muat"), ("terima", "Terima")], default="muat")
    

    @property
    def total_final(self):
        return self.pipe_final + self.hollow_final

    def __str__(self):
        return f"{self.batch} - {self.total_final} barang"
    
class Profile(models.Model):
    ROLE = [("admin", "Admin"), ("petugas", "Petugas"), ("driver", "Driver")]
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLE, default="petugas")
    no_hp = models.CharField(max_length=20, blank=True)
    perusahaan = models.CharField(max_length=100, blank=True)  # PT driver, mis. GM

    def __str__(self):
        return f"{self.user.username} ({self.role})"

NOMOR_DO_AWAL = 1  # ganti 4805 kalau mau nyambung ke DO fisik


class Distribusi(models.Model):
    kapal = models.CharField(max_length=100)
    shipper = models.CharField(max_length=150)
    konsignee = models.CharField(max_length=150)
    tujuan = models.CharField(max_length=150)
    dibuat_oleh = models.ForeignKey(User, on_delete=models.PROTECT, related_name="distribusi_dibuat")
    dibuat = models.DateTimeField(auto_now_add=True)
    eta = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.kapal} → {self.tujuan}"


class AnggotaDistribusi(models.Model):  # association class
    PERAN = [("pengirim", "Pengirim"), ("penerima", "Penerima")]
    distribusi = models.ForeignKey(Distribusi, on_delete=models.CASCADE, related_name="anggota")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    peran = models.CharField(max_length=10, choices=PERAN)

    class Meta:
        unique_together = ("distribusi", "user", "peran")


class DeliveryOrder(models.Model):
    STATUS = [("menunggu", "Menunggu"), ("dikirim", "Dikirim"), ("selesai", "Selesai")]
    distribusi = models.ForeignKey(
    Distribusi,
    null=True,
    blank=True,
    on_delete=models.CASCADE,
        related_name="do_set",
    )

    no_urut = models.PositiveIntegerField(
        unique=True,
        null=True,
        blank=True,
    )

    nomor_trip = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    pengirim = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="do_pengirim",
    )
    palka = models.CharField(max_length=20, blank=True)
    no_truk = models.CharField(max_length=20, blank=True)
    driver = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="do_driver")
    penerima = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="do_penerima")
    status = models.CharField(max_length=10, choices=STATUS, default="menunggu")
    dibuat = models.DateTimeField(auto_now_add=True)

    tanggal_kirim = models.DateField(null=True, blank=True)
    jam_kirim = models.TimeField(null=True, blank=True)
    selisih_status = models.CharField(max_length=10, blank=True, default="")  # "", "disetujui", "cek_ulang"
    konfirmasi_kirim = models.BooleanField(default=False)
    konfirmasi_terima = models.BooleanField(default=False)
    foto_driver = models.ImageField(upload_to="driver/", null=True, blank=True)

    @property
    def ada_selisih(self):
        return any(i.jumlah_terima is not None and i.jumlah_terima != i.jumlah
                   for i in self.items.all())

    @property
    def total_selisih(self):
        return sum(i.jumlah_terima - i.jumlah for i in self.items.all()
                   if i.jumlah_terima is not None)

    @property
    def selisih_pending(self):
        return self.ada_selisih and self.selisih_status == ""

    @property
    def pt_driver(self):
        p = getattr(self.driver, "profile", None) if self.driver_id else None
        return p.perusahaan if p else ""

    @property
    def no_do(self):
        return f"{self.no_urut:04d}" if self.no_urut is not None else "-"

    @property
    def jumlah_pipe(self):
        return self.verifikasi.aggregate(t=models.Sum("pipe_final"))["t"] or 0

    @property
    def jumlah_hollow(self):
        return self.verifikasi.aggregate(t=models.Sum("hollow_final"))["t"] or 0

class PermintaanReset(models.Model):
    email = models.EmailField()
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=10, default="baru")  # baru / selesai
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

class ItemDO(models.Model):
    do = models.ForeignKey(DeliveryOrder, on_delete=models.CASCADE, related_name="items")
    deskripsi = models.CharField(max_length=200)
    jumlah = models.PositiveIntegerField(default=0)
    satuan = models.CharField(max_length=20, default="PKGS")
    keterangan = models.CharField(max_length=150, blank=True)
    jumlah_terima = models.PositiveIntegerField(null=True, blank=True)
    barang = models.ForeignKey("Barang", null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        ordering = ["id"]

class Barang(models.Model):
    jenis = models.CharField(max_length=100)
    spesifikasi = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return self.jenis


class HasilDeteksi(models.Model):
    foto = models.ForeignKey(Verifikasi, on_delete=models.CASCADE, related_name="hasil_deteksi")
    jenis_barang = models.CharField(max_length=100)
    jumlah = models.PositiveIntegerField(default=0)
    tingkat_keyakinan = models.FloatField(default=0)


class BuktiPengiriman(models.Model):
    do = models.ForeignKey(DeliveryOrder, on_delete=models.CASCADE, related_name="bukti")
    foto = models.ImageField(upload_to="driver/")
    waktu_unggah = models.DateTimeField(auto_now_add=True)


class PengecekanSelisih(models.Model):
    do = models.OneToOneField(DeliveryOrder, on_delete=models.CASCADE, related_name="pengecekan")
    catatan = models.TextField(blank=True)
    konfirmasi_pengirim = models.BooleanField(default=False)
    konfirmasi_penerima = models.BooleanField(default=False)
    konfirmasi_admin = models.BooleanField(default=False)