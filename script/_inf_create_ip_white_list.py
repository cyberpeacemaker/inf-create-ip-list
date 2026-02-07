import wmi
import psutil
import csv
from pathlib import Path

PATH_DATA = Path(__file__).resolve().parent.parent / "data"
PATH_DNS_MASTER = PATH_DATA / "dns-cache-master.csv"
PATH_WHITE_MASTER = PATH_DATA / "ip-white-list-master.csv"
PATH_WHITE_EXCLUSION = PATH_DATA / "ip-white-list-exclusion.csv"
PATH_BLACK_MASTER = PATH_DATA / "ip-black-list-master.txt"
PATH_BLACK_MANNUAL = PATH_DATA / "ip-black-list-mannual.txt"

def update_dns_master():
    # 1. Fetch current DNS Cache via WMI
    c = wmi.WMI(namespace="root\\StandardCimv2")
    dns_records = c.query("SELECT * FROM MSFT_DNSClientCache")
    
    # 2. Use a Dictionary for Deduplication
    # Key: (Entry, Data) -> Value: [Entry, Type, Data, TimeToLive]
    master_records = {}

    # Load existing data first (if file exists)
    if PATH_DNS_MASTER.exists():
        with PATH_DNS_MASTER.open("r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # Skip header
            for row in reader:
                if len(row) >= 3:
                    # Create a unique key using (Entry, Data)
                    key = (row[0].lower(), row[2].lower())
                    master_records[key] = row

    # 3. Merge new data
    new_count = 0
    for record in dns_records:
        key = (record.Entry.lower(), record.Data.lower())
        if key not in master_records:
            new_count += 1
        
        # This will update the TTL to the most recent capture
        master_records[key] = [record.Entry, record.Type, record.Data, record.TimeToLive]

    # 4. Sort by Entry name
    sorted_rows = sorted(master_records.values(), key=lambda x: x[0].lower())

    # 5. Write back to the same file
    with PATH_DNS_MASTER.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Entry", "RecordType", "Data", "TimeToLive"])
        writer.writerows(sorted_rows)
            
    print(f"Added {new_count} new unique pairs. Total unique entries: {len(sorted_rows)}")
    print(f"Output File: {PATH_DNS_MASTER}")
    print("----------------------------------------------------")
    # TODO: return dns-master
    
def update_white_master(dns_master):
    """
    Build ip-white-list-master.csv from dns-cache-master.csv
    Rule:
      - Only include A records (RecordType == 1)
      - Exclude IPs listed in ip-white-list-exclusion.csv
      - Output: [Reason (DNS Entry), IP]
    """

    # -----------------------------
    # 1. Load exclusion IPs
    # -----------------------------
    excluded_ips = set()

    if PATH_WHITE_EXCLUSION.exists():
        with PATH_WHITE_EXCLUSION.open("r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # skip header
            for row in reader:
                if row:
                    excluded_ips.add(row[1])

    # -----------------------------
    # 2. Build whitelist candidates
    # -----------------------------
    white_records = {}

    for row in dns_master:
        if len(row) < 4:
            continue

        entry, record_type, data, _ttl = row

        # Only A records
        if str(record_type) != "1":
            continue

        ip = data

        # Skip excluded IPs
        if ip in excluded_ips:
            continue

        # Deduplicate by IP (keep first reason)
        if ip not in white_records:
            white_records[ip] = entry

    # -----------------------------
    # 3. Write white list master
    # -----------------------------
    with PATH_WHITE_MASTER.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Reason", "IP"])
        for ip, reason in sorted(white_records.items(), key=lambda x: x[0]):
            writer.writerow([reason, ip])

    print(f"White list entries: {len(white_records)}")
    print(f"Output File: {PATH_WHITE_MASTER}")
    print("----------------------------------------------------")

    return white_records



if __name__ == "__main__":
    # 1. update dns-catch-master with current dns cache 
    dns_master = update_dns_master()

    # (Optional)
    # Mannualy update ip-white-list-exclusion

    # 2. update ip-white-list-master with [dns-catch-master - ip-white-list-exclusion]
    #white_master = update_white_master(dns_master)

    # 4. recreate simplewall profile with ip-white-list-master
    #create_simplewall_profile_white_list()