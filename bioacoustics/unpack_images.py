"""Unpacks images_partNN.zip into trackb_v0\\images\\ and deletes the zips.
Run from the Spectrogram Benchmark folder:  python unpack_images.py"""
import glob, os, zipfile
here = os.path.dirname(os.path.abspath(__file__))
parts = sorted(glob.glob(os.path.join(here, "images_part*.zip")))
n = 0
for p in parts:
    with zipfile.ZipFile(p) as z:
        z.extractall(os.path.join(here, "trackb_v0")); n += len(z.namelist())
    os.remove(p)
print(f"unpacked {n} images from {len(parts)} parts into trackb_v0\\images")
