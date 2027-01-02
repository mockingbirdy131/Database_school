from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.dialects.postgresql import JSONB

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(20), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    middle_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    phone_number = db.Column(db.String(20))
    hobbies = db.Column(db.Text)
    password_hash = db.Column(db.String(255), nullable=True)
    totp_secret = db.Column(db.String(32))
    totp_enabled = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    @property
    def two_factor_active(self):
        return bool(self.totp_enabled and self.totp_secret)


class Classes(db.Model):
    __tablename__ = 'classes'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    grade = db.Column(db.Integer, nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)


class ClassUserLink(db.Model):
    __tablename__ = 'class_user_link'
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)


class Test(db.Model):
    __tablename__ = 'tests'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)


class Task(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    correct_answer = db.Column(db.String(10), nullable=False)


class TestTaskLink(db.Model):
    __tablename__ = 'test_task_link'
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey('tests.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    order_number = db.Column(db.Integer, nullable=False)


class TestClassUserLink(db.Model):
    __tablename__ = 'test_class_user_link'
    id = db.Column(db.Integer, primary_key=True)
    test_id = db.Column(db.Integer, db.ForeignKey('tests.id'), nullable=False)
    class_user_link_id = db.Column(db.Integer, db.ForeignKey('class_user_link.id'), nullable=False)
    datetime_started = db.Column(db.DateTime, nullable=False)
    datetime_ended = db.Column(db.DateTime)


class TestAttempt(db.Model):
    __tablename__ = 'test_attempt'
    id = db.Column(db.Integer, primary_key=True)
    test_class_user_link_id = db.Column(db.Integer, db.ForeignKey('test_class_user_link.id'), nullable=False)
    flag_is_finished = db.Column(db.Boolean, default=False)
    datetime_started = db.Column(db.DateTime, nullable=True)
    datetime_ended = db.Column(db.DateTime)


class TaskAttempt(db.Model):
    __tablename__ = 'task_attempt'
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('tasks.id'), nullable=False)
    test_attempt_id = db.Column(db.Integer, db.ForeignKey('test_attempt.id'), nullable=False)
    answer = db.Column(db.String(10))
    datetime_started = db.Column(db.DateTime, nullable=True)
    time_spent = db.Column(db.Integer, default=0)


class ReportAccessLog(db.Model):
    __tablename__ = 'report_access_log'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    report_type = db.Column(db.String(50), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    accessed_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    parameters = db.Column(JSONB)


class TotpBackupCode(db.Model):
    __tablename__ = 'totp_backup_codes'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    code_hash = db.Column(db.String(255), nullable=False)
    used_at = db.Column(db.DateTime)

    def set_code(self, code):
        self.code_hash = generate_password_hash(code.strip().upper())

    def check_code(self, code):
        return check_password_hash(self.code_hash, code.strip().upper())
