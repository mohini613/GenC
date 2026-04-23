import os
from flask import Flask, render_template, request, send_file, redirect, url_for, flash, session, jsonify
from werkzeug.utils import secure_filename
import pandas as pd
import zipfile
import razorpay
from dotenv import load_dotenv

from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from authlib.integrations.flask_client import OAuth

from models import db, User, CertificateRecord
from certificate_engine.generator import generate_pdf_certificate, generate_docx_certificate
from certificate_engine.templates import TEMPLATES

load_dotenv()

app = Flask(__name__, template_folder='templates_html', static_folder='static')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'output'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'default-dev-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///genc.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

# Initialize DB
db.init_app(app)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Initialize OAuth
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=os.environ.get('GOOGLE_CLIENT_ID'),
    client_secret=os.environ.get('GOOGLE_CLIENT_SECRET'),
    access_token_url='https://accounts.google.com/o/oauth2/token',
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/auth',
    authorize_params=None,
    api_base_url='https://www.googleapis.com/oauth2/v1/',
    userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',  
    client_kwargs={'scope': 'openid email profile'},
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration'
)

# Create DB tables
with app.app_context():
    db.create_all()

# Razorpay Initialization Helper
def get_razorpay_client():
    return razorpay.Client(auth=(os.environ.get('RAZORPAY_KEY_ID', 'rzp_test_placeholder'), 
                                 os.environ.get('RAZORPAY_KEY_SECRET', 'placeholder_secret')))

# --- Auth Routes ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('template_gallery'))
        else:
            flash('Invalid email or password', 'error')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        user_exists = User.query.filter_by(email=email).first()
        if user_exists:
            flash('Email already registered. Please login.', 'error')
            return redirect(url_for('login'))
            
        new_user = User(name=name, email=email)
        new_user.set_password(password)
        
        db.session.add(new_user)
        db.session.commit()
        
        login_user(new_user)
        return redirect(url_for('template_gallery'))
        
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/login/google')
def login_google():
    if not os.environ.get('GOOGLE_CLIENT_ID'):
        flash('Google Login is not configured yet. Please use email login.', 'error')
        return redirect(url_for('login'))
    redirect_uri = url_for('authorize_google', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/authorize/google')
def authorize_google():
    token = google.authorize_access_token()
    user_info = google.parse_id_token(token, None)
    
    if user_info:
        email = user_info['email']
        name = user_info.get('name', '')
        
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(email=email, name=name)
            db.session.add(user)
            db.session.commit()
            
        login_user(user)
        return redirect(url_for('template_gallery'))
    
    flash('Failed to login with Google.', 'error')
    return redirect(url_for('login'))

@app.route('/payment/success', methods=['POST'])
@login_required
def payment_success():
    current_user.is_paid = True
    db.session.commit()
    return jsonify({"status": "success", "message": "Account upgraded to Pro!"})

@app.route('/payment')
@login_required
def payment_page():
    if current_user.is_paid:
        return redirect(url_for('generate_page'))
    
    total, _ = get_user_usage()
    return render_template('payment.html', 
                           total_usage=total,
                           paypal_client_id=os.environ.get('PAYPAL_CLIENT_ID'),
                           razorpay_key_id=os.environ.get('RAZORPAY_KEY_ID', 'rzp_test_placeholder'))

@app.route('/account')
@login_required
def account_page():
    records = CertificateRecord.query.filter_by(user_id=current_user.id).order_by(CertificateRecord.created_at.desc()).all()
    total, _ = get_user_usage()
    return render_template('account.html', user=current_user, records=records, total_usage=total)

@app.route('/settings')
@login_required
def settings_page():
    return render_template('settings.html', user=current_user)

@app.route('/certificate/delete/<int:id>', methods=['POST'])
@login_required
def delete_certificate(id):
    record = CertificateRecord.query.get_or_404(id)
    if record.user_id != current_user.id:
        return "Unauthorized", 403
    db.session.delete(record)
    db.session.commit()
    flash("Certificate record deleted.", "success")
    return redirect(url_for('account_page'))

@app.route('/account/delete', methods=['POST'])
@login_required
def delete_account():
    user = User.query.get(current_user.id)
    # Delete all certificate records first
    CertificateRecord.query.filter_by(user_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
    logout_user()
    flash("Your account and all data have been permanently deleted.", "info")
    return redirect(url_for('index'))

@app.route('/payment/razorpay/order', methods=['POST'])
@login_required
def create_razorpay_order():
    try:
        amount = 49900 # ₹499 in paise
        currency = 'INR'
        notes = {'user_id': current_user.id, 'email': current_user.email}
        
        client = get_razorpay_client()
        order = client.order.create({
            'amount': amount,
            'currency': currency,
            'payment_capture': '1',
            'notes': notes
        })
        return jsonify(order)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@app.route('/payment/razorpay/verify', methods=['POST'])
@login_required
def verify_razorpay_payment():
    data = request.json
    try:
        # Verify the signature
        client = get_razorpay_client()
        client.utility.verify_payment_signature({
            'razorpay_order_id': data['razorpay_order_id'],
            'razorpay_payment_id': data['razorpay_payment_id'],
            'razorpay_signature': data['razorpay_signature']
        })
        
        # Upgrade user
        current_user.is_paid = True
        db.session.commit()
        return jsonify({"status": "success", "message": "Account upgraded to Pro!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

def get_user_usage():
    if not current_user.is_authenticated:
        return 0, {}
    total = CertificateRecord.query.filter_by(user_id=current_user.id).count()
    records = CertificateRecord.query.filter_by(user_id=current_user.id).all()
    per_template = {}
    for r in records:
        per_template[r.template_id] = per_template.get(r.template_id, 0) + 1
    return total, per_template

def can_generate(template_id, count=1):
    if current_user.is_paid:
        return True, ""
    
    total, per_template = get_user_usage()
    
    # Check total limit
    if total + count > 2:
        return False, "You have reached your total free limit of 2 certificates. Please upgrade to Pro."
    
    # Check per-template limit for specific templates (2, 3, 4)
    restricted_templates = ['2', '3', '4']
    if template_id in restricted_templates:
        if per_template.get(template_id, 0) + count > 1:
            return False, f"You have reached your free limit for this specific template. Please upgrade to Pro."
            
    return True, ""


# --- App Routes ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/templates')
@login_required
def template_gallery():
    return render_template('templates.html', templates=TEMPLATES)

@app.route('/generate')
@login_required
def generate_page():
    template_id = request.args.get('template_id', '1')
    total, per_template = get_user_usage()
    return render_template('generate.html', 
                           template_id=template_id, 
                           templates=TEMPLATES,
                           is_paid=current_user.is_paid,
                           total_usage=total,
                           per_template_usage=per_template,
                           paypal_client_id=os.environ.get('PAYPAL_CLIENT_ID'),
                           razorpay_key_id=os.environ.get('RAZORPAY_KEY_ID', 'rzp_test_placeholder'))

@app.route('/generate/single', methods=['POST'])
@login_required
def generate_single():
    data = request.form.to_dict()
    template_id = data.get('template_id', '1')
    format_type = data.get('format', 'pdf')
    
    allowed, msg = can_generate(template_id)
    if not allowed:
        flash(msg, 'error')
        return redirect(url_for('payment_page'))

    filename = f"certificate_{data.get('name', 'user').replace(' ', '_')}.{format_type}"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    
    if format_type == 'pdf':
        generate_pdf_certificate(data, template_id, output_path)
    else:
        generate_docx_certificate(data, template_id, output_path)
    
    # Record generation
    record = CertificateRecord(user_id=current_user.id, template_id=template_id)
    db.session.add(record)
    db.session.commit()
        
    return send_file(output_path, as_attachment=True)

@app.route('/generate/bulk', methods=['POST'])
@login_required
def generate_bulk():
    template_id = request.form.get('template_id', '1')
    format_type = request.form.get('format', 'pdf')
    course = request.form.get('course', 'Course')
    issuer = request.form.get('issuer', 'Organization')
    date = request.form.get('date', 'YYYY-MM-DD')
    
    if 'file' not in request.files:
        return "No file uploaded", 400
        
    file = request.files['file']
    if file.filename == '':
        return "No file selected", 400
        
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    
    if filename.endswith('.csv'):
        df = pd.read_csv(filepath)
    else:
        df = pd.read_excel(filepath)
    
    count = len(df)
    allowed, msg = can_generate(template_id, count)
    if not allowed:
        flash(msg, 'error')
        return redirect(url_for('payment_page'))

    zip_filename = 'bulk_certificates.zip'
    zip_path = os.path.join(app.config['OUTPUT_FOLDER'], zip_filename)
    
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for index, row in df.iterrows():
            name = row.get('name') or row.iloc[0]
            data = {
                'name': str(name),
                'course': course,
                'issuer': issuer,
                'date': date
            }
            cert_filename = f"certificate_{str(name).replace(' ', '_')}.{format_type}"
            cert_path = os.path.join(app.config['OUTPUT_FOLDER'], cert_filename)
            
            if format_type == 'pdf':
                generate_pdf_certificate(data, template_id, cert_path)
            else:
                generate_docx_certificate(data, template_id, cert_path)
                
            zipf.write(cert_path, cert_filename)
            
            # Record each generation
            record = CertificateRecord(user_id=current_user.id, template_id=template_id)
            db.session.add(record)
        
        db.session.commit()
            
    return send_file(zip_path, as_attachment=True)

@app.route('/preview/<template_id>')
def preview_template(template_id):
    from flask import send_from_directory
    preview_path = os.path.join(app.root_path, 'static', 'previews', f"{template_id}.png")
    if os.path.exists(preview_path):
        return send_from_directory(os.path.join(app.root_path, 'static', 'previews'), f"{template_id}.png")
    return send_file(os.path.join(app.root_path, 'static', 'images', 'logo.png'))

@app.route('/verify/<unique_id>')
def verify_certificate(unique_id):
    # In a real app, you would check this ID against a database of issued certificates.
    # For now, we'll show a generic verification page.
    return render_template('index.html', verification_status="Verified", cert_id=unique_id)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
