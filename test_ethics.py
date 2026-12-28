from detection.ethics_guard import assess, can_confirm

ragu = assess([0.52, 0.55, 0.6, 0.9])   # banyak yang ragu
yakin = assess([0.9, 0.88, 0.92, 0.95])
kosong = assess([])

assert ragu["needs_review"] and not can_confirm(ragu, False)
assert can_confirm(ragu, True)           # boleh setelah petugas review
assert not yakin["needs_review"] and can_confirm(yakin, False)
assert kosong["needs_review"]
print("Semua tes etika lulus")