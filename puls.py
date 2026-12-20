#!/usr/bin/env python3
"""Пульс рабочего сервера rabota (слово Ивана 20.12.2026: «внешняя проверка с уведомлением в Telegram»).

molchanie - таймер дошёл до конца: ударов пульса не было 15 минут.
  Сервер снаружи не отвечает - пишу Ивану сразу (первый круг).
  Отвечает - мог сбоить сам GitHub: жду ещё круг и пишу на втором.
  Пишу один раз за аварию. Потом ставлю следующий круг: он же будит сторожа сайта, которого
  обычно будит rabota, - пока сервер лежит, за сайтом следят раз в 15 минут.
vernulsya - пульс возобновился: если о молчании писал, сообщаю, что сервер снова на связи.

Отметка «уже написал» - sostoyanie/puls.json в main. Журнал публичный: секретов и имён не печатать.
"""
import json, os, subprocess, sys, time, urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "docpavlovskiy-svg/storozh-sajta")
RABOTA = "2.31.62.117"
DOMAIN = "doctorpavlovskii.ru"
PROBA = os.environ.get("PROBA") == "da"
if PROBA:
    RABOTA = "192.0.2.1"  # учебный адрес, который не отвечает никогда: проба проходит путь настоящей аварии
STATE = "sostoyanie/puls-proba.json" if PROBA else "sostoyanie/puls.json"


def tg(text):
    if PROBA:
        text = "Проверка внешнего сторожа, это не авария.\n\n" + text
    data = json.dumps({"chat_id": os.environ["TG_CHAT"], "text": text}).encode()
    for i in range(3):
        try:
            urllib.request.urlopen(urllib.request.Request(
                "https://api.telegram.org/bot%s/sendMessage" % os.environ["TG_TOKEN"], data=data,
                headers={"Content-Type": "application/json"}), timeout=20)
            print("Ивану:", text.split("\n")[0])
            return True
        except Exception as e:
            print("telegram не принял:", type(e).__name__)
            time.sleep(5)
    return False


def otvechaet(ip=None):
    """Сайт по своему адресу (ip=None) или запасная копия прямо на rabota. Две попытки."""
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "20"]
    if ip:
        cmd += ["--resolve", "%s:443:%s" % (DOMAIN, ip)]
    for i in range(2):
        # Любой ответ 2xx-4xx - сервер жив: здесь важна связь, а не исправность запасной копии.
        kod = subprocess.run(cmd + ["https://%s/blog/api/health" % DOMAIN], capture_output=True, text=True).stdout.strip()
        print("ответ", ip or "сайт", kod)
        if kod[:1] in ("2", "3", "4"):
            return True
        if i == 0:
            time.sleep(10)
    return False


def zapusk(workflow, inputs):
    req = urllib.request.Request("https://api.github.com/repos/%s/actions/workflows/%s/dispatches" % (REPO, workflow),
                                 data=json.dumps({"ref": "main", "inputs": inputs}).encode(),
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                          "Accept": "application/vnd.github+json"})
    for i in range(3):
        try:
            urllib.request.urlopen(req, timeout=20)
            return True
        except Exception as e:
            print("запуск", workflow, "не вышел:", type(e).__name__)
            time.sleep(5)
    return False


def prochitat():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def sohranit(s):
    json.dump(s, open(STATE, "w"))
    git = lambda *a: subprocess.run(["git", *a]).returncode == 0
    git("config", "user.name", "storozh"), git("config", "user.email", "storozh@users.noreply.github.com")
    git("add", STATE)
    if not git("commit", "-qm", "пульс: " + ("молчит" if s.get("napisano") else "на связи")):
        return
    for i in range(3):
        if git("pull", "-q", "--rebase", "origin", "main") and git("push", "-q", "origin", "HEAD:main"):
            return
        time.sleep(5)
    print("отметка не сохранилась")


def molchanie(krug):
    s = prochitat()
    zhiv = otvechaet(RABOTA)
    if not s.get("napisano"):
        text = None
        if not zhiv:
            sajt = ("Сайт и личные кабинеты работают: они на другом сервере, в Москве."
                    if otvechaet() else "Сайт сейчас тоже не отвечает, за ним следит отдельный сторож.")
            text = ("🔴 Рабочий сервер не отвечает больше 15 минут.\n\n" + sajt +
                    "\n\nСкорее всего, не работают: офис, боты, кабинет исследователя, ночные задания."
                    "\n\nЧто нажать: откройте Клода на Маке и напишите «сервер не отвечает».")
        elif krug >= 2:
            text = ("🟡 Рабочий сервер отвечает, но его внутренний сторож молчит больше получаса."
                    "\n\nПока он молчит, о поломках офиса, ботов и копий никто не сообщит."
                    "\n\nЧто нажать: откройте Клода на Маке и напишите «сторож сервера молчит».")
        if text and tg(text):
            sohranit({"napisano": int(time.time())})
    if not PROBA:
        zapusk("storozh.yml", {"deistvie": "prohod"})
    # Последним: новый прогон отменяет этот. В пробе кругов два, иначе она шла бы вечно.
    if not (PROBA and krug >= 2):
        ok = zapusk("puls.yml", {"krug": str(krug + 1), "proba": "da" if PROBA else "net"})
        return 0 if ok else 1
    return 0


def vernulsya(pauza):
    if prochitat().get("napisano") and tg("🟢 Рабочий сервер снова на связи. Молчал %d мин.\n\n"
                                          "Нажимать ничего не нужно." % pauza):
        sohranit({})
    return 0


if __name__ == "__main__":
    sys.exit(vernulsya(int(os.environ["PAUZA"])) if sys.argv[1] == "vernulsya"
             else molchanie(int(os.environ["KRUG"])))
