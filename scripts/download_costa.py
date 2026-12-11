"""Download only the COSTA centerline graphs from the VesselTok data release.

The official archive (VesselTok_Data_Release.zip on Hugging Face) is ~33 GB,
but the COSTA centerline graphs inside it are only ~54 MB. A zip file keeps a
table of contents at its end, so we can read that table and then fetch just the
COSTA files with HTTP range requests -- no need to download the whole archive.

Usage:
    python scripts/download_costa.py --out data/costa

Result:
    data/costa/COSTA_*.vtp      (355 centerline graphs)
    data/costa/RELEASE_README.txt
"""
import argparse
import io
import os
import urllib.request
import zipfile

URL = ("https://huggingface.co/datasets/chinmay55/VesselTok-data/"
       "resolve/main/VesselTok_Data_Release.zip")
PREFIX = "VesselTok_Data_Release/all_centerlines/COSTA_"
EXPECTED = 355


class HttpRangeFile(io.RawIOBase):
    """A read-only, seekable file object backed by HTTP range requests."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
        self.size = int(head.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.size}[whence]
        self.pos = base + offset
        return self.pos

    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        req = urllib.request.Request(
            self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        data = urllib.request.urlopen(req).read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="data/costa", help="output directory")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)

    remote = io.BufferedReader(HttpRangeFile(URL), buffer_size=1 << 20)
    with zipfile.ZipFile(remote) as archive:
        wanted = [m for m in archive.infolist()
                  if m.filename.startswith(PREFIX) and m.filename.endswith(".vtp")]
        wanted += [m for m in archive.infolist() if m.filename.endswith("RELEASE_README.txt")]
        print(f"Found {len(wanted) - 1} COSTA graphs "
              f"({sum(m.compress_size for m in wanted) / 1e6:.1f} MB to download)")

        for i, member in enumerate(wanted, 1):
            target = os.path.join(args.out, os.path.basename(member.filename))
            if os.path.exists(target) and os.path.getsize(target) == member.file_size:
                continue  # already downloaded (lets you resume after an interruption)
            with archive.open(member) as src, open(target, "wb") as dst:
                dst.write(src.read())
            if i % 25 == 0 or i == len(wanted):
                print(f"  {i}/{len(wanted)}")

    n = len([f for f in os.listdir(args.out) if f.endswith(".vtp")])
    print(f"Done: {n} .vtp files in {args.out}")
    if n != EXPECTED:
        print(f"WARNING: expected {EXPECTED} COSTA graphs, got {n}")


if __name__ == "__main__":
    main()
