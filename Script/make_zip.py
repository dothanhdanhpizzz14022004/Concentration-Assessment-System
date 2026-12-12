import os
import zipfile

BUNDLE = r"D:\DOANCHUYENNGANH\Master\Dataset\bundle"
OUT = r"D:\DOANCHUYENNGANH\Master\Dataset\bundle_kaggle.zip"

n = 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BUNDLE):
        for f in files:
            full = os.path.join(root, f)
            arc = os.path.relpath(full, BUNDLE).replace(os.sep, "/")
            z.write(full, arc)
            n += 1
print("Đã nén", n, "file vào", OUT)
