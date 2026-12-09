"""Normalize GeoNames US.zip into the small offline gazetteer used by RouterB."""
import argparse
import csv
import gzip
import io
from pathlib import Path
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="GeoNames US.zip")
    parser.add_argument("output", type=Path, help="Destination CSV.gz")
    args = parser.parse_args()
    with ZipFile(args.source) as archive, archive.open("US.txt") as data, args.output.open("wb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as destination:
                writer = csv.writer(destination, lineterminator="\n")
                for line in io.TextIOWrapper(data, encoding="utf-8"):
                    fields = line.rstrip("\n").split("\t")
                    if fields[6] == "P" and fields[7] not in {"PPLH", "PPLQ", "PPLW", "PPLX"}:
                        writer.writerow([fields[1], fields[10], fields[5], fields[4], fields[14] or "0"])


if __name__ == "__main__":
    main()
