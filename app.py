from flask import Flask, render_template, request, jsonify, session, redirect, url_for, g, send_file
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sqlite3
import json
from datetime import datetime
from model import analyze_image, allowed_file
import train_model
import threading
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import io

app = Flask(__name__)
# change this secret in production
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-please-change")
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["DATABASE"] = os.path.join(os.path.dirname(__file__), "data.db")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
PDF_FOLDER = "pdf"

def get_db():
    if hasattr(g, "db"):
        return g.db
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    g.db = conn
    return conn

def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            age INTEGER,
            gender TEXT
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            filename TEXT,
            result_json TEXT,
            created_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()
    # ensure optional patient columns exist (for existing DBs)
    cols = [r[1] for r in db.execute("PRAGMA table_info(users)").fetchall()]
    if 'full_name' not in cols:
        db.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
    if 'contact' not in cols:
        db.execute("ALTER TABLE users ADD COLUMN contact TEXT")
    db.commit()

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, "db", None)
    if db is not None:
        db.close()

def create_user(email, password, age=None, gender=None, full_name=None, contact=None):
    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (email, password_hash, age, gender, full_name, contact) VALUES (?, ?, ?, ?, ?, ?)",
            (email, generate_password_hash(password), age, gender, full_name, contact),
        )
        db.commit()
        return True
    except sqlite3.IntegrityError:
        return False

def find_user_by_email(email):
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return row

def save_report_for_user(user_id, filename, result):
    db = get_db()
    db.execute(
        "INSERT INTO reports (user_id, filename, result_json, created_at) VALUES (?, ?, ?, ?)",
        (user_id, filename, json.dumps(result), datetime.utcnow().isoformat()),
    )
    db.commit()


def get_reports_for_user(user_id):
    db = get_db()
    rows = db.execute("SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    return rows

@app.route("/")
def index():
    # ensure DB exists
    init_db()
    # require login to access the uploader/homepage
    if "user_id" not in session:
        return redirect(url_for('login'))
    db = get_db()
    user = db.execute("SELECT id, email, age, gender FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    return render_template("index.html", user=user)

@app.post("/analyze")
def analyze():
    if "images" not in request.files:
        return jsonify({"error": "No files part"}), 400

    files = request.files.getlist("images")
    results = []

    for f in files:
        if f and allowed_file(f.filename):
            filename = secure_filename(f.filename)
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            f.save(save_path)
            try:
                res = analyze_image(save_path)
                res["filename"] = filename
                results.append(res)
                # if user is logged in, persist report
                if "user_id" in session:
                    try:
                        save_report_for_user(session["user_id"], filename, res)
                    except Exception:
                        # don't break analysis on DB errors
                        pass
                # attempt classification if a trained model exists
                try:
                    model_data = train_model.load_model()
                    if model_data is not None:
                        cls = train_model.predict_image(model_data, save_path)
                        # Map label to cell type and health status heuristically
                        label = cls['label']
                        if 'wbc' in label.lower():
                            cell_type = 'WBC'
                        elif 'rbc' in label.lower():
                            cell_type = 'RBC'
                        else:
                            # disorders like anemia/leukemia -> infer cell type from known names
                            if 'leuk' in label.lower():
                                cell_type = 'WBC'
                            else:
                                cell_type = 'RBC'
                        health = 'abnormal' if any(x in label.lower() for x in ['abnormal', 'anemia', 'leukemia']) else 'normal'
                        res['classification'] = {'label': label, 'cell_type': cell_type, 'health': health, 'probabilities': cls.get('probabilities')}
                except Exception:
                    pass
            except Exception as e:
                results.append({
                    "filename": filename,
                    "error": str(e)
                })
        else:
            results.append({
                "filename": f.filename,
                "error": "Unsupported file type"
            })

    return jsonify({"results": results})

@app.route('/register', methods=['GET', 'POST'])
def register():
    init_db()
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        full_name = request.form.get('full_name')
        age = request.form.get('age')
        gender = request.form.get('gender')
        contact = request.form.get('contact')
        if not email or not password:
            return render_template('register.html', error='Email and password required')
        ok = create_user(email, password, age if age else None, gender if gender else None, full_name if full_name else None, contact if contact else None)
        if not ok:
            return render_template('register.html', error='User already exists')
        user = find_user_by_email(email)
        session['user_id'] = user['id']
        return redirect(url_for('dashboard'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    init_db()
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = find_user_by_email(email)
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('index'))

@app.route('/dataset', methods=['GET', 'POST'])
def dataset_page():
    init_db()
    if 'user_id' not in session:
        return redirect(url_for('login'))
    message = None
    counts = {}
    ds_root = os.path.join(os.path.dirname(__file__), 'dataset')
    os.makedirs(ds_root, exist_ok=True)
    if request.method == 'POST':
        label = request.form.get('label')
        if 'images' not in request.files:
            message = 'No files'
        else:
            files = request.files.getlist('images')
            lab_dir = os.path.join(ds_root, label)
            os.makedirs(lab_dir, exist_ok=True)
            for f in files:
                if f and allowed_file(f.filename):
                    filename = secure_filename(f.filename)
                    save_path = os.path.join(lab_dir, filename)
                    f.save(save_path)
    # compute counts
    for d in os.listdir(ds_root):
        p = os.path.join(ds_root, d)
        if os.path.isdir(p):
            counts[d] = len([x for x in os.listdir(p) if x.lower().endswith(('.png','.jpg','.jpeg','.bmp','.tif','.tiff'))])
    return render_template('dataset.html', message=message, counts=counts)

@app.route('/train', methods=['GET', 'POST'])
def train_page():
    init_db()
    if 'user_id' not in session:
        return redirect(url_for('login'))
    message = None
    metrics = None
    if request.method == 'POST':
        dataset_path = request.form.get('dataset_path') or 'dataset'
        dataset_abs = os.path.join(os.path.dirname(__file__), dataset_path)
        if not os.path.isdir(dataset_abs):
            message = f'Dataset path not found: {dataset_abs}'
        else:
            try:
                # run training in separate thread to avoid request timeout in longer runs
                res = train_model.train_and_evaluate(dataset_abs)
                metrics = res
            except Exception as e:
                message = str(e)
    return render_template('train.html', message=message, metrics=metrics)

@app.route('/dashboard')
def dashboard():
    init_db()
    if 'user_id' not in session:
        return redirect(url_for('login'))
    reports = get_reports_for_user(session['user_id'])
    # parse JSON result for each row for display
    parsed = []
    for r in reports:
        try:
            data = json.loads(r['result_json'])
        except Exception:
            data = {}
        parsed.append({'id': r['id'], 'filename': r['filename'], 'created_at': r['created_at'], 'result': data})
    return render_template('dashboard.html', reports=parsed)

@app.route("/download_report/<report_id>")
def download_report(report_id):
    import sqlite3, json, io
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader

    conn = sqlite3.connect("db.sqlite3")
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM uploads WHERE id=?", (report_id,)).fetchone()
    conn.close()

    if not row:
        return "Report not found", 404

    # ✅ Convert DB row to dict (same as your report page)
    report = {
        "id": row["id"],
        "filename": row["filename"],
        "created_at": row["created_at"],
        "result": json.loads(row["results_json"]),   # adjust key
        "patient": json.loads(row["patient_json"]) if row["patient_json"] else {}
    }

    result = report["result"]
    patient = report["patient"]

    # ✅ Create PDF in memory
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    y = 800

    # Title
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(50, y, "Blood Cell Analysis Report")
    y -= 40

    pdf.setFont("Helvetica", 12)
    pdf.drawString(50, y, f"File: {report['filename']}")
    y -= 20
    pdf.drawString(50, y, f"Created at: {report['created_at']}")
    y -= 30

    # ✅ Patient Section
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, y, "Patient Information")
    y -= 20

    pdf.setFont("Helvetica", 12)
    pdf.drawString(50, y, f"Name: {patient.get('full_name', '-')}")
    y -= 20
    pdf.drawString(50, y, f"Age: {patient.get('age', '-')}")
    y -= 20
    pdf.drawString(50, y, f"Gender: {patient.get('gender', '-')}")
    y -= 20
    pdf.drawString(50, y, f"Contact: {patient.get('contact', '-')}")
    y -= 40

    # ✅ Metrics Section
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(50, y, "Analysis Metrics")
    y -= 25

    pdf.setFont("Helvetica", 12)
    metrics = [
        ("Estimated RBC Count", result.get("rbc_count_est")),
        ("Estimated WBC Count", result.get("wbc_count_est")),
        ("WBC Fraction", result.get("wbc_fraction")),
        ("Edge Density", result.get("edge_density")),
        ("Disorder Flag", result.get("disorder_flag")),
    ]

    for label, val in metrics:
        pdf.drawString(50, y, f"{label}: {val}")
        y -= 20

    # ✅ Notes
    notes = result.get("notes", [])
    if notes:
        y -= 20
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, "Notes:")
        y -= 20
        pdf.setFont("Helvetica", 12)
        for n in notes:
            pdf.drawString(70, y, f"- {n}")
            y -= 20

    # ✅ Overlay image (if exists)
    overlay = result.get("overlay")
    if overlay:
        try:
            img = ImageReader(overlay)
            pdf.drawImage(img, 50, 100, width=300, preserveAspectRatio=True)
        except:
            pdf.drawString(50, 130, "[Overlay image unavailable]")

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"{report_id}.pdf",
        mimetype="application/pdf"
    )

@app.route('/report/<int:report_id>')
def report(report_id):
    init_db()
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    row = db.execute('SELECT * FROM reports WHERE id = ? AND user_id = ?', (report_id, session['user_id'])).fetchone()
    if not row:
        return "Report not found", 404
    try:
        data = json.loads(row['result_json'])
    except Exception:
        data = {}
    # fetch patient/user info
    user = db.execute('SELECT id, email, age, gender, full_name, contact FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    patient = None
    if user:
        patient = { 'id': user['id'], 'email': user['email'], 'age': user['age'], 'gender': user['gender'], 'full_name': user['full_name'], 'contact': user['contact'] }

    return render_template('report.html', report={'id': row['id'], 'filename': row['filename'], 'created_at': row['created_at'], 'result': data, 'patient': patient})


@app.route('/delete_report/<int:report_id>', methods=['POST'])
def delete_report(report_id):
    init_db()
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    
    db = get_db()
    
    # Verify that the report belongs to the current user
    row = db.execute('SELECT filename FROM reports WHERE id = ? AND user_id = ?', (report_id, session['user_id'])).fetchone()
    
    if not row:
        return jsonify({'success': False, 'message': 'Report not found'}), 404
    
    try:
        # Delete the associated uploaded image file if it exists
        uploads_dir = app.config["UPLOAD_FOLDER"]
        filename = row['filename']
        
        # Try to delete the image file from uploads folder
        image_path = os.path.join(uploads_dir, filename)
        if os.path.exists(image_path):
            os.remove(image_path)
        
        # Delete the report from database
        db.execute('DELETE FROM reports WHERE id = ? AND user_id = ?', (report_id, session['user_id']))
        db.commit()
        
        return jsonify({'success': True, 'message': 'Report and image deleted successfully'})
    
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error deleting report: {str(e)}'}), 500


@app.route('/evaluate', methods=['POST'])
def evaluate():
    try:
        data = request.get_json()

        dataset_path = data.get("dataset_path", "dataset")
        split = data.get("split", "validation")
        dataset_abs = os.path.join(os.path.dirname(__file__), dataset_path)

        if not os.path.isdir(dataset_abs):
            return jsonify({
                "error": f"Dataset path not found: {dataset_path}"
            }), 400

        import glob
        import time
        old_files = sorted(glob.glob('static/confusion_*.png'))
        if len(old_files) > 5:
            for old_file in old_files[:-5]:
                try:
                    os.remove(old_file)
                except:
                    pass

        timestamp = int(time.time())
        confusion_output = f'static/confusion_{timestamp}.png'
        
        random_state = timestamp % 1000  
        
        try:
            result = train_model.train_and_evaluate(
                dataset_abs, 
                confmat_output=confusion_output,
                random_state=random_state
            )
            
            if result and 'metrics' in result:
                response = {
                    "metrics": result['metrics'],
                    "split": split,
                    "dataset_path": dataset_path,
                    "random_state": random_state,
                    "best_model": result.get('best', 'unknown')
                }
                
                if 'confusion_image' in result:
                    response['confusion_matrix_path'] = result['confusion_image']
                
                return jsonify(response)
            else:
                return jsonify({"error": "Evaluation failed - no metrics returned"}), 500
                
        except Exception as eval_err:
            return jsonify({"error": f"Evaluation error: {str(eval_err)}"}), 500

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
