"""
bulk_generator.py
------------------
Generates multiple QR codes in one batch from a CSV input file.

Expected CSV format (header row required):

    type,data,filename
    text,Hello World,hello_world
    url,https://anthropic.com,anthropic_site
    phone,9876543210,call_me
    email,test@example.com,email_me
    wifi,MyHomeWiFi|mypassword123|WPA,home_wifi

For the 'wifi' type, the 'data' column packs ssid|password|encryption
together (pipe-separated), since a CSV row only gives one data column.
"""

import csv
import os

from qr_generator import QRCodeGenerator
from database import QRDatabase


def generate_from_csv(csv_path: str, output_dir: str, fill_color: str = "black",
                       db: QRDatabase = None) -> tuple:
    """
    Read a CSV file and generate one QR code per row.

    Returns
    -------
    (success_count, error_list) : tuple
        success_count : number of QR codes generated successfully
        error_list    : list of (row_number, error_message) for failed rows
    """
    generator = QRCodeGenerator()
    os.makedirs(output_dir, exist_ok=True)

    success_count = 0
    error_list = []

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_number, row in enumerate(reader, start=2):  # row 1 is the header
            try:
                qr_type = row["type"].strip().lower()
                raw_data = row["data"].strip()
                filename = (row.get("filename") or f"qr_{row_number}").strip()

                # Translate the flat CSV row into the dict shape
                # expected by QRCodeGenerator.build_payload()
                if qr_type == "text":
                    payload_dict = {"text": raw_data}
                elif qr_type == "url":
                    payload_dict = {"url": raw_data}
                elif qr_type == "phone":
                    payload_dict = {"phone": raw_data}
                elif qr_type == "email":
                    payload_dict = {"email": raw_data}
                elif qr_type == "wifi":
                    parts = (raw_data.split("|") + ["", "", "WPA"])[:3]
                    ssid, password, encryption = parts
                    payload_dict = {"ssid": ssid, "password": password, "encryption": encryption}
                else:
                    raise ValueError(f"Unknown QR type '{qr_type}'")

                payload = generator.build_payload(qr_type, payload_dict)
                img = generator.generate(payload, fill_color=fill_color)

                file_path = os.path.join(output_dir, f"{filename}.png")
                generator.save(img, file_path)

                if db:
                    db.add_record(qr_type, payload, fill_color, file_path)

                success_count += 1

            except Exception as e:
                error_list.append((row_number, str(e)))

    return success_count, error_list
