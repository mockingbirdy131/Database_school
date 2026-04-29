import csv
import json
import datetime

data = dict()

us_id, cl_id = input().split()
with open('class_user_link.csv', encoding='UTF-8') as f:
    reader = csv.DictReader(f)
    ids = []
    for dic in reader:
        if dic['user_id'] == us_id and dic['class_id'] == cl_id:
            ids.append(dic['id'])   
with open('user.csv', encoding='UTF-8') as f:
    reader = csv.DictReader(f)
    for dic in reader:
        if dic['id'] == us_id:
            data['user'] = {
                "user_id": int(us_id),
                "full_name": f'{dic["last_name"]} {dic["first_name"]}',
                "class_id": int(cl_id)
            }
tests = []
with open('test_class_user_link.csv', encoding='UTF-8') as f:
    reader = csv.DictReader(f)
    for dic in reader:
        if dic['class_user_link_id'] in ids:
            time = 'datetime_started'
            dic[time] = datetime.datetime.strptime(dic[time], '%d.%m.%Y %H:%M:%S')
            flag = True
            for i in range(len(tests)):
                if dic[time] > tests[i][time]:
                    tests.insert(i, dic)
                    flag = False
                    break
            if flag:
                tests.append(dic)
with open('test.csv', encoding='UTF-8') as f:
    reader = csv.DictReader(f)
    names = {}
    for dic in reader:
        names[dic["id"]] = dic["title"]
with open('test_attempt.csv', encoding='UTF-8') as f:
    reader = csv.DictReader(f)
    attempts = {}
    for dic in reader:
        attempts[dic['test_class_user_link_id']] = dic

k = 0
k_corr_perc = 0
correct_persent_total = 0.0
data_tests = []
for test in tests:
    name = names[test["test_id"]]
    idd = test["id"]
    data_test = {
        "test_id": int(test["test_id"]),
        "title": name
    }
    if idd in attempts:
        if attempts[idd]['flag_is_finished'] == 'TRUE':
            k += 1
    for attempt in attempts.values():
        if attempt['test_class_user_link_id'] == test["id"]:
            test_attempt_id = attempt['id']
    test_tasks = []
    tasks = dict()
    with open('test_task_link.csv', encoding='UTF-8') as f:
        reader = csv.DictReader(f)
        for dic in reader:
            if test['test_id'] == dic["test_id"]:
                tasks[dic["task_id"]] = dic["order_number"]
    answers = dict()
    with open('task.csv', encoding='UTF-8') as f:
        reader = csv.DictReader(f)
        for dic in reader:
            if dic['id'] in tasks:
                answers[dic['id']] = dic
    task_attempts = dict()
    with open('task_attempt.csv', encoding='UTF-8') as f:
        reader = csv.DictReader(f)
        for dic in reader:
            if dic["test_attempt_id"] == test_attempt_id:
                task_attempts[dic["task_id"]] = dic
    time = 0
    did = 0
    right = 0
    for task_id, order_number in sorted(tasks.items(), key=lambda x: int(x[1])):
        if task_id in task_attempts:
            attempt = task_attempts[task_id]
            if attempt["answer"].strip() != '':
                did += 1
                time += int(attempt["time_spent"])
                flag = 'FALSE'
                if attempt["answer"] == answers[task_id]["correct_answer"]:
                    right += 1
                    flag = 'TRUE'
            else:
                flag = '?'
        else:
            flag = '?'
        test_tasks.append({
            'order_number': int(order_number),
            'task_id': int(task_id),
            'is_correct': flag
        })
    data_test["tasks"] = test_tasks
    data_test["progress_percent"] = round(did * 100 / len(tasks), 1) if len(tasks) != 0 else 0.0
    data_test["correct_percent"] = round(right * 100 / did, 1) if did != 0 else 0.0
    if data_test["correct_percent"] != 0.0:
        correct_persent_total += data_test["correct_percent"]
        k_corr_perc += 1
    H = time // 3600
    time %= 3600
    data_test['time'] = f'{H:02d}:{time // 60:02d}:{time % 60:02d}'
    data_test['date_assigned'] = test['datetime_started'].strftime('%d.%m.%y')
    data_tests.append(data_test)

data['progress'] = {
    'tests_completed': k,
    'tests_total': len(tests),
    'accuracy_average_percent': round(correct_persent_total / k_corr_perc, 1) if k_corr_perc != 0 else 0.0
}
data["tests"] = data_tests

print(json.dumps(data, ensure_ascii=False, indent=2))
