import os
import razorpay
from dotenv import load_dotenv

load_dotenv()

key_id = os.environ.get('RAZORPAY_KEY_ID')
key_secret = os.environ.get('RAZORPAY_KEY_SECRET')

print(f"Testing with Key ID: {key_id}")

client = razorpay.Client(auth=(key_id, key_secret))

try:
    order = client.order.create({
        'amount': 100,
        'currency': 'INR',
        'payment_capture': '1'
    })
    print("Successfully created a test order!")
    print(f"Order ID: {order['id']}")
except Exception as e:
    print(f"Failed to create order: {e}")
