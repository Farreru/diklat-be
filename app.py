from flask import Flask, request, jsonify, send_from_directory
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from flask_cors import CORS
from models import db

from datetime import timedelta
import os

app = Flask(__name__)

# CORS

CORS(app, resources={r"/*": {"origins": "*"}})

# Konfigurasi
app.config['SQLALCHEMY_DATABASE_URI'] = "sqlite:///database.db"
app.config['SQLALCHEMY_TRACK_NOTIFICATION'] = False
app.config['JWT_SECRET_KEY'] = "super-secret-keys"
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=12)

app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024 # 5MB

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Init

db.init_app(app)
jwt = JWTManager(app)

# Migration

with app.app_context():
    db.create_all()

# ENDPOINT ROUTE

@app.route('/')
def index():
    return jsonify({"message": "Service Nyala!"}), 200


# BAGIAN USER
from models import User

# Register
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username and not password:
        return jsonify({
            "message": "Mohon isi seluruh field!"
        }), 422
    
    if not username:
        return jsonify({
            "message": "Mohon isi field username!"
        }), 422

    if not password:
        return jsonify({
            "message": "Mohon isi field password!"
        }), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({
            "message": "Mohon maaf username tersebut telah diambil!"
        }), 400
    
    new_user = User()
    new_user.username = username
    new_user.set_password(password)

    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message":"Berhasil register!"}), 201

# Login

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()

    username = data.get('username')
    password = data.get('password')

    if not username and not password:
        return jsonify({
            "message": "Mohon isi seluruh field!"
        }), 422
    
    if not username:
        return jsonify({
            "message": "Mohon isi field username!"
        }), 422

    if not password:
        return jsonify({
            "message": "Mohon isi field password!"
        }), 400
    
    user = User.query.filter_by(username=username).first()

    if user and user.check_password(password):
        accessToken = create_access_token(identity=str(user.id))
        return jsonify({"message":"Berhasil login!", "access_token": accessToken}), 200
    else:
        return jsonify({"message": "Invalid credentials"}), 401


# -------------------- BAGIAN PRODUK

import uuid
from models import Produk

@app.route('/produk', methods=['GET'])
def produk_list():
    produk = Produk.query.all()
    data = []

    for item in produk:
        data.append({
            'id': item.id,
            'nama': item.nama,
            'deskripsi': item.deskripsi,
            'harga': item.harga,
            'gambar': request.host_url + os.path.join(app.config['UPLOAD_FOLDER'], item.gambar)
        })

    return jsonify({
        "message": "Berhasil!",
        "data": data
    })

@app.route('/produk/store', methods=['POST'])
@jwt_required()
def store_produk():
    nama = request.form.get('nama')
    deskripsi = request.form.get('deskripsi')
    harga = request.form.get('harga')
    gambar = request.files.get('gambar')

    if not all([nama, deskripsi, harga, gambar]):
        return jsonify({"message": "Mohon masukkan seluruh field termasuk gambar!"}), 422

    allowed_ext = {'jpg', 'png', 'jpeg', 'webp'}
    filename = gambar.filename.lower()
    
    if not ('.' in filename and filename.rsplit('.', 1)[1] in allowed_ext):
        return jsonify({'message': "Format file tidak didukung!"}), 415
    
    ext = filename.rsplit('.', 1)[1]
    new_filename = f"{uuid.uuid4()}.{ext}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
    gambar.save(file_path)

    try:
        new_produk = Produk()
        new_produk.nama = nama
        new_produk.deskripsi = deskripsi
        new_produk.harga = harga
        new_produk.gambar = new_filename

        db.session.add(new_produk)
        db.session.commit()
    except Exception as e:
        return jsonify({"message": "Tejadi kesalahan!", "error": str(e)}), 500
    
    return jsonify({"message": "Produk berhasil ditambahkan!"}), 201


@app.route('/produk/update/<int:id>', methods=['POST'])
@jwt_required()
def update_produk(id):

    produk = Produk.query.filter_by(id=id).first()

    if not produk:
        return jsonify({"message": "Produk tidak ditemukan!"}) , 404

    nama = request.form.get('nama')
    deskripsi = request.form.get('deskripsi')
    harga = request.form.get('harga')
    gambar = request.files.get('gambar')

    if nama:
        produk.nama = nama

    if deskripsi:
        produk.deskripsi = deskripsi

    if harga:
        produk.harga = harga

    if gambar:
        allowed_ext = {'jpg', 'png', 'jpeg', 'webp'}
        filename = gambar.filename.lower()
        
        if not ('.' in filename and filename.rsplit('.', 1)[1] in allowed_ext):
            return jsonify({'message': "Format file tidak didukung!"}), 415
        
        ext = filename.rsplit('.', 1)[1]
        new_filename = f"{uuid.uuid4()}.{ext}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
        gambar.save(file_path)

        old_path = os.path.join(app.config['UPLOAD_FOLDER'], produk.gambar)
        if os.path.exists(old_path):
            try:
                os.remove(old_path)
            except Exception as e:
                print(f"Gagal menghapus gambar : {old_path}")

        produk.gambar = new_filename

    try:
        db.session.commit()
    except Exception as e:
        return jsonify({"message": "Terjadi kesalahan saat update!", 'error': str(e)})
    
    return jsonify({"message": "Berhasil update produk!"}), 200

@app.route('/produk/<int:id>', methods=['DELETE'])
@jwt_required()
def delete_produk(id):
    produk = Produk.query.filter_by(id=id).first()

    if not produk:
        return jsonify({"message": "Produk tidak ditemukan!"}), 404
    
    old_path = os.path.join(app.config['UPLOAD_FOLDER'], produk.gambar)
    if os.path.exists(old_path):
        try:
            os.remove(old_path)
        except Exception as e:
            print(f"Gagal menghapus gambar : {old_path}")

    try:
        db.session.delete(produk)
        db.session.commit()
    except Exception as e:
        return jsonify({"message": "Terjadi kesalahan!", "error": str(e)}), 500
    
    return jsonify({"message": "Berhasil menghapus produk!"}), 200


# -------------------- BAGIAN TESTIMONI
from models import Testimoni
from xss import detect_xss

@app.route('/testimoni', methods=['GET'])
def daftar_isi_testimoni():
    testimoni = Testimoni.query.order_by(Testimoni.id.desc()).all()

    data = []

    for item in testimoni:
        data.append({
            'id': item.id,
            'nama': item.nama,
            'deksripsi': item.deskripsi,
            'rating': item.rating,
            'created_at': item.created_at.isoformat() if item.created_at else None
        })

    return jsonify({"message": "Berhasil!", "data": data})


@app.route('/testimoni/store', methods=['POST'])
def store_testimoni():
    data = request.get_json()

    nama = data.get('nama')
    deskripsi = data.get('deskripsi')
    rating = data.get('rating')

    if not all([nama, deskripsi, rating]):
        return jsonify({"message": "Mohon masukkan seluruh field!"}), 422
    
    try:
        rating = int(rating)
        if rating < 1 or rating > 5:
            return jsonify({"message": "Rating hanya boleh 1 sampai 5!"}), 422
    except ValueError:
        return jsonify({"message": "Rating harus berupa angka!"}), 422
    
    for field_name, value in {"nama": nama, "deskripsi": deskripsi}.items():
        if detect_xss(value):
            return jsonify({"message": f"Terdeteksi invalid character pada field {field_name}"}), 400
        
    try:
        new_testimoni = Testimoni()
        new_testimoni.nama = nama
        new_testimoni.deskripsi = deskripsi
        new_testimoni.rating = rating

        db.session.add(new_testimoni)
        db.session.commit()
    except Exception as e:
        return jsonify({"message": "Terjadi kesalahan!", "error": str(e)}), 500
    
    return jsonify({"message":"Berhasil menambahkan testimoni!"}), 201


@app.route('/testimoni/<int:id>', methods=['DELETE'])
@jwt_required()
def hapus_testimoni(id):
    testimoni = Testimoni.query.filter_by(id=id).first()

    if not testimoni:
        return jsonify({"message": "Testimoni tidak ditemukan"}), 404
    
    try:
        db.session.delete(testimoni)
        db.session.commit()
    except Exception as e:
        return jsonify({"message": "Terjadi kesalahan!", "error": str(e)}), 500
    
    return jsonify({"message": "Berhasil menghapus testimoni!"}), 200