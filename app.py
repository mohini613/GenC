import os
from flask import Flask, render_template, request, send_file, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
import pandas as pd
import zipfile
from dotenv import load_dotenv

from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from authlib.integrations.flask_client import OAuth

from models import db, User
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
    return render_template('generate.html', template_id=template_id, templates=TEMPLATES)

@app.route('/generate/single', methods=['POST'])
@login_required
def generate_single():
    data = request.form.to_dict()
    template_id = data.get('template_id', '1')
    format_type = data.get('format', 'pdf')
    
    filename = f"certificate_{data.get('name', 'user').replace(' ', '_')}.{format_type}"
    output_path = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    
    if format_type == 'pdf':
        generate_pdf_certificate(data, template_id, output_path)
    else:
        generate_docx_certificate(data, template_id, output_path)
        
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
            
    return send_file(zip_path, as_attachment=True)

@app.route('/preview/<template_id>')
def preview_template(template_id):
    from flask import send_from_directory
    preview_path = os.path.join(app.root_path, 'static', 'previews', f"{template_id}.png")
    if os.path.exists(preview_path):
        return send_from_directory(os.path.join(app.root_path, 'static', 'previews'), f"{template_id}.png")
    return send_file(os.path.join(app.root_path, 'static', 'images', 'logo.png'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
