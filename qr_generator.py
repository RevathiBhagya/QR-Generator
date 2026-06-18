"""
qr_generator.py
----------------
Core QR Code generation logic for the QR Code Generator project.

Responsibilities:
    1. Build the correct payload string for different QR types
       (plain text, URL, phone number, email, Wi-Fi credentials).
    2. Generate a QR code image with a custom fill color.
    3. Embed an optional logo image in the center of the QR code.
    4. Save the final QR code image to disk as a PNG file.
"""

import os
import qrcode
from qrcode.constants import ERROR_CORRECT_H
from PIL import Image


class QRCodeGenerator:
    """
    A wrapper around the `qrcode` library that adds:
        - Multiple QR "types" (text, url, phone, email, wifi)
        - Custom color support
        - Logo embedding support
    """

    def __init__(self):
        # High error correction (H) is required when embedding a logo,
        # since part of the QR pattern gets covered by the logo image
        # and the decoder needs extra redundancy to still read it.
        self.error_correction = ERROR_CORRECT_H

    # ------------------------------------------------------------------
    # Payload builders — convert user input into a valid QR payload string
    # ------------------------------------------------------------------
    @staticmethod
    def build_payload(qr_type: str, data: dict) -> str:
        """
        Build the raw string to encode inside the QR code, based on type.

        Parameters
        ----------
        qr_type : str
            One of: 'text', 'url', 'phone', 'email', 'wifi'
        data : dict
            Fields required for that type (e.g. {'url': '...'})

        Returns
        -------
        str : the final string to encode into the QR code
        """
        qr_type = qr_type.lower().strip()

        if qr_type == "text":
            return data.get("text", "").strip()

        elif qr_type == "url":
            url = data.get("url", "").strip()
            # Auto-prepend https:// if the user forgot the protocol
            if url and not url.startswith(("http://", "https://")):
                url = "https://" + url
            return url

        elif qr_type == "phone":
            phone = data.get("phone", "").strip()
            # 'tel:' scheme lets mobile scanners offer to dial directly
            return f"tel:{phone}" if phone else ""

        elif qr_type == "email":
            email = data.get("email", "").strip()
            if not email:
                return ""
            subject = data.get("subject", "")
            body = data.get("body", "")
            # 'mailto:' scheme opens the user's email client pre-filled
            return f"mailto:{email}?subject={subject}&body={body}"

        elif qr_type == "wifi":
            ssid = data.get("ssid", "").strip()
            if not ssid:
                return ""
            password = data.get("password", "")
            encryption = data.get("encryption", "WPA")
            # Standard Wi-Fi QR format recognized by Android/iOS cameras
            return f"WIFI:T:{encryption};S:{ssid};P:{password};;"

        else:
            raise ValueError(f"Unsupported QR type: {qr_type}")

    # ------------------------------------------------------------------
    # QR generation
    # ------------------------------------------------------------------
    def generate(self, payload: str, fill_color: str = "black",
                 back_color: str = "white", logo_path: str = None) -> Image.Image:
        """
        Generate a QR code image (PIL Image object) from a payload string.

        Parameters
        ----------
        payload : str       The data to encode.
        fill_color : str    Color of the QR "dots" (name or hex code).
        back_color : str    Background color of the QR code.
        logo_path : str     Optional path to a logo to embed in the center.

        Returns
        -------
        PIL.Image.Image : the generated QR code image
        """
        if not payload:
            raise ValueError("Cannot generate a QR code from empty data. "
                              "Please fill in the required field(s).")

        qr = qrcode.QRCode(
            version=None,                  # auto-determine size based on data
            error_correction=self.error_correction,
            box_size=10,                   # pixel size of each QR "box"
            border=4,                      # thickness of the white border
        )
        qr.add_data(payload)
        qr.make(fit=True)

        # Build the colored QR image
        img = qr.make_image(fill_color=fill_color, back_color=back_color).convert("RGB")

        # If a logo was provided, paste it in the center
        if logo_path and os.path.exists(logo_path):
            img = self._embed_logo(img, logo_path)

        return img

    @staticmethod
    def _embed_logo(qr_img: Image.Image, logo_path: str) -> Image.Image:
        """
        Paste a logo image in the center of the QR code.
        The logo is resized to ~25% of the QR code's width so the
        code remains scannable (thanks to high error correction).
        """
        logo = Image.open(logo_path).convert("RGBA")

        qr_width, qr_height = qr_img.size
        logo_size = qr_width // 4  # logo takes up roughly 25% of QR width
        logo = logo.resize((logo_size, logo_size))

        # Calculate the top-left coordinate to center the logo
        pos = ((qr_width - logo_size) // 2, (qr_height - logo_size) // 2)

        # Paste using the logo's own alpha channel as a transparency mask
        qr_img.paste(logo, pos, mask=logo)
        return qr_img

    @staticmethod
    def save(img: Image.Image, file_path: str) -> None:
        """Save the generated QR image to disk as a PNG file."""
        directory = os.path.dirname(file_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        img.save(file_path, format="PNG")
