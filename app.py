from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
from flask_session import Session
import sqlite3
import csv
import io

app = Flask(__name__, template_folder='halaman_web')
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
app.secret_key = "super_secret_key_lab"
Session(app)

DB_NAME = 'lab_asset.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE, password TEXT, role TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS assets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nama_barang TEXT, kategori TEXT, jumlah_total INTEGER, 
                    kondisi_baik INTEGER, kondisi_rusak INTEGER, lokasi TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin123', 'Admin')")
        c.execute("INSERT INTO users (username, password, role) VALUES ('asisten', 'asisten123', 'Asisten Lab')")
        
        c.execute("INSERT INTO assets (nama_barang, kategori, jumlah_total, kondisi_baik, kondisi_rusak, lokasi) VALUES ('Osiloskop', 'Elektronika', 10, 8, 2, 'Lab A')")
        c.execute("INSERT INTO assets (nama_barang, kategori, jumlah_total, kondisi_baik, kondisi_rusak, lokasi) VALUES ('Mikroskop', 'Biologi', 5, 5, 0, 'Lab B')")
        c.execute("INSERT INTO assets (nama_barang, kategori, jumlah_total, kondisi_baik, kondisi_rusak, lokasi) VALUES ('Solder Listrik', 'Elektronika', 15, 12, 3, 'Lab A')")
    conn.commit()
    conn.close()

init_db()

@app.route('/', methods=['GET'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password)).fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect(url_for('dashboard'))
        elif username == "" or password == "":
            flash("Username dan Password tidak boleh kosong!", "warning")
        else:
            flash("Username atau password salah!", "danger")
            
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    assets = conn.execute("SELECT kategori, SUM(jumlah_total) as total FROM assets GROUP BY kategori").fetchall()
    conn.close()
    
    labels = []
    data = []
    for asset in assets:
        labels.append(asset['kategori'])
        data.append(asset['total'])
        
    return render_template('dashboard.html', labels=labels, data=data)

@app.route('/assets', methods=['GET'])
def assets():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    search = request.args.get('search', '')
    
    conn = get_db_connection()
    if search:
        query = "SELECT * FROM assets WHERE nama_barang LIKE ? OR lokasi LIKE ?"
        items = conn.execute(query, ('%' + search + '%', '%' + search + '%')).fetchall()
    else:
        items = conn.execute("SELECT * FROM assets").fetchall()
    conn.close()
    
    return render_template('assets.html', assets=items, search=search)

@app.route('/add', methods=['GET', 'POST'])
def add():
    if 'user_id' not in session or session.get('role') != 'Admin':
        flash("Akses Ditolak! Hanya Admin yang diizinkan menambah data.", "danger")
        return redirect(url_for('assets'))
        
    if request.method == 'POST':
        nama = request.form['nama_barang']
        kategori = request.form['kategori']
        baik = int(request.form['kondisi_baik'])
        rusak = int(request.form['kondisi_rusak'])
        total = baik + rusak
        lokasi = request.form['lokasi']
        
        conn = get_db_connection()
        conn.execute("INSERT INTO assets (nama_barang, kategori, jumlah_total, kondisi_baik, kondisi_rusak, lokasi) VALUES (?, ?, ?, ?, ?, ?)",
                     (nama, kategori, total, baik, rusak, lokasi))
        conn.commit()
        conn.close()
        flash("Aset baru berhasil ditambahkan!", "success")
        return redirect(url_for('assets'))
        
    return render_template('add.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    asset = conn.execute("SELECT * FROM assets WHERE id = ?", (id,)).fetchone()
    
    if request.method == 'POST':
        baik = int(request.form['kondisi_baik'])
        rusak = int(request.form['kondisi_rusak'])
        total = baik + rusak
        lokasi = request.form['lokasi']
        
        if session.get('role') == 'Admin':
            nama = request.form['nama_barang']
            kategori = request.form['kategori']
            conn.execute("UPDATE assets SET nama_barang=?, kategori=?, jumlah_total=?, kondisi_baik=?, kondisi_rusak=?, lokasi=? WHERE id=?",
                         (nama, kategori, total, baik, rusak, lokasi, id))
        else:
             conn.execute("UPDATE assets SET jumlah_total=?, kondisi_baik=?, kondisi_rusak=?, lokasi=? WHERE id=?",
                         (total, baik, rusak, lokasi, id))
                         
        conn.commit()
        conn.close()
        flash("Perubahan data aset berhasil disimpan!", "info")
        return redirect(url_for('assets'))
        
    conn.close()
    return render_template('edit.html', asset=asset)

@app.route('/delete/<int:id>', methods=['POST', 'GET'])
def delete(id):
    if 'user_id' not in session or session.get('role') != 'Admin':
        flash("Akses Ditolak! Anda tidak memiliki otoritas menghapus data.", "danger")
        return redirect(url_for('assets'))
        
    conn = get_db_connection()
    conn.execute("DELETE FROM assets WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Aset sukses dihapus dari sistem!", "success")
    return redirect(url_for('assets'))

@app.route('/report')
def report():
    if 'user_id' not in session: 
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    data = conn.execute("SELECT SUM(jumlah_total), SUM(kondisi_baik), SUM(kondisi_rusak) FROM assets").fetchone()
    conn.close()
    
    total_aset = data[0] if data[0] else 0
    total_baik = data[1] if data[1] else 0
    total_rusak = data[2] if data[2] else 0
    persen_rusak = (total_rusak / total_aset * 100) if total_aset > 0 else 0
    
    if request.args.get('export') == 'csv':
        return export_csv()
        
    return render_template('report.html', total=total_aset, baik=total_baik, rusak=total_rusak, persen=round(persen_rusak,2))

def export_csv():
    conn = get_db_connection()
    assets = conn.execute("SELECT * FROM assets").fetchall()
    conn.close()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Nama Barang', 'Kategori', 'Total', 'Baik', 'Rusak', 'Lokasi'])
    for asset in assets:
        writer.writerow([asset['id'], asset['nama_barang'], asset['kategori'], asset['jumlah_total'], asset['kondisi_baik'], asset['kondisi_rusak'], asset['lokasi']])
    
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition":"attachment;filename=laporan_lab_asset.csv"})

@app.route('/logout')
def logout():
    session.clear()
    flash("Sesi Anda telah berakhir.", "info")
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)