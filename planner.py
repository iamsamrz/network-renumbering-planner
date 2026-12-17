"""Plan IPv4 renumbering by preserving each assignment's host offset."""

import argparse
import csv
import sys
from collections import Counter
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Site:
    source: IPv4Network
    destination: IPv4Network
    reserved: frozenset


@dataclass
class Mapping:
    site: str
    device: str
    old_ip: IPv4Address
    new_ip: Optional[IPv4Address] = None
    issue: str = ""


def read_csv(path, columns):
    """Yield the starting line number and fields of each nonblank record."""
    reader = None
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, [])
            if len(header) != len(columns) or set(header) != set(columns):
                raise ValueError(f"{path}: expected columns {', '.join(columns)}")
            found = False
            while True:
                line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError(f"{path}:{line}: expected {len(header)} fields, found {len(row)}")
                found = True
                yield line, {key: value.strip() for key, value in zip(header, row)}
            if not found:
                raise ValueError(f"{path}: no data rows found")
    except csv.Error as error:
        raise ValueError(f"{path}:{reader.line_num}: invalid CSV: {error}") from error
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: expected UTF-8 CSV") from error


def read_sites(path):
    sites = {}
    for line, row in read_csv(path, ("site", "old_subnet", "new_subnet", "reserved_ips")):
        name = row["site"]
        try:
            if not name:
                raise ValueError("site is required")
            if name in sites:
                raise ValueError(f"duplicate site {name!r}")
            source = IPv4Network(row["old_subnet"])
            destination = IPv4Network(row["new_subnet"])
            reserved = frozenset(
                IPv4Address(value.strip())
                for value in row["reserved_ips"].split(";")
                if value.strip()
            )
            if any(address not in destination for address in reserved):
                raise ValueError("reserved addresses must be inside the new subnet")
        except ValueError as error:
            raise ValueError(f"{path}:{line}: {error}") from error
        sites[name] = Site(source, destination, reserved)
    return sites


def is_endpoint(address, network):
    # /31 point-to-point links and /32 host routes use all of their addresses.
    return network.prefixlen <= 30 and address in (network.network_address, network.broadcast_address)


def plan_assignments(path, sites):
    mappings = []
    for line, row in read_csv(path, ("site", "device", "old_ip")):
        name, device = row["site"], row["device"]
        try:
            if name not in sites:
                raise ValueError(f"unknown site {name!r}")
            if not device:
                raise ValueError("device is required")
            old_ip = IPv4Address(row["old_ip"])
        except ValueError as error:
            raise ValueError(f"{path}:{line}: {error}") from error
        site = sites[name]
        mapping = Mapping(name, device, old_ip)
        if old_ip not in site.source:
            mapping.issue = "outside_source"
        elif is_endpoint(old_ip, site.source):
            mapping.issue = "reserved_source"
        else:
            offset = int(old_ip) - int(site.source.network_address)
            if offset >= site.destination.num_addresses:
                mapping.issue = "does_not_fit"
            else:
                mapping.new_ip = site.destination.network_address + offset
                if is_endpoint(mapping.new_ip, site.destination) or mapping.new_ip in site.reserved:
                    mapping.issue = "reserved_destination"
        mappings.append(mapping)

    counts = Counter(row.new_ip for row in mappings if row.new_ip is not None)
    for row in mappings:
        if counts[row.new_ip] > 1:
            row.issue = ";".join(filter(None, (row.issue, "collision")))
    return mappings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sites", type=Path, help="CSV of source and destination subnets")
    parser.add_argument("assignments", type=Path, help="CSV of existing assignments")
    args = parser.parse_args(argv)
    try:
        mappings = plan_assignments(args.assignments, read_sites(args.sites))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2

    writer = csv.writer(sys.stdout)
    writer.writerow(("site", "device", "old_ip", "new_ip", "status", "issues"))
    for row in mappings:
        writer.writerow((row.site, row.device, row.old_ip, row.new_ip,
                         "blocked" if row.issue else "ready", row.issue))
    return int(any(row.issue for row in mappings))


if __name__ == "__main__":
    raise SystemExit(main())
