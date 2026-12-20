#!/bin/bash
# Пульс rabota для внешнего сторожа (слово Ивана 20.12.2026): раз в 5 минут запускает puls.yml в
# storozh-sajta. Пульса нет 15 минут - GitHub сам пишет Ивану в Telegram.
# Бьётся, только если жив Дежурный (отметка zhiv моложе 20 минут): молчит он - молчит и пульс.
# Ключ тот же, что у negip-storozh-budilnik.sh, идёт в curl через stdin.
set -u
KLYUCH="$HOME/.negipertonia/storozh-budilnik-github"
ZHIV="$HOME/agenty/dezhurnyj/zhiv"
SOST="$HOME/agenty/dezhurnyj/puls"      # строка: время последнего удара, длина паузы, когда она кончилась
URL=https://api.github.com/repos/docpavlovskiy-svg/storozh-sajta/actions/workflows/puls.yml/dispatches
teper=$(date +%s)
[ -s "$KLYUCH" ] || { echo "$(date '+%F %T') нет ключа $KLYUCH"; exit 0; }
if [ $(( teper - $(stat -c %Y "$ZHIV" 2>/dev/null || echo 0) )) -gt 1200 ]; then
  echo "$(date '+%F %T') Дежурный молчит больше 20 минут - пульс не бью"; exit 0
fi
read -r posl pauza konec < "$SOST" 2>/dev/null || true
posl=${posl:-$teper}; pauza=${pauza:-0}; konec=${konec:-0}
proshlo=$(( (teper - posl) / 60 ))
# Длину паузы повторяю 15 минут: один прогон GitHub мог не успеть. Сообщение всё равно уйдёт одно.
if [ "$proshlo" -ge 15 ]; then pauza=$proshlo; konec=$teper
elif [ $(( teper - konec )) -gt 900 ]; then pauza=0; fi
kod=$(printf 'header = "Authorization: Bearer %s"\n' "$(tr -d ' \r\n' < "$KLYUCH")" |
  curl -s -o /dev/null -w '%{http_code}' --max-time 20 -K - -X POST \
    -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28" \
    -H "Content-Type: application/json" -d "{\"ref\":\"main\",\"inputs\":{\"pauza\":\"$pauza\"}}" "$URL")
case "$kod" in
  20?) echo "$teper $pauza $konec" > "$SOST.tmp" && mv "$SOST.tmp" "$SOST" ;;
  *) echo "$(date '+%F %T') пульс: GitHub ответил $kod" ;;
esac
exit 0
