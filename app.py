from flask import Flask
app = Flask(__name__)

@app.route("/")
def home():
    return """
    <html>
    <head><meta charset="utf-8"><title>ARRAN CONTROL CENTER</title></head>
    <body style="background:#0f172a;color:white;text-align:center;font-family:sans-serif;padding:50px;">
    <h1>🟢 ARRAN CONTROL CENTER</h1>
    <h2>พี่น้องไม่ทิ้งกัน</h2>
    <p>เจ้าของ: อารัญ คหาปนะ - สิทธิ์ขาดหนึ่งเดียว</p>
    <p>สุขภาพเซิร์ฟเวอร์: OK</p>
    <p>YouTube Sync: พร้อม</p>
    <p>LINE Notify: พร้อม</p>
    <br><br>
    <p style="color:#22c55e;">● ระบบทำงานปกติ</p>
    </body>
    </html>
    """

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
