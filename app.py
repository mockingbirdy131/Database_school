from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from sqlalchemy import text

from config import Config
from models import db, User, ReportAccessLog
from reports import build_student_report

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
            login_user(user)
            flash(f'Добро пожаловать, {user.first_name}!', 'success')
            next_url = request.args.get('next')
            return redirect(next_url or url_for('dashboard'))
        flash('Неверный email или пароль.', 'danger')

    return render_template('login.html')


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