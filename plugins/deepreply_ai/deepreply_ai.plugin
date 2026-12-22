# DeepReply AI — exteraGram plugin
# Local dashboard, allowlists, bounded history and diagnostics.
# AI-generated replies and posts are labeled.

import json
import os
import time
import threading
from typing import Any, List

import requests

from base_plugin import BasePlugin, HookResult, MenuItemData, MenuItemType
from ui.settings import Header, Divider, Input, Selector, Switch, Text
from client_utils import GLOBAL_QUEUE, run_on_queue, get_messages_controller
from file_utils import ensure_dir_exists, get_plugins_dir, read_file, write_file
from ui.bulletin import BulletinHelper

__id__ = "deepreply_ai"
__name__ = "DeepReply AI"
__description__ = "AI replies with configurable chat and channel allowlists, local history and diagnostics."
__author__ = "kkiyama228"
__version__ = "0.8.1"
__icon__ = "exteraPlugins/1"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.5.0"
__requirements__ = ["requests"]
__category__ = ["integrations", "chats", "tools"]

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
MODEL = "gemini-3.8-flash"
QWEN_API_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"
QWEN_MODEL = "qwen-plus"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"
PROVIDERS = ["Google Gemini", "Qwen", "Groq"]
AI_LABEL = "🤖 AI-ответ DeepReply:\n"
MAX_INPUT_CHARS = 5000
MAX_REPLY_CHARS = 900
MAX_HISTORY_ITEMS = 150
MAX_CHANNELS = 5
PUBLISH_INTERVALS = [24, 48, 72]


class DeepReplyAIPlugin(BasePlugin):
    def on_plugin_load(self):
        self._active = True
        self._post_job_started = False
        self._last_reply_at = {}
        self._data_dir = os.path.join(get_plugins_dir(), "deepreply_ai_data")
        self._history_path = os.path.join(self._data_dir, "history.json")
        ensure_dir_exists(self._data_dir)
        self._history = self._load_history()
        self.add_hook("TL_updateNewMessage")
        self.add_hook("TL_updateShortMessage")
        self.add_hook("TL_updateShort")
        self.add_hook("TL_updates")
        self.add_hook("TL_updatesCombined")
        self.add_menu_item(MenuItemData(
            menu_type=MenuItemType.CHAT_ACTION_MENU,
            text="DeepReply: диагностика ID чата",
            on_click=self._debug_menu_context,
            icon="msg_info",
            subtext="Показывает, какие данные меню передаёт плагину",
            priority=4,
        ))
        self.add_menu_item(MenuItemData(
            menu_type=MenuItemType.CHAT_ACTION_MENU,
            text="DeepReply: разрешить/убрать этот канал",
            on_click=self._toggle_channel_from_menu,
            icon="msg_channel",
            subtext="Добавляет или убирает канал из списка публикаций",
            priority=5,
        ))
        self.add_menu_item(MenuItemData(
            menu_type=MenuItemType.CHAT_ACTION_MENU,
            text="DeepReply: разрешить/убрать автоответы в этом чате",
            on_click=self._toggle_chat_from_menu,
            icon="msg_message",
            subtext="Работает только для личных чатов",
            priority=6,
        ))
        self.add_menu_item(MenuItemData(
            menu_type=MenuItemType.CHAT_ACTION_MENU,
            text="DeepReply: проверить подключение ИИ",
            on_click=self._test_api,
            icon="msg_check",
            subtext="Запускает отдельную проверку подключения",
            priority=7,
        ))
        self.logger.info("DeepReply AI 0.8.1 loaded; Gemini, Qwen and Groq providers available")
        self._watch_auto_publish()

    # ---------- Settings dashboard ----------
    def create_settings(self) -> List[Any]:
        key_ok = bool(self._get_provider_credentials()[1])
        chats = self._read_json_setting("allowed_chats_json", {})
        channels = self._read_json_setting("allowed_channels_json", {})
        history_count = len(self._history)
        status = "🟢 Ключ добавлен" if key_ok else "🔴 Нет API-ключа"
        return [
            Header(text="DEEPREPLY AI  •  ПАНЕЛЬ УПРАВЛЕНИЯ"),
            Text(text=status + "   |   История: " + str(history_count) + " записей"),
            Text(text="Личные чаты: " + str(len(chats)) + " в списке разрешённых   •   Каналы: " + str(len(channels)) + "/" + str(MAX_CHANNELS)),
            Text(text="Подключение и ключ", icon="msg_settings", create_sub_fragment=self._connection_page),
            Text(text="Автоответы", icon="msg_message", create_sub_fragment=self._replies_page),
            Text(text="Публикации и список каналов", icon="msg_channel", create_sub_fragment=self._publishing_page),
            Text(text="История входящих и отправленных сообщений", icon="msg_recent", create_sub_fragment=self._history_page),
            Text(text="Диагностика и проверка API", icon="msg_info", create_sub_fragment=self._diagnostics_page),
            Divider(),
            Text(text="Важно: история хранится локально на устройстве. Текст сообщения отправляется выбранному ИИ-провайдеру только при включённом автоответе. Не используй это в конфиденциальных переписках.", red=True),
        ]

    def _connection_page(self):
        return [
            Header(text="ПОДКЛЮЧЕНИЕ ИИ-ПРОВАЙДЕРА"),
            Selector(key="ai_provider", text="Выбери ИИ", default=0, items=PROVIDERS),
            Divider(text="Google Gemini"),
            Input(key="api_key", text="API-ключ Gemini", default="", subtext="Старый ключ Gemini сохранён. Не отправляй его никому."),
            Text(text="Модель Gemini: " + MODEL),
            Divider(text="Qwen от Alibaba Cloud"),
            Input(key="qwen_api_key", text="API-ключ Qwen", default="", subtext="Ключ Model Studio для региона Singapore. Не публикуй его."),
            Text(text="Модель Qwen: " + QWEN_MODEL),
            Divider(text="Groq"),
            Input(key="groq_api_key", text="API-ключ Groq", default="", subtext="Ключ GroqCloud. Не отправляй его в чаты и не публикуй."),
            Text(text="Модель Groq: " + GROQ_MODEL),
            Text(text="Проверить подключение выбранного ИИ", icon="msg_check", on_click=self._test_api),
            Text(text=str(self.get_setting("last_api_status", "Проверка ещё не запускалась"))),
        ]

    def _replies_page(self):
        allowed = self._read_json_setting("allowed_chats_json", {})
        rows = [
            Header(text="АВТООТВЕТЫ"),
            Switch(key="enabled", text="Включить автоответы", default=False, subtext="Только новые входящие текстовые сообщения."),
            Switch(key="reply_allowlist_only", text="Отвечать только в выбранных чатах", default=True, subtext="Включено: отвечает только в выбранных личных чатах."),
            Selector(key="reply_style", text="Стиль ответа", default=0, items=["Спокойный и естественный", "Дружелюбный", "С юмором, без грубости"]),
            Selector(key="reply_length", text="Длина ответа", default=0, items=["Коротко", "Средне", "Подробно"]),
            Selector(key="reply_delay", text="Задержка перед ответом", default=1, items=["0 секунд", "3 секунды", "5 секунд", "10 секунд"]),
            Switch(key="save_history", text="Сохранять историю", default=True, subtext="Локально на устройстве, максимум 150 записей."),
            Divider(text="Разрешённые личные чаты"),
            Text(text="Чтобы добавить или убрать чат, открой его меню действий и нажми «DeepReply: разрешить/убрать автоответы в этом чате»."),
        ]
        if allowed:
            for peer_id, title in sorted(allowed.items(), key=lambda item: str(item[1]).lower()):
                rows.append(Text(text="Убрать чат: " + str(title) + "  [" + str(peer_id) + "]", icon="msg_delete", on_click=lambda view, pid=str(peer_id): self._remove_chat(pid)))
        else:
            rows.append(Text(text="Пока список пуст."))
        return rows

    def _publishing_page(self):
        channels = self._read_json_setting("allowed_channels_json", {})
        rows = [
            Header(text="АВТОПУБЛИКАЦИЯ"),
            Switch(key="auto_publish", text="Разрешить автоматические публикации", default=False, subtext="Публикации только в каналах из списка ниже."),
            Selector(key="publish_interval", text="Минимальный интервал", default=0, items=["24 часа", "48 часов", "72 часа"]),
            Selector(key="post_length", text="Размер публикации", default=0, items=["Короткая — 1–2 предложения", "Обычная — 2–4 предложения"]),
            Text(text="Темы выбирает ИИ. Не чаще одной публикации за выбранный интервал на весь плагин. Минимум — 24 часа."),
            Divider(text="Каналы, в которых разрешена публикация"),
            Text(text="Открой канал → меню действий → «DeepReply: разрешить/убрать этот канал». Можно добавить до " + str(MAX_CHANNELS) + " каналов."),
        ]
        if channels:
            for peer_id, info in sorted(channels.items(), key=lambda item: str(item[1].get("title", "")).lower()):
                title = info.get("title", "Канал")
                rows.append(Text(text="Убрать канал: " + str(title) + "  [" + str(peer_id) + "]", icon="msg_delete", on_click=lambda view, pid=str(peer_id): self._remove_channel(pid)))
        else:
            rows.append(Text(text="Список каналов пока пуст."))
        return rows

    def _history_page(self):
        rows = [
            Header(text="ЛОКАЛЬНАЯ ИСТОРИЯ"),
            Text(text="Записываются только сообщения, которые плагин обработал, ответы ИИ и публикации. Это не полный архив всех прочитанных в Telegram сообщений."),
            Text(text="Очистить историю", icon="msg_delete", red=True, on_click=self._clear_history),
            Divider(),
        ]
        if not self._history:
            rows.append(Text(text="История пока пустая."))
        else:
            for item in reversed(self._history[-40:]):
                stamp = time.strftime("%d.%m %H:%M", time.localtime(item.get("time", 0)))
                label = item.get("kind", "Событие")
                status = item.get("status", "")
                body = str(item.get("text", ""))[:220]
                rows.append(Text(text=stamp + " • " + label + " • " + status + "\n" + body))
        return rows

    def _diagnostics_page(self):
        return [
            Header(text="ДИАГНОСТИКА"),
            Text(text="Статус автоответа: " + str(self.get_setting("last_reply_status", "Ожидает входящего сообщения"))),
            Text(text="Последняя ошибка: " + str(self.get_setting("last_error", "Ошибок пока не записано"))),
            Text(text="Для сбора данных открой меню чата и нажми «DeepReply: диагностика ID чата».", red=True),
            Text(text="Проверить API выбранного ИИ", icon="msg_check", on_click=self._test_api),
            Text(text="Проверка выполняет короткий запрос к выбранному провайдеру; API-ключ не записывается в журнал."),
            Text(text="Версия плагина: 0.8.1"),
        ]

    # ---------- Local data ----------
    def _read_json_setting(self, key, default):
        try:
            value = self.get_setting(key, "")
            return json.loads(value) if value else default
        except Exception:
            return default

    def _save_json_setting(self, key, value):
        self.set_setting(key, json.dumps(value, ensure_ascii=False), reload_settings=True)

    def _load_history(self):
        try:
            raw = read_file(self._history_path)
            return json.loads(raw) if raw else []
        except Exception:
            return []

    def _save_history(self):
        try:
            write_file(self._history_path, json.dumps(self._history[-MAX_HISTORY_ITEMS:], ensure_ascii=False))
        except Exception:
            self.logger.exception("DeepReply: could not save local history")

    def _record(self, kind, peer_id, text, status="OK"):
        if not self.get_setting("save_history", True):
            return
        try:
            self._history.append({
                "time": int(time.time()),
                "kind": str(kind),
                "peer": str(peer_id),
                "text": str(text or "")[:500],
                "status": str(status)[:40],
            })
            self._history = self._history[-MAX_HISTORY_ITEMS:]
            self._save_history()
        except Exception:
            self.logger.exception("DeepReply: history write failed")

    def _clear_history(self, view=None):
        self._history = []
        self._save_history()
        self.logger.info("DeepReply: local history cleared")

    def _set_error(self, message):
        safe = str(message or "Неизвестная ошибка")
        if "Bearer " in safe:
            safe = "Ошибка запроса; подробности скрыты"
        self.set_setting("last_error", safe[:240], reload_settings=True)
        self._record("Ошибка", "-", safe[:200], "ERROR")

    # ---------- Menu context diagnostics ----------
    def _context_get(self, context, key, default=None):
        """Read keys from Python dicts, Java maps and exteraGram TypeMap wrappers."""
        if context is None:
            return default
        if isinstance(context, dict):
            value = context.get(key, default)
            return default if value is None else value
        for method_name in ("get", "getOrDefault", "getValue"):
            try:
                getter = getattr(context, method_name, None)
                if callable(getter):
                    try:
                        value = getter(key)
                    except TypeError:
                        value = getter(key, default)
                    if value is not None:
                        return value
            except Exception:
                pass
        try:
            value = context[key]
            if value is not None:
                return value
        except Exception:
            pass
        try:
            value = getattr(context, str(key), None)
            if value is not None:
                return value
        except Exception:
            pass
        return default

    def _normalize_menu_context(self, value):
        """Convert Python dict, Java Map or TypeMap-like values into a safe dict."""
        if isinstance(value, dict):
            return value
        if value is None:
            return {}
        for keys_name in ("keySet", "keys"):
            try:
                keys_method = getattr(value, keys_name, None)
                getter = getattr(value, "get", None)
                if callable(keys_method) and callable(getter):
                    result = {}
                    for key in list(keys_method())[:100]:
                        try:
                            result[str(key)] = getter(key)
                        except Exception:
                            continue
                    if result:
                        return result
            except Exception:
                pass
        try:
            entries = getattr(value, "entrySet", None)
            if callable(entries):
                result = {}
                for entry in entries():
                    try:
                        result[str(entry.getKey())] = entry.getValue()
                    except Exception:
                        continue
                if result:
                    return result
        except Exception:
            pass
        try:
            items = getattr(value, "items", None)
            if callable(items):
                return {str(key): item for key, item in list(items())[:100]}
        except Exception:
            pass
        return {}

    def _read_object_value(self, obj, *names):
        if obj is None:
            return None
        mapped = self._normalize_menu_context(obj)
        for name in names:
            if name in mapped and mapped[name] is not None:
                return mapped[name]
        for name in names:
            try:
                value = getattr(obj, name, None)
                if value is not None:
                    return value
            except Exception:
                pass
            try:
                getter = getattr(obj, "get" + name[:1].upper() + name[1:], None)
                if callable(getter):
                    value = getter()
                    if value is not None:
                        return value
            except Exception:
                pass
        return None

    def _debug_menu_context(self, context):
        try:
            known = ("dialog_id", "userId", "user", "account", "context",
                     "chat", "chatId", "chatFull", "message")
            present = [key for key in known if self._context_get(context, key) is not None]
            peer_id, chat = self._context_chat(context)
            result = ("type=" + type(context).__name__ +
                      " | fields=" + (",".join(present) or "none") +
                      " | dialog_id=" + str(self._context_get(context, "dialog_id"))[:35] +
                      " | userId=" + str(self._context_get(context, "userId"))[:35] +
                      " | id=" + str(peer_id) +
                      " | chat=" + (type(chat).__name__ if chat is not None else "none"))
            self.set_setting("last_error", result[:230], reload_settings=True)
            self.logger.info("DeepReply menu diagnostic: %s", result[:500])
            self._show_menu_result("Диагностика записана. Открой настройки → Диагностика.", False)
        except Exception as exc:
            result = "diagnostic_error=" + type(exc).__name__ + ":" + str(exc)[:100]
            self.set_setting("last_error", result[:230], reload_settings=True)
            self.logger.exception("DeepReply menu diagnostic failed")
            self._show_menu_result("Ошибка диагностики: " + type(exc).__name__, True)

    # ---------- Chat menu allowlists ----------
    def _coerce_peer_id(self, value):
        """Convert numeric wrappers and Telegram user/chat objects to an integer ID."""
        if value is None or isinstance(value, bool):
            return None
        try:
            return int(value)
        except Exception:
            pass
        for method_name in ("longValue", "intValue", "getValue", "getId"):
            try:
                method = getattr(value, method_name, None)
                if callable(method):
                    converted = method()
                    if converted is not None and converted is not value:
                        return int(converted)
            except Exception:
                pass
        for attr_name in ("id", "user_id", "userId", "dialog_id"):
            try:
                converted = getattr(value, attr_name, None)
                if converted is not None and converted is not value:
                    result = self._coerce_peer_id(converted)
                    if result is not None:
                        return result
            except Exception:
                pass
        try:
            text = str(value).strip()
            if text and text.lstrip("-").isdigit():
                return int(text)
        except Exception:
            pass
        return None

    def _context_chat(self, context):
        nested = self._context_get(context, "context")
        sources = (context, nested)
        chat = self._context_get(context, "chat") or self._context_get(nested, "chat")
        user = (self._context_get(context, "user") or
                self._context_get(context, "userFull") or
                self._context_get(nested, "user") or
                self._context_get(nested, "userFull"))
        chat_full = (self._context_get(context, "chatFull") or
                     self._context_get(context, "chat_full") or
                     self._context_get(nested, "chatFull") or
                     self._context_get(nested, "chat_full"))
        if chat is None and chat_full is not None:
            chat = self._read_object_value(chat_full, "chat")
        if chat is None:
            chat = user

        peer_id = None
        for source in sources:
            if source is None:
                continue
            for key in ("dialog_id", "dialogId", "chatId", "chat_id",
                        "peer_id", "peerId", "userId", "user_id"):
                peer_id = self._coerce_peer_id(self._context_get(source, key))
                if peer_id not in (None, 0):
                    break
            if peer_id not in (None, 0):
                break

        if peer_id in (None, 0) and user is not None:
            peer_id = self._coerce_peer_id(
                self._read_object_value(user, "id", "user_id", "userId")
            )

        message = self._context_get(context, "message") or self._context_get(nested, "message")
        if peer_id in (None, 0) and message is not None:
            peer = self._read_object_value(message, "peer_id", "peerId")
            for name in ("user_id", "userId", "chat_id", "chatId", "channel_id", "channelId"):
                peer_id = self._coerce_peer_id(self._read_object_value(peer, name))
                if peer_id not in (None, 0):
                    break

        if peer_id in (None, 0) and chat is not None:
            peer_id = self._coerce_peer_id(self._read_object_value(chat, "id", "chat_id", "chatId"))

        if chat is None and peer_id not in (None, 0):
            try:
                account = self._coerce_peer_id(self._context_get(context, "account", 0)) or 0
                controller = get_messages_controller(account)
                if controller is not None:
                    cache_id = abs(peer_id)
                    chat = controller.getChat(cache_id)
                    if chat is None:
                        chat = controller.getUser(cache_id)
            except Exception:
                self.logger.exception("DeepReply: Telegram cache lookup failed")

        if peer_id in (None, 0) and chat is not None:
            peer_id = self._coerce_peer_id(self._read_object_value(chat, "id", "chat_id", "chatId"))
        return peer_id, chat

    def _show_menu_result(self, message, error=False):
        try:
            if error:
                BulletinHelper.show_error(str(message))
            else:
                BulletinHelper.show_success(str(message))
        except Exception:
            self.logger.exception("DeepReply: could not show menu bulletin: %s", message)

    def _toggle_channel_from_menu(self, context):
        try:
            peer_id, chat = self._context_chat(context)
            self.logger.info("DeepReply channel menu clicked; peer_id=%s", peer_id)
            if peer_id in (None, 0):
                self.set_setting("last_error", "Меню вызвано, но exteraGram не передал ID чата. Ключи: " + ", ".join(map(str, self._normalize_menu_context(context).keys()))[:120], reload_settings=True)
                self._show_menu_result("Не удалось получить ID канала. Подробности — в журнале плагина.", True)
                self.logger.warning("DeepReply: channel context has no peer id; context=%s", str(context)[:1000])
                return
            if chat is None:
                self.set_setting("last_error", "ID получен (" + str(peer_id) + "), но объект канала не найден.", reload_settings=True)
                self._show_menu_result("ID получен, но канал не найден в кэше Telegram.", True)
                return
            is_broadcast = bool(self._read_object_value(chat, "broadcast") or self._read_object_value(chat, "channel"))
            is_megagroup = bool(self._read_object_value(chat, "megagroup"))
            if not is_broadcast or is_megagroup:
                self.set_setting("last_error", "Выбранный диалог не является вещательным каналом.", reload_settings=True)
                self._show_menu_result("Это не канал для публикаций. Группы и супергруппы не подходят.", True)
                return
            if peer_id > 0:
                peer_id = -peer_id
            channels = self._read_json_setting("allowed_channels_json", {})
            key = str(peer_id)
            title = str(self._read_object_value(chat, "title") or "Канал")
            if key in channels:
                del channels[key]
                result_text = "Канал удалён: " + title
            else:
                if len(channels) >= MAX_CHANNELS:
                    self._show_menu_result("Достигнут лимит: максимум " + str(MAX_CHANNELS) + " каналов.", True)
                    return
                channels[key] = {"title": title, "account": int(self._context_get(context, "account", 0) or 0)}
                result_text = "Канал добавлен: " + title
            self._save_json_setting("allowed_channels_json", channels)
            self.set_setting("last_error", result_text, reload_settings=True)
            self._post_job_started = False
            self.logger.info("DeepReply: %s; peer_id=%s", result_text, peer_id)
            self._show_menu_result(result_text)
        except Exception as exc:
            self.set_setting("last_error", "Ошибка добавления канала: " + str(exc)[:160], reload_settings=True)
            self.logger.exception("DeepReply: channel menu handler crashed")
            self._show_menu_result("Ошибка обработчика канала. Открой диагностику.", True)

    def _toggle_chat_from_menu(self, context):
        try:
            peer_id, chat = self._context_chat(context)
            self.logger.info("DeepReply private-chat menu clicked; peer_id=%s", peer_id)
            if peer_id in (None, 0):
                self.set_setting("last_error", "Меню вызвано, но ID чата не передан.", reload_settings=True)
                self._show_menu_result("Не удалось определить личный чат.", True)
                self.logger.warning("DeepReply: private-chat context missing id; context=%s", str(context)[:1000])
                return
            if peer_id < 0:
                self._show_menu_result("Это не личная переписка. Для автоответов выбери личный чат.", True)
                return
            chats = self._read_json_setting("allowed_chats_json", {})
            key = str(peer_id)
            if key in chats:
                del chats[key]
                result_text = "Личный чат удалён из разрешённых."
            else:
                title = ""
                if chat is not None:
                    title = str(self._read_object_value(chat, "first_name") or self._read_object_value(chat, "title") or "")
                if not title:
                    user = self._context_get(context, "user") or self._context_get(context, "userFull")
                    title = str(self._read_object_value(user, "first_name") or self._read_object_value(user, "title") or ("Чат " + key))
                chats[key] = title
                result_text = "Личный чат добавлен: " + title
            self._save_json_setting("allowed_chats_json", chats)
            self.set_setting("last_error", result_text, reload_settings=True)
            self.logger.info("DeepReply: %s; peer_id=%s", result_text, peer_id)
            self._show_menu_result(result_text)
        except Exception as exc:
            self.set_setting("last_error", "Ошибка добавления личного чата: " + str(exc)[:160], reload_settings=True)
            self.logger.exception("DeepReply: private-chat menu handler crashed")
            self._show_menu_result("Ошибка обработчика личного чата. Открой диагностику.", True)

    def _remove_chat(self, peer_id):
        chats = self._read_json_setting("allowed_chats_json", {})
        chats.pop(str(peer_id), None)
        self._save_json_setting("allowed_chats_json", chats)

    def _remove_channel(self, peer_id):
        channels = self._read_json_setting("allowed_channels_json", {})
        channels.pop(str(peer_id), None)
        self._save_json_setting("allowed_channels_json", channels)
        self._post_job_started = False

    # ---------- API and message processing ----------
    def _start_background(self, target, args=(), delay_seconds=0, task_name="worker"):
        """Run network work outside GLOBAL_QUEUE so a stalled UI queue cannot block it."""
        def runner():
            try:
                if delay_seconds:
                    time.sleep(max(0, float(delay_seconds)))
                target(*args)
            except Exception as exc:
                self.logger.exception("DeepReply background task %s failed", task_name)
                try:
                    self._set_error("Фоновая задача " + task_name + ": " + type(exc).__name__)
                    self._set_reply_status("Ошибка фоновой задачи: " + task_name)
                except Exception:
                    pass

        try:
            worker = threading.Thread(target=runner, name="DeepReply-" + str(task_name), daemon=True)
            worker.start()
            return True
        except Exception as exc:
            self.logger.exception("DeepReply could not start background task %s", task_name)
            self._set_error("Не удалось запустить " + task_name + ": " + type(exc).__name__)
            self._set_reply_status("Не удалось запустить фоновую задачу: " + task_name)
            return False

    def _get_provider_credentials(self):
        selected = int(self.get_setting("ai_provider", 0) or 0)
        if selected == 1:
            provider, key_name = "qwen", "qwen_api_key"
        elif selected == 2:
            provider, key_name = "groq", "groq_api_key"
        else:
            provider, key_name = "gemini", "api_key"
        return provider, str(self.get_setting(key_name, "") or "").strip()

    def _provider_label(self, provider):
        return {"qwen": "Qwen", "groq": "Groq"}.get(provider, "Google Gemini")

    def _test_api(self, view=None):
        provider, api_key = self._get_provider_credentials()
        label = self._provider_label(provider)
        model = QWEN_MODEL if provider == "qwen" else (GROQ_MODEL if provider == "groq" else MODEL)
        if not api_key:
            self.set_setting("last_api_status", "Сначала добавь API-ключ " + label, reload_settings=True)
            self._show_menu_result("Сначала добавь API-ключ " + label + ".", True)
            return
        self.set_setting("last_api_status", "Проверка запущена: " + label + " / " + model + "…", reload_settings=True)
        self._show_menu_result("Проверка " + label + " запущена в отдельном потоке…")
        self.logger.info("DeepReply: %s API test requested", label)
        self._start_background(self._perform_api_test, (provider, api_key), task_name="api-test")

    def _perform_api_test(self, provider, api_key):
        label = self._provider_label(provider)
        model = QWEN_MODEL if provider == "qwen" else (GROQ_MODEL if provider == "groq" else MODEL)
        try:
            self._ask_ai(provider, api_key, [{"role": "user", "content": "Ответь одним словом: OK"}], max_tokens=16)
            status = "Генерация работает • " + label + " / " + model
            self.set_setting("last_api_status", status, reload_settings=True)
            self.logger.info("DeepReply: live %s test succeeded", label)
            self._show_menu_result(label + " отвечает. " + model)
        except Exception as exc:
            detail = str(exc)
            response = getattr(exc, "response", None)
            if response is not None:
                try:
                    body = response.json()
                    detail = str(body.get("error", {}).get("message") or ("HTTP " + str(response.status_code)))
                except Exception:
                    detail = "HTTP " + str(response.status_code)
            if api_key:
                detail = detail.replace(api_key, "[скрытый ключ]")
            status = "Ошибка проверки: " + detail[:180]
            self.set_setting("last_api_status", status, reload_settings=True)
            self.logger.exception("DeepReply: live %s test failed", label)
            self._show_menu_result("Проверка " + label + " не прошла: " + detail[:120], True)

    def _extract_private_peer(self, message):
        # Private chats have a positive dialog_id / PeerUser.user_id.
        dialog_id = self._coerce_peer_id(self._read_object_value(message, "dialog_id", "dialogId"))
        if dialog_id is not None and dialog_id > 0:
            return dialog_id

        peer = self._read_object_value(message, "peer_id", "peerId")
        user_id = self._coerce_peer_id(self._read_object_value(peer, "user_id", "userId"))
        if user_id is not None and user_id > 0:
            return user_id

        owner = self._read_object_value(message, "messageOwner")
        if owner is not None:
            dialog_id = self._coerce_peer_id(self._read_object_value(owner, "dialog_id", "dialogId"))
            if dialog_id is not None and dialog_id > 0:
                return dialog_id
            peer = self._read_object_value(owner, "peer_id", "peerId")
            user_id = self._coerce_peer_id(self._read_object_value(peer, "user_id", "userId"))
            if user_id is not None and user_id > 0:
                return user_id
        return 0

    def _set_reply_status(self, status):
        try:
            self.set_setting("last_reply_status", str(status)[:220], reload_settings=False)
        except Exception:
            self.logger.exception("DeepReply: could not store reply status")

    def on_update_hook(self, update_name: str, account: int, update: Any) -> HookResult:
        # Telegram may wrap a short private message in TL_updateShort.
        if update_name == "TL_updateShort":
            nested = self._read_object_value(update, "update")
            if nested is not None:
                nested_name = type(nested).__name__
                if "ShortMessage" in nested_name or self._read_object_value(nested, "user_id", "userId") is not None:
                    return self.on_update_hook("TL_updateShortMessage", account, nested)
                if "NewMessage" in nested_name:
                    return self.on_update_hook("TL_updateNewMessage", account, nested)
            return HookResult()

        if update_name not in ("TL_updateNewMessage", "TL_updateShortMessage"):
            return HookResult()
        if not self.get_setting("enabled", False):
            return HookResult()

        try:
            if update_name == "TL_updateShortMessage":
                message = update
                peer_id = self._coerce_peer_id(self._read_object_value(update, "user_id", "userId")) or 0
                body_value = self._read_object_value(update, "message") or ""
                message_id = self._coerce_peer_id(self._read_object_value(update, "id")) or 0
                is_outgoing = bool(self._read_object_value(update, "out") or False)
            else:
                message = self._read_object_value(update, "message")
                if message is None:
                    return HookResult()
                peer_id = self._extract_private_peer(message)
                owner = self._read_object_value(message, "messageOwner")
                body_value = self._read_object_value(message, "message", "messageText")
                if not body_value and owner is not None:
                    body_value = self._read_object_value(owner, "message")
                message_id = self._coerce_peer_id(self._read_object_value(message, "id"))
                if not message_id and owner is not None:
                    message_id = self._coerce_peer_id(self._read_object_value(owner, "id"))
                message_id = message_id or 0
                is_outgoing = bool(self._read_object_value(message, "out") or
                                   (self._read_object_value(owner, "out") if owner is not None else False))

            if is_outgoing:
                return HookResult()
            if peer_id <= 0:
                self._set_reply_status("Входящее сообщение найдено, но ID личного чата не распознан.")
                self.logger.warning("DeepReply: incoming update has no positive private dialog id")
                return HookResult()

            body = str(body_value or "").strip()
            if not body:
                return HookResult()
            if len(body) > MAX_INPUT_CHARS:
                self._record("Пропуск", peer_id, "Сообщение длиннее допустимого лимита", "пропущено")
                self._set_reply_status("Сообщение пропущено: превышен лимит длины.")
                return HookResult()

            chats = self._read_json_setting("allowed_chats_json", {})
            allowlist_only = bool(self.get_setting("reply_allowlist_only", True))
            if allowlist_only and str(peer_id) not in chats:
                self._record("Пропуск", peer_id, "Чат не находится в списке разрешённых", "пропущено")
                self._set_reply_status("Сообщение получено, но чат не разрешён в списке автоответов.")
                return HookResult()

            seen = getattr(self, "_seen", None)
            if seen is None:
                self._seen = set()
                seen = self._seen
            key = (int(account), peer_id, message_id)
            if message_id and key in seen:
                return HookResult()
            if message_id:
                seen.add(key)
                if len(seen) > 2000:
                    seen.clear()
                    seen.add(key)

            # Save the incoming event before checking API connectivity, so the
            # history still explains why no reply was generated.
            self._record("Входящее", peer_id, body, "получено")

            provider, api_key = self._get_provider_credentials()
            label = self._provider_label(provider)
            if not api_key:
                self._set_reply_status("Входящее записано в историю, но API-ключ " + label + " не добавлен.")
                return HookResult()

            now = time.time()
            cooldown = self._last_reply_at.get((account, peer_id), 0)
            if now - cooldown < 10:
                self._record("Пропуск", peer_id, "Сработала пауза между ответами", "пауза")
                self._set_reply_status("Автоответ пропущен: действует пауза между ответами в этом чате.")
                return HookResult()

            self._last_reply_at[(account, peer_id)] = now
            self._set_reply_status("Входящее сообщение записано; отправляю запрос в " + label + "…")
            delay_index = int(self.get_setting("reply_delay", 1) or 0)
            delay_seconds = [0, 3, 5, 10][max(0, min(3, delay_index))]
            self._start_background(
                self._generate_and_send,
                (account, peer_id, body, provider, api_key),
                delay_seconds,
                "auto-reply",
            )
        except Exception as exc:
            self._set_reply_status("Ошибка обработки входящего сообщения: " + type(exc).__name__)
            self.logger.exception("DeepReply: failed to process incoming update")
        return HookResult()

    def _updates_entries(self, items):
        """Convert Python and Java update collections to a Python list."""
        try:
            count = int(items.size())
            return [items.get(i) for i in range(count)]
        except Exception:
            pass
        try:
            return [items[i] for i in range(len(items))]
        except Exception:
            pass
        try:
            iterator = items.iterator()
            result = []
            while iterator.hasNext():
                result.append(iterator.next())
            return result
        except Exception:
            return []

    def on_updates_hook(self, container_name: str, account: int, updates: Any) -> HookResult:
        """Fallback parser for Telegram update containers; ignore unrelated batches quietly."""
        if container_name not in ("TL_updates", "TL_updatesCombined", "TL_updateShort"):
            return HookResult()
        if not self.get_setting("enabled", False):
            return HookResult()

        try:
            items = self._read_object_value(updates, "updates")
            if items is not None:
                entries = self._updates_entries(items)
            else:
                nested = self._read_object_value(updates, "update")
                entries = [nested] if nested is not None else []

            processed = 0
            for item in entries:
                if item is None:
                    continue
                candidates = [item]
                nested = self._read_object_value(item, "update")
                if nested is not None and nested is not item:
                    candidates.append(nested)

                for candidate in candidates:
                    class_name = type(candidate).__name__
                    body = self._read_object_value(candidate, "message")
                    user_id = self._read_object_value(candidate, "user_id", "userId")
                    if ("ShortMessage" in class_name or
                            (user_id is not None and isinstance(body, str))):
                        self.on_update_hook("TL_updateShortMessage", account, candidate)
                        processed += 1
                        break
                    if ("NewMessage" in class_name or
                            (body is not None and not isinstance(body, str))):
                        self.on_update_hook("TL_updateNewMessage", account, candidate)
                        processed += 1
                        break

            # Most Telegram update batches contain read receipts, typing and
            # other non-message events. They are normal and must not overwrite
            # the real auto-reply status or make the history look broken.
            if processed:
                self.logger.debug("DeepReply: inspected %s message update(s) in %s",
                                  processed, container_name)
        except Exception as exc:
            self._set_reply_status("Ошибка чтения пакета обновлений: " + type(exc).__name__)
            self.logger.exception("DeepReply: failed to inspect %s", container_name)
        return HookResult()

    def _ask_gemini(self, api_key, messages, max_tokens=260):
        system_text = ""
        contents = []
        for message in messages:
            role = str(message.get("role", "user")).lower()
            content = str(message.get("content", "") or "")
            if role == "system":
                system_text = content
            elif role in ("user", "assistant"):
                contents.append({
                    "role": "model" if role == "assistant" else "user",
                    "parts": [{"text": content}],
                })
        if not contents:
            raise RuntimeError("Для Gemini не найдено пользовательское сообщение")
        payload = {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max(16, int(max_tokens))},
        }
        if system_text:
            payload["systemInstruction"] = {"parts": [{"text": system_text}]}
        response = requests.post(
            API_URL + MODEL + ":generateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=(10, 45),
        )
        response.raise_for_status()
        result = response.json()
        candidates = result.get("candidates") or []
        if not candidates:
            feedback = result.get("promptFeedback") or {}
            raise RuntimeError("Gemini: " + str(feedback.get("blockReason") or "пустой ответ"))
        parts = (candidates[0].get("content") or {}).get("parts") or []
        answer = "\n".join(str(part.get("text", "")) for part in parts if part.get("text")).strip()
        if not answer:
            raise RuntimeError("Gemini не вернул текст: " + str(candidates[0].get("finishReason", "unknown")))
        return answer

    def _ask_qwen(self, api_key, messages, max_tokens=260):
        payload = {
            "model": QWEN_MODEL,
            "messages": [
                {"role": str(item.get("role", "user")), "content": str(item.get("content", "") or "")}
                for item in messages
                if str(item.get("role", "user")).lower() in ("system", "user", "assistant")
            ],
            "max_tokens": max(16, int(max_tokens)),
            "stream": False,
        }
        if not payload["messages"]:
            raise RuntimeError("Для Qwen не найдено сообщений")
        response = requests.post(
            QWEN_API_URL,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=(10, 45),
        )
        response.raise_for_status()
        result = response.json()
        choices = result.get("choices") or []
        if not choices:
            raise RuntimeError("Qwen: API вернул пустой список ответов")
        answer = str((choices[0].get("message") or {}).get("content") or "").strip()
        if not answer:
            raise RuntimeError("Qwen не вернул текст ответа")
        return answer

    def _ask_groq(self, api_key, messages, max_tokens=260):
        # GPT-OSS spends part of its completion budget on reasoning.
        # Keep enough headroom so short chat replies are not cut off before content.
        payload = {
            "model": GROQ_MODEL,
            "messages": [
                {"role": str(item.get("role", "user")).lower(),
                 "content": str(item.get("content", "") or "")}
                for item in messages
                if str(item.get("role", "user")).lower() in ("system", "user", "assistant")
            ],
            "max_completion_tokens": max(1024, int(max_tokens) + 768),
            "include_reasoning": False,
            "reasoning_effort": "low",
            "stream": False,
        }
        if not payload["messages"]:
            raise RuntimeError("Для Groq не найдено сообщений")
        response = requests.post(
            GROQ_API_URL,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=(10, 60),
        )
        response.raise_for_status()
        result = response.json()
        choices = result.get("choices") or []
        if not choices:
            raise RuntimeError("Groq: API вернул пустой список ответов")
        choice = choices[0] or {}
        message = choice.get("message") or {}
        answer = str(message.get("content") or "").strip()
        if not answer:
            finish_reason = str(choice.get("finish_reason") or "не указан")
            if message.get("reasoning"):
                raise RuntimeError("Groq вернул только reasoning без текста ответа (finish_reason=" + finish_reason + ")")
            raise RuntimeError("Groq не вернул текст ответа (finish_reason=" + finish_reason + ")")
        return answer

    def _ask_ai(self, provider, api_key, messages, max_tokens=260):
        if provider == "qwen":
            return self._ask_qwen(api_key, messages, max_tokens=max_tokens)
        if provider == "groq":
            return self._ask_groq(api_key, messages, max_tokens=max_tokens)
        return self._ask_gemini(api_key, messages, max_tokens=max_tokens)

    def _generate_and_send(self, account, peer_id, body, provider, api_key):
        try:
            style_index = int(self.get_setting("reply_style", 0) or 0)
            styles = [
                "Спокойный, естественный тон.",
                "Дружелюбный и тёплый тон, без фамильярности.",
                "Лёгкий уместный юмор, без оскорблений.",
            ]
            length_index = int(self.get_setting("reply_length", 0) or 0)
            limits = [120, 260, 420]
            prompt = (
                "Ты — DeepReply AI, автоматический ИИ-помощник. Всегда честно обозначай, "
                "что ты ИИ; не выдавай себя за владельца аккаунта или человека. "
                "Не запрашивай пароли, коды входа или платёжные данные. "
                "Отвечай кратко и на языке собеседника. " + styles[max(0, min(2, style_index))]
            )
            answer = self._ask_ai(provider, api_key, [
                {"role": "system", "content": prompt},
                {"role": "user", "content": body},
            ], max_tokens=limits[max(0, min(2, length_index))])
            if not answer:
                self._record("Ответ ИИ", peer_id, "Пустой ответ от модели", "ошибка")
                self._set_reply_status(self._provider_label(provider) + " вернул пустой ответ.")
                return
            answer = answer[:MAX_REPLY_CHARS]
            self.client(account).send_text(peer_id, AI_LABEL + answer)
            self._record("Ответ ИИ", peer_id, answer, "отправлено")
            self._set_reply_status("Ответ ИИ отправлен в личный чат.")
        except Exception as exc:
            self._set_error("Не удалось создать или отправить ответ: " + str(exc))
            self._set_reply_status("Ошибка генерации или отправки: " + type(exc).__name__ + ". Подробности в последней ошибке.")
            self.logger.exception("DeepReply: generation or sending failed")

    # ---------- Scheduled channel publication ----------
    def _watch_auto_publish(self):
        if not getattr(self, "_active", False):
            return
        self._start_daily_job_if_ready()
        run_on_queue(lambda: self._watch_auto_publish(), GLOBAL_QUEUE, 60000)

    def _start_daily_job_if_ready(self):
        if self._post_job_started or not self.get_setting("auto_publish", False):
            return
        channels = self._read_json_setting("allowed_channels_json", {})
        provider, api_key = self._get_provider_credentials()
        if not channels or not api_key:
            return
        self._post_job_started = True
        last_post = float(self.get_setting("last_post_at", 0) or 0)
        interval_index = int(self.get_setting("publish_interval", 0) or 0)
        interval = PUBLISH_INTERVALS[max(0, min(2, interval_index))] * 3600
        delay_ms = max(60000, int((last_post + interval - time.time()) * 1000)) if last_post else interval * 1000
        run_on_queue(self._daily_publish, GLOBAL_QUEUE, delay_ms)

    def _daily_publish(self):
        self._post_job_started = False
        if not self.get_setting("auto_publish", False):
            return
        channels = self._read_json_setting("allowed_channels_json", {})
        provider, api_key = self._get_provider_credentials()
        if not channels or not api_key:
            return
        try:
            ids = sorted(channels.keys())
            cursor = int(self.get_setting("channel_cursor", 0) or 0) % len(ids)
            peer_key = ids[cursor]
            info = channels[peer_key]
            account = int(info.get("account", 0) or 0)
            peer_id = int(peer_key)
            length_index = int(self.get_setting("post_length", 0) or 0)
            length_text = "1–2 коротких предложения" if length_index == 0 else "2–4 коротких предложения"
            answer = self._ask_ai(provider, api_key, [
                {"role": "system", "content": (
                    "Ты пишешь короткий пост для Telegram-канала. Сам выбери безопасную "
                    "интересную тему из технологий, науки, культуры, игр, истории или "
                    "повседневных наблюдений. Русский язык, живой стиль, " + length_text +
                    ". Не придумывай свежие новости и сомнительные факты. Верни только текст."
                )},
                {"role": "user", "content": "Придумай одну новую короткую публикацию."},
            ], max_tokens=180 if length_index == 0 else 260)
            if not answer:
                self._record("Публикация", peer_id, "Модель вернула пустой текст", "ошибка")
                return
            answer = answer[:MAX_REPLY_CHARS]
            self.client(account).send_text(peer_id, AI_LABEL + answer)
            self.set_setting("last_post_at", int(time.time()))
            self.set_setting("channel_cursor", (cursor + 1) % len(ids))
            self._record("Публикация", peer_id, answer, "отправлено")
        except Exception as exc:
            self._set_error("Ошибка публикации: " + str(exc))
            self.logger.exception("DeepReply: channel publication failed")
        finally:
            self._start_daily_job_if_ready()

    def on_plugin_unload(self):
        self._active = False
        self._post_job_started = False
        self._save_history()
