
from record_ip import update_ip_log as record_ips
from update_dns_cache import dump_dns_sorted as update_dns
from group_ip_24 import main as group_ips
from create_simplewall_profile import main as create_xml
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
IP_RAW_PATH = BASE / "ip-black-list-raw.txt"
DNS_LOG_PATH = BASE / "logs" / "dns_cache_master.csv"
IP_GROUP_PATH = BASE / "output" / "block-ip-list-group-24.txt"
MIN_IPS_FOR_CIDR = 4
XML_PATH = BASE / "output" / "profile-out.xml"  # the existing XML file
GROUP_SIZE = 8
USER_ITEM_NAME = "suspicious"

# Record tcp ip
record_ips(input_path=IP_RAW_PATH)

# Record DNS cache
update_dns(log_path=DNS_LOG_PATH)

# Run group_ip_24.py
group_ips(input_path=IP_RAW_PATH, output_path=IP_GROUP_PATH, min_ips_for_cird_para=MIN_IPS_FOR_CIDR)

# Run create_simplewall_profile.py
create_xml(input_path=IP_GROUP_PATH, xml_path=XML_PATH, group_size_para=GROUP_SIZE, user_item_name_para=USER_ITEM_NAME)
