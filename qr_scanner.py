"""
qr_scanner.py
--------------
Decodes/reads QR codes from image files using OpenCV's built-in
QRCodeDetector (no extra system dependency like zbar is required).

This lets users verify that a generated QR code — especially one with
a logo embedded — is actually scannable and decodes to the correct data.
"""

import cv2


def scan_qr_code(image_path: str) -> str:
    """
    Scan a QR code image and return the decoded text.

    Parameters
    ----------
    image_path : str
        Path to the QR code PNG/JPG file to scan.

    Returns
    -------
    str : decoded data, or an empty string if no QR code was found.
    """
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")

    detector = cv2.QRCodeDetector()
    data, points, _ = detector.detectAndDecode(img)

    return data  # empty string if no QR code was detected
