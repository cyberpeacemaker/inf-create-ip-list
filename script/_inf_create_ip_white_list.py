import wmi
import psutil
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

PATH_DATA = Path(__file__).resolve().parent.parent / "data"
PATH_DNS_MASTER = PATH_DATA / "dns-cache-master.csv"
PATH_WHITE_MASTER = PATH_DATA / "ip-white-list-master.csv"
PATH_WHITE_EXCLUSION = PATH_DATA / "ip-white-list-exclusion.csv"
PATH_BLACK_MASTER = PATH_DATA / "ip-black-list-master.txt"
PATH_BLACK_MANNUAL = PATH_DATA / "ip-black-list-mannual.txt"
XML_FILE = PATH_DATA / "profile-white.xml" 
GROUP_SIZE = 8
USER_ITEM_NAME = "white"

def create_simplewall_profile_white_list(white_master):

    # (form file) Step 1: Read IPs/CIDRs 
    # all_entries = []
    # for line in Path(input_file).read_text().splitlines():
    #     line = line.strip()
    #     if not line or line.startswith("#"):
    #         continue
    #     all_entries.append(line)
    # Step 1: Read IPs from white_master
    if isinstance(white_master, dict):
        all_entries = sorted(white_master.keys())
    else:
        raise TypeError("white_master must be dict {ip: reason}")

    # Step 2: Load existing XML
    tree = ET.parse(XML_FILE)
    root = tree.getroot()

    # Step 3: Find <rules_custom> element
    rules_custom = root.find("rules_custom")
    if rules_custom is None:
        # If it doesn't exist, create it
        rules_custom = ET.SubElement(root, "rules_custom")

    # Step 4: Remove all existing suspicious_* items
    for item in list(rules_custom.findall("item")):
        if item.attrib.get("name", "").startswith(f"{USER_ITEM_NAME}_"):
            rules_custom.remove(item)

    # Step 5: Add new items
    for i in range(0, len(all_entries), GROUP_SIZE):
        chunk = all_entries[i:i+GROUP_SIZE]
        item_name = f"{USER_ITEM_NAME}_{i // GROUP_SIZE + 1}"
        ip_list = ";".join(chunk)
        ET.SubElement(
            rules_custom,
            "item",
            name=item_name,
            rule=ip_list,
            protocol="6",
            apps="C:\program files (x86)\microsoft\edge\application\msedge.exe",
            is_enabled="true"
        )

    # Step 6: Pretty-print helper
    def indent(elem, level=0):
        i = "\n" + level*"    "
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = i + "    "
            for child in elem:
                indent(child, level+1)
            if not child.tail or not child.tail.strip():
                child.tail = i
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = i

    indent(root)

    # Step 7: Write back to XML file
    tree.write(XML_FILE, encoding="utf-8", xml_declaration=True)

    print(f"Success! Output at: {XML_FILE}")
    print(f"Done! {len(all_entries)} IPs grouped into {len(all_entries)//GROUP_SIZE + (1 if len(all_entries)%GROUP_SIZE else 0)} new items.")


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
    return sorted_rows
    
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
        # TODO WHY?
        if len(row) < 4:
            continue

        entry, record_type, data, _ttl = row

        # TODO: Only A records, Right now
        if str(record_type) != "1":
            continue

        ip = data

        # Skip excluded IPs
        if ip in excluded_ips:
            continue

        # Deduplicate by IP (keep first reason)
        # TODO 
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
    white_master = update_white_master(dns_master)

    # 4. recreate simplewall profile with ip-white-list-master
    #create_simplewall_profile_white_list(white_master)


    what do you think? i'm still lacking read white_master