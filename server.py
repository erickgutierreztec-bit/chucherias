from flask import Flask, jsonify, send_from_directory
import json, os

app = Flask(__name__, static_folder=".")
PRODUCTOS_FILE = "productos.json"

def cargar():
    if not os.path.exists(PRODUCTOS_FILE):
        return []
    with open(PRODUCTOS_FILE, encoding="utf-8") as f:
        return json.load(f)

# Endpoint que la página web consulta para obtener productos
@app.route("/api/productos")
def get_productos():
    return jsonify(cargar())

# Sirve la página web principal
@app.route("/")
def index():
    return send_from_directory(".", "index.html")

if __name__ == "__main__":
    print("🌐 Servidor CHUCHERÍAS en http://localhost:5000")
    app.run(debug=True, port=5000)