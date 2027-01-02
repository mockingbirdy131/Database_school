from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from sqlalchemy import text

from config import Config
from models import db, User, ReportAccessLog
from reports import build_student_report

import io
import base64
import secrets
import pyotp
import qrcode
from datetime import datetime, timezone
from flask import session
from models import db, User, ReportAccessLog, TotpBackupCode

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Пожалуйста, войдите в систему.'
login_manager.login_message_category = 'warning'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def is_teacher(user):
    return (user.role or '').strip().lower() in ('teacher', 'учитель', 'преподаватель')


def is_student(user):
    return (user.role or '').strip().lower() in ('student', 'ученик')


def teacher_can_access_student(teacher_id, student_id):
    row = db.session.execute(text("""
        SELECT 1
        FROM classes c
        JOIN class_user_link cul ON cul.class_id = c.id
        WHERE c.owner_id = :tid AND cul.user_id = :sid
        LIMIT 1
    """), {"tid": teacher_id, "sid": student_id}).first()
    return row is not None


@app.template_filter('dt')
def format_dt(value):
    if value is None:
        return '—'
    if hasattr(value, 'strftime'):
        return value.strftime('%d.%m.%Y %H:%M')
    return str(value)


@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = (request.form.get('email') or '').strip()
        password = request.form.get('password') or ''
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            next_url = request.args.get('next') or request.form.get('next')
            if user.two_factor_active:
                session['pending_user_id'] = user.id
                session['pending_next'] = next_url
                return redirect(url_for('two_factor'))
            session.pop('pending_user_id', None)
            session.pop('pending_next', None)
            login_user(user)
            flash(f'Добро пожаловать, {user.first_name}!', 'success')
            return redirect(next_url or url_for('dashboard'))

        flash('Неверный email или пароль.', 'danger')

    return render_template('login.html')


# ---------- Второй фактор ----------
@app.route('/2fa', methods=['GET', 'POST'])
def two_factor():
    if current_user.is_authenticated:
        session.pop('pending_user_id', None)
        session.pop('pending_next', None)
        return redirect(url_for('dashboard'))

    pending_id = session.get('pending_user_id')
    if not pending_id:
        return redirect(url_for('login'))

    user = db.session.get(User, pending_id)
    if not user or not user.two_factor_active:
        session.pop('pending_user_id', None)
        return redirect(url_for('login'))

    if request.method == 'POST':
        code = (request.form.get('code') or '').strip().replace(' ', '').replace('-', '')

        # 1) TOTP-код из приложения
        totp = pyotp.TOTP(user.totp_secret)
        if code.isdigit() and len(code) == 6 and totp.verify(code, valid_window=1):
            return _finish_login(user, 'success', 'Добро пожаловать!')

        # 2) Резервный код
        for bc in TotpBackupCode.query.filter_by(user_id=user.id, used_at=None).all():
            if bc.check_code(code):
                bc.used_at = datetime.now(timezone.utc)
                db.session.commit()
                return _finish_login(user, 'warning',
                                     'Вход выполнен с помощью резервного кода. '
                                     'Сохраните оставшиеся коды в надёжном месте.')

        flash('Неверный код. Попробуйте снова.', 'danger')

    return render_template('two_factor.html')


def _finish_login(user, category, message):
    next_url = session.pop('pending_next', None)
    session.pop('pending_user_id', None)
    login_user(user)
    flash(message, category)
    return redirect(next_url or url_for('dashboard'))


# ---------- Настройки пользователя ----------
@app.route('/settings')
@login_required
def settings():
    remaining = TotpBackupCode.query.filter_by(
        user_id=current_user.id, used_at=None
    ).count()
    return render_template('settings.html', remaining_codes=remaining)

# ---------- Смена пароля ----------
@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    current_pw = request.form.get('current_password') or ''
    new_pw = request.form.get('new_password') or ''
    confirm_pw = request.form.get('confirm_password') or ''

    if not current_user.check_password(current_pw):
        flash('Неверный текущий пароль.', 'danger')
        return redirect(url_for('settings'))

    if len(new_pw) < 8:
        flash('Новый пароль должен содержать не менее 8 символов.', 'danger')
        return redirect(url_for('settings'))

    if new_pw != confirm_pw:
        flash('Новый пароль и подтверждение не совпадают.', 'danger')
        return redirect(url_for('settings'))

    if current_user.check_password(new_pw):
        flash('Новый пароль совпадает с текущим. Придумайте другой.', 'warning')
        return redirect(url_for('settings'))

    current_user.set_password(new_pw)
    db.session.commit()

    flash('Пароль успешно изменён.', 'success')

    logout_user()
    return redirect(url_for('login'))
    

# ---------- Включение 2FA ----------
@app.route('/setup-2fa', methods=['GET', 'POST'])
@login_required
def setup_2fa():
    if current_user.two_factor_active:
        flash('Двухфакторная аутентификация уже включена.', 'info')
        return redirect(url_for('settings'))

    if not current_user.totp_secret:
        current_user.totp_secret = pyotp.random_base32()
        db.session.commit()

    if request.method == 'POST':
        code = (request.form.get('code') or '').strip().replace(' ', '')
        totp = pyotp.TOTP(current_user.totp_secret)
        if code.isdigit() and len(code) == 6 and totp.verify(code, valid_window=1):
            current_user.totp_enabled = True

            # Сбросим старые резервные коды, если были
            TotpBackupCode.query.filter_by(user_id=current_user.id).delete()

            # Сгенерируем 8 новых
            plain_codes = []
            for _ in range(8):
                raw = secrets.token_hex(4).upper()
                bc = TotpBackupCode(user_id=current_user.id)
                bc.set_code(raw)
                db.session.add(bc)
                plain_codes.append(raw)

            db.session.commit()
            session['backup_codes_once'] = plain_codes
            return redirect(url_for('show_backup_codes'))

        flash('Неверный код. Проверьте время на устройстве и попробуйте снова.', 'danger')

    # QR-код
    totp_uri = pyotp.TOTP(current_user.totp_secret).provisioning_uri(
        name=current_user.email,
        issuer_name='School DB'
    )
    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(totp_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return render_template('setup_2fa.html', qr_b64=qr_b64,
                           secret=current_user.totp_secret)


# ---------- Показ резервных кодов (один раз) ----------
@app.route('/setup-2fa/backup-codes')
@login_required
def show_backup_codes():
    codes = session.pop('backup_codes_once', None)
    if not codes:
        flash('Резервные коды уже показаны. Вы можете сгенерировать новые в настройках.', 'info')
        return redirect(url_for('settings'))
    return render_template('show_backup_codes.html', codes=codes)


# ---------- Выключение 2FA ----------
@app.route('/disable-2fa', methods=['POST'])
@login_required
def disable_2fa():
    password = request.form.get('password') or ''
    if not current_user.check_password(password):
        flash('Неверный пароль. 2FA не отключена.', 'danger')
        return redirect(url_for('settings'))

    current_user.totp_enabled = False
    current_user.totp_secret = None
    TotpBackupCode.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()

    flash('Двухфакторная аутентификация отключена.', 'warning')
    return redirect(url_for('settings'))


# ---------- Перегенерация резервных кодов ----------
@app.route('/regenerate-backup-codes', methods=['POST'])
@login_required
def regenerate_backup_codes():
    if not current_user.two_factor_active:
        flash('Сначала включите 2FA.', 'warning')
        return redirect(url_for('settings'))

    password = request.form.get('password') or ''
    if not current_user.check_password(password):
        flash('Неверный пароль.', 'danger')
        return redirect(url_for('settings'))

    TotpBackupCode.query.filter_by(user_id=current_user.id).delete()
    plain_codes = []
    for _ in range(8):
        raw = secrets.token_hex(4).upper()
        bc = TotpBackupCode(user_id=current_user.id)
        bc.set_code(raw)
        db.session.add(bc)
        plain_codes.append(raw)
    db.session.commit()

    session['backup_codes_once'] = plain_codes
    return redirect(url_for('show_backup_codes'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    if is_teacher(current_user):
        classes = db.session.execute(text("""
            SELECT c.id, c.name, c.grade,
                   (SELECT COUNT(*) FROM class_user_link cul WHERE cul.class_id = c.id) AS students_count
            FROM classes c
            WHERE c.owner_id = :tid
            ORDER BY c.grade, c.name
        """), {"tid": current_user.id}).mappings().all()

        students = db.session.execute(text("""
            SELECT DISTINCT u.id, u.last_name, u.first_name, u.middle_name, u.email,
                   c.name AS class_name, c.grade
            FROM classes c
            JOIN class_user_link cul ON cul.class_id = c.id
            JOIN users u ON u.id = cul.user_id
            WHERE c.owner_id = :tid
            ORDER BY c.grade, c.name, u.last_name, u.first_name
        """), {"tid": current_user.id}).mappings().all()

        return render_template('teacher_dashboard.html', classes=classes, students=students)

    return redirect(url_for('student_report', student_id=current_user.id))


@app.route('/report/student/<int:student_id>')
@login_required
def student_report(student_id):
    student = db.session.get(User, student_id)
    if student is None:
        abort(404)

    if is_student(current_user) and current_user.id != student_id:
        abort(403)
    if is_teacher(current_user) and not teacher_can_access_student(current_user.id, student_id):
        abort(403)

    log = ReportAccessLog(
        user_id=current_user.id,
        report_type='student_progress',
        student_id=student_id,
        parameters={
            'role': current_user.role,
            'path': request.path,
            'ip': request.remote_addr,
        },
    )
    db.session.add(log)
    db.session.commit()

    data = build_student_report(student_id)
    return render_template('student_report.html', student=student, data=data)


@app.errorhandler(403)
def forbidden(e):
    return render_template('error.html', code=403, message='Доступ запрещён.'), 403


@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', code=404, message='Страница не найдена.'), 404


if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)
