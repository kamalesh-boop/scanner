from flask import Flask, request
import requests, cv2, numpy as np, img2pdf, os

app = Flask(__name__)

TOKEN = os.environ['WHATSAPP_TOKEN']
PHONE_ID = os.environ['PHONE_NUMBER_ID']
VERIFY = os.environ['VERIFY_TOKEN']

@app.route('/webhook', methods=['GET'])
def verify():
    if request.args.get('hub.verify_token') == VERIFY:
        return request.args.get('hub.challenge')
    return 'Invalid token', 403

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.json
    try:
        entry = data['entry'][0]['changes'][0]['value']
        msg = entry['messages'][0]
        sender = msg['from']
        if msg['type'] != 'image':
            send_text(sender, 'Please send a photo and I will convert it to a scanned PDF!')
            return 'OK', 200
        image_id = msg['image']['id']
        headers = {'Authorization': f'Bearer {TOKEN}'}
        meta_url = requests.get(
            f'https://graph.facebook.com/v18.0/{image_id}',
            headers=headers
        ).json()['url']
        img_bytes = requests.get(meta_url, headers=headers).content
        arr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        enhanced = cv2.convertScaleAbs(gray, alpha=1.6, beta=15)
        kernel = np.array([[-1,-1,-1],[-1,9,-1],[-1,-1,-1]])
        sharpened = cv2.filter2D(enhanced, -1, kernel)
        _, png_buf = cv2.imencode('.png', sharpened)
        pdf_bytes = img2pdf.convert(png_buf.tobytes())
        upload_res = requests.post(
            f'https://graph.facebook.com/v18.0/{PHONE_ID}/media',
            headers={'Authorization': f'Bearer {TOKEN}'},
            files={'file': ('scan.pdf', pdf_bytes, 'application/pdf')},
            data={'messaging_product': 'whatsapp'}
        )
        media_id = upload_res.json()['id']
        requests.post(
            f'https://graph.facebook.com/v18.0/{PHONE_ID}/messages',
            headers={'Authorization': f'Bearer {TOKEN}', 'Content-Type': 'application/json'},
            json={
                'messaging_product': 'whatsapp',
                'to': sender,
                'type': 'document',
                'document': {'id': media_id, 'filename': 'scanned.pdf'}
            }
        )
    except Exception as e:
        print('Error:', e)
    return 'OK', 200

def send_text(to, text):
    requests.post(
        f'https://graph.facebook.com/v18.0/{PHONE_ID}/messages',
        headers={'Authorization': f'Bearer {TOKEN}', 'Content-Type': 'application/json'},
        json={'messaging_product':'whatsapp','to':to,'type':'text','text':{'body':text}}
    )

if __name__ == '__main__':
    app.run(port=5000)