"""Sends test messages and the alerts of the panel itself exactly the way the miner would."""
from urllib.parse import quote

import requests

import discord_card
from messages import Message


def _post(url, **kwargs):
    return requests.post(url, timeout=10, **kwargs)


def _telegram(v, text, title):
    return _post(f"https://api.telegram.org/bot{v['token']}/sendMessage", data={
        "chat_id": v["chat_id"], "text": text, "disable_notification": v["disable_notification"]})


def _discord(v, text, title, event=None, lang="en"):
    return discord_card.deliver(v["webhook_api"], discord_card.Cards().card(text, event, lang), text, title, timeout=10)


def _webhook(v, text, title):
    url = f"{v['endpoint']}?event_name=TEST&message={text}"
    return requests.request(v["method"], url, timeout=10)


def _matrix(v, text, title):
    base = f"https://{v['homeserver']}/_matrix/client/r0"
    login = _post(f"{base}/login", json={
        "user": v["username"], "password": v["password"], "type": "m.login.password"})
    if not login.ok:
        return login
    return _post(f"{base}/rooms/{quote(v['room_id'])}/send/m.room.message",
                 params={"access_token": login.json().get("access_token")},
                 json={"body": text, "msgtype": "m.text"})


def _pushover(v, text, title):
    return _post("https://api.pushover.net/1/messages.json", data={
        "user": v["userkey"], "token": v["token"], "message": text, "title": title,
        "priority": v["priority"], "sound": v["sound"]})


def _gotify(v, text, title):
    return _post(v["endpoint"], data={"message": text, "title": title, "priority": v["priority"]})


# title: the name of the panel, for services that show a sender
SENDERS = {"telegram": _telegram, "discord": _discord, "webhook": _webhook,
           "matrix": _matrix, "pushover": _pushover, "gotify": _gotify}


def send_alert(text, event, settings):
    """Sends the text through every service that is on and wants this event. Returns the names of those that failed."""
    failed = []
    for name, values in settings["notifications"].items():
        if not values["enabled"] or event not in values["events"]:
            continue
        # The cards of Discord are in the language of the panel, the other services get the line of the log
        extra = (event, settings["appearance"]["language"]) if name == "discord" else ()
        try:
            good = SENDERS[name](values, text, settings["appearance"]["name"], *extra).ok
        except (requests.RequestException, ValueError):
            good = False
        if not good:
            failed.append(name)
    return failed


def send_test(name, values, lang="en", title=discord_card.NAME):
    """None if it worked, otherwise a Message for the panel (never with an address or token)."""
    try:
        status = SENDERS[name](values, Message("test_message").say(lang), title).status_code
    except requests.Timeout:
        return Message("service_slow")
    except (requests.RequestException, ValueError):
        return Message("service_unreachable")
    if status < 300:
        return None
    if status in (400, 401, 403, 404):
        return Message("service_refused", status=status)
    return Message("service_limit") if status == 429 else Message("service_error", status=status)
