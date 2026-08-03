import argparse
import requests
import time
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

parser = argparse.ArgumentParser()
parser.add_argument("-H", "--hosts", help = "Имя хоста")
parser.add_argument("-C", "--count", type=int, default=1, help = "Количество запросов")
parser.add_argument("-F", "--file", help = "Путь к файлу со списком хостов")
parser.add_argument("-O", "--output", help = "Путь к файлу для сохранения вывода")
args = parser.parse_args()


# Валидация формата хостов
def valid_host(hosts):
    host_list = []
    pattern = re.compile(r'^https://[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*\.[a-zA-Z]{2,}(:\d+)?(/.*)?$')
    for host in hosts:
        if pattern.match(host):
            host_list.append(host)
        else:
            print(f"Некорректный формат адреса {host}. Должен быть формата https://example.com")
    return host_list


# Проверка взаимного исключения аргументов
if not args.hosts and not args.file:
    print("Нет хостов")
    exit()

if args.hosts and args.file:
    print("Нельзя использовать одновременно -H и -F")
    exit()

# Получение списка хостов из командной строки или из файла
if args.hosts:
    raw_hosts = args.hosts.split(",")
else:
    try:
        with open(args.file, "r") as f:
            raw_hosts = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"Файл {args.file} не найден")
        exit()


host_list = valid_host(raw_hosts)

if not host_list:
    print("Нет ни одного валидного хоста")
    exit()


# Обработка одного хоста
def process_host(host, count):
    host_stats = {"success": 0, "failed": 0, "errors": 0, "times": []}

    for get in range(count):
        try: 
            start = time.perf_counter()
            response = requests.get(host, timeout=5)
            end = time.perf_counter()
            time_to_response = end - start
            if 200 <= response.status_code < 400:
                host_stats["times"].append(time_to_response)
                host_stats["success"] += 1
            else:
                host_stats["failed"] += 1
        except requests.exceptions.RequestException:
            host_stats["errors"] += 1

    return host_stats


stats = {}

# Многопоточная обработка
max_flows = min(10, len(host_list))

with ThreadPoolExecutor(max_workers=max_flows) as executor:
    futures = {executor.submit(process_host, host, args.count): host for host in host_list}

    for future in as_completed(futures):
        host = futures[future]
        try:
            stats[host] = future.result()
        except Exception as e:
            print(f"Ошибка при обработке хоста {host}: {e}")
            stats[host] = {"success": 0, "failed": 0, "errors": 0, "times": []}



# Формирование вывода результатов
output_lines = []

for host, data in stats.items():
    times = data["times"]
    if times:
        min_times = min(times)
        max_times = max(times)
        avg_times = sum(times)/len(times)
    else:
        min_times = max_times = avg_times = None

    output_lines.append(f"Host: {host}")
    output_lines.append(f"   Success: {data['success']}, Failed: {data['failed']}, Errors: {data['errors']}")
    if times:
        output_lines.append(f"   Min: {min_times:.3f}s, Max: {max_times:.3f}s, Avg: {avg_times:.3f}s")
    else:
        output_lines.append("   Min: N/A, Max: N/A, Avg: N/A")
    output_lines.append("-" * 40)

full_output = "\n".join(output_lines)

# Запись в файл или вывод в консоль
if args.output:
    with open(args.output, "w", encoding='utf-8') as f:
        f.write(full_output)
else:
    print(full_output)