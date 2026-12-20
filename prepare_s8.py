"""Reconstruct the original Supplement S1 ZIP for the offline S8 replay."""
from pathlib import Path
import hashlib, io, zipfile

ROOT = Path(__file__).resolve().parent
R5 = "89fd1c6d9e7d047b15685da628a433ce63eeb227dcf583312dad064d166d6c16"
S1 = "e3c122c8fa767ed3fdda0731c0439c1c7bcbe1946703c4d76df62f2231d44bf4"

def verify(data, wanted, name):
    if hashlib.sha256(data).hexdigest() != wanted:
        raise ValueError(f"Unexpected checksum for {name}. Check the release and Python/zlib version.")

def main():
    target = ROOT / "Supplement_S1_R5.zip"
    if target.exists():
        verify(target.read_bytes(), S1, target.name)
        print("Verified existing", target.name)
        return
    data = (ROOT / "Replication_R5.zip").read_bytes()
    verify(data, R5, "Replication_R5.zip")
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(buf, "w") as dst:
        for item in src.namelist():
            if item.startswith("daily/"):
                entry = zipfile.ZipInfo(item[6:], (2026, 12, 17, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                entry.create_system = 3
                dst.writestr(entry, src.read(item), compress_type=zipfile.ZIP_DEFLATED, compresslevel=8)
    verify(buf.getvalue(), S1, target.name)
    with target.open("xb") as f:
        f.write(buf.getvalue())
    print("Created and verified", target.name, S1)

if __name__ == "__main__":
    main()
