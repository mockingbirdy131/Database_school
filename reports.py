from sqlalchemy import text
from models import db


def _mapping_all(sql, params):
    return [dict(r) for r in db.session.execute(text(sql), params).mappings().all()]


def _scalar(sql, params):
    return db.session.execute(text(sql), params).scalar()


def build_student_report(student_id):
    profile = db.session.execute(text("""
        SELECT id, role, first_name, middle_name, last_name, email, phone_number, hobbies
        FROM users
        WHERE id = :sid
    """), {"sid": student_id}).mappings().first()
    profile = dict(profile) if profile else None

    classes = _mapping_all("""
        SELECT c.id, c.name, c.grade,
               u.id AS teacher_id,
               u.last_name AS teacher_last,
               u.first_name AS teacher_first,
               u.middle_name AS teacher_middle,
               u.email AS teacher_email
        FROM class_user_link cul
        JOIN classes c ON c.id = cul.class_id
        JOIN users u ON u.id = c.owner_id
        WHERE cul.user_id = :sid
        ORDER BY c.grade, c.name
    """, {"sid": student_id})

    assignments = _mapping_all("""
        SELECT tcul.id AS assignment_id,
               tcul.test_id,
               t.title AS test_title,
               tcul.datetime_started AS assigned_started,
               tcul.datetime_ended AS assigned_ended,
               c.id AS class_id,
               c.name AS class_name,
               c.grade,
               cul.id AS class_user_link_id
        FROM test_class_user_link tcul
        JOIN class_user_link cul ON cul.id = tcul.class_user_link_id
        JOIN classes c ON c.id = cul.class_id
        JOIN tests t ON t.id = tcul.test_id
        WHERE cul.user_id = :sid
        ORDER BY tcul.datetime_started DESC NULLS LAST
    """, {"sid": student_id})

    test_total_tasks = {}
    for a in assignments:
        tid = a['test_id']
        if tid not in test_total_tasks:
            test_total_tasks[tid] = _scalar(
                "SELECT COUNT(*) FROM test_task_link WHERE test_id = :tid",
                {"tid": tid}
            ) or 0

    attempts_by_assignment = {}

    for a in assignments:
        aid = a['assignment_id']
        attempts = _mapping_all("""
            SELECT id, flag_is_finished, datetime_started, datetime_ended
            FROM test_attempt
            WHERE test_class_user_link_id = :aid
            ORDER BY datetime_started NULLS LAST
        """, {"aid": aid})

        for att in attempts:
            att_id = att['id']
            task_attempts = _mapping_all("""
                SELECT ta.id,
                       ta.task_id,
                       tk.text AS task_text,
                       tk.correct_answer,
                       ta.answer,
                       ta.datetime_started,
                       ta.time_spent,
                       ttl.order_number
                FROM task_attempt ta
                JOIN tasks tk ON tk.id = ta.task_id
                LEFT JOIN test_task_link ttl
                       ON ttl.test_id = :tid AND ttl.task_id = ta.task_id
                WHERE ta.test_attempt_id = :att_id
                ORDER BY ttl.order_number NULLS LAST, ta.datetime_started NULLS LAST
            """, {"tid": a['test_id'], "att_id": att_id})

            for ta in task_attempts:
                ans = (ta['answer'] or '').strip() if ta['answer'] is not None else ''
                correct = (ta['correct_answer'] or '').strip() if ta['correct_answer'] is not None else ''
                ta['is_answered'] = ans != ''
                ta['is_correct'] = ta['is_answered'] and ans == correct
                ta['is_wrong'] = ta['is_answered'] and ans != correct

            att['task_attempts'] = task_attempts
            att['total_tasks_in_test'] = test_total_tasks.get(a['test_id'], 0)

            answered_unique = len({ta['task_id'] for ta in task_attempts if ta['is_answered']})
            correct_unique = len({ta['task_id'] for ta in task_attempts if ta['is_correct']})
            wrong_unique = len({ta['task_id'] for ta in task_attempts if ta['is_wrong']})

            att['answered_count'] = answered_unique
            att['correct_count'] = correct_unique
            att['wrong_count'] = wrong_unique
            att['progress_percent'] = (
                round(100.0 * answered_unique / att['total_tasks_in_test'], 1)
                if att['total_tasks_in_test'] else 0.0
            )
            att['correct_percent_of_answered'] = (
                round(100.0 * correct_unique / answered_unique, 1)
                if answered_unique else 0.0
            )
            att['total_time_spent'] = sum((ta['time_spent'] or 0) for ta in task_attempts)
            att['avg_time_per_answered'] = (
                round(att['total_time_spent'] / answered_unique, 1)
                if answered_unique else 0.0
            )

        attempts_by_assignment[aid] = attempts

    for a in assignments:
        a['attempts'] = attempts_by_assignment.get(a['assignment_id'], [])

    all_task_attempts = []
    for a in assignments:
        for att in a['attempts']:
            all_task_attempts.extend(att['task_attempts'])

    total_attempts = sum(len(a['attempts']) for a in assignments)
    finished_attempts = sum(
        1 for a in assignments for att in a['attempts'] if att['flag_is_finished']
    )
    total_time = sum((ta['time_spent'] or 0) for ta in all_task_attempts)
    total_answered = sum(1 for ta in all_task_attempts if ta['is_answered'])
    total_correct = sum(1 for ta in all_task_attempts if ta['is_correct'])
    total_wrong = sum(1 for ta in all_task_attempts if ta['is_wrong'])

    progress_values = [
        att['progress_percent']
        for a in assignments for att in a['attempts']
        if att['total_tasks_in_test']
    ]
    avg_progress = round(sum(progress_values) / len(progress_values), 1) if progress_values else 0.0

    correct_values = [
        att['correct_percent_of_answered']
        for a in assignments for att in a['attempts']
        if att['answered_count']
    ]
    avg_correct = round(sum(correct_values) / len(correct_values), 1) if correct_values else 0.0

    error_stats = _mapping_all("""
        SELECT ta.task_id,
               tk.text AS task_text,
               tk.correct_answer,
               COUNT(*) AS total_answers,
               COUNT(*) FILTER (WHERE ta.answer IS DISTINCT FROM tk.correct_answer) AS wrong_count,
               COUNT(*) FILTER (WHERE ta.answer IS NULL OR btrim(ta.answer) = '') AS empty_count
        FROM task_attempt ta
        JOIN tasks tk ON tk.id = ta.task_id
        JOIN test_attempt t ON t.id = ta.test_attempt_id
        JOIN test_class_user_link tcul ON tcul.id = t.test_class_user_link_id
        JOIN class_user_link cul ON cul.id = tcul.class_user_link_id
        WHERE cul.user_id = :sid
        GROUP BY ta.task_id, tk.text, tk.correct_answer
        HAVING COUNT(*) FILTER (WHERE ta.answer IS DISTINCT FROM tk.correct_answer) > 0
        ORDER BY wrong_count DESC, ta.task_id
    """, {"sid": student_id})

    recent_attempts = _mapping_all("""
        SELECT ta.id AS attempt_id,
               t.title AS test_title,
               ta.flag_is_finished,
               ta.datetime_started,
               ta.datetime_ended
        FROM test_attempt ta
        JOIN test_class_user_link tcul ON tcul.id = ta.test_class_user_link_id
        JOIN class_user_link cul ON cul.id = tcul.class_user_link_id
        JOIN tests t ON t.id = tcul.test_id
        WHERE cul.user_id = :sid
        ORDER BY ta.datetime_started DESC NULLS LAST
        LIMIT 20
    """, {"sid": student_id})

    summary = {
        'total_assignments': len(assignments),
        'total_attempts': total_attempts,
        'finished_attempts': finished_attempts,
        'total_time_spent': total_time,
        'total_answered': total_answered,
        'total_correct': total_correct,
        'total_wrong': total_wrong,
        'avg_progress_percent': avg_progress,
        'avg_correct_percent': avg_correct,
    }

    return {
        'profile': profile,
        'classes': classes,
        'assignments': assignments,
        'summary': summary,
        'error_stats': error_stats,
        'recent_attempts': recent_attempts,
    }