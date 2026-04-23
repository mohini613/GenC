import qrcode
import hashlib
import os

def generate_qr_code(name, date, output_path):
    """
    Generates a QR code for a certificate and saves it to output_path.
    The QR code data is a hash of the recipient's name and the date.
    """
    # Create a unique hash for the QR data
    data_string = f"GenC Verified | Name: {name} | Date: {date}"
    hash_object = hashlib.md5(data_string.encode())
    unique_id = hash_object.hexdigest()
    
    verification_url = f"http://10.172.18.22:5000/verify/{unique_id}"
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(verification_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    img.save(output_path)
    return output_path
