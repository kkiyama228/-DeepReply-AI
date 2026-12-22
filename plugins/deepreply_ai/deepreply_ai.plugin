# DeepReply AI — exteraGram plugin
# Incoming private text messages are sent to DeepSeek to generate an AI reply.
# Replies are explicitly labeled as AI-generated.

from typing import Any, List
import requests

from base_plugin import BasePlugin, HookResult
from ui.settings import Header, Input, Switch, Text
from client_utils import run_on_queue

__id__ = "deepreply_ai"
__name__ = "DeepReply AI"
__description__ = "AI auto-replies to incoming private messages using DeepSeek. Replies are labeled as AI."
__author__ = "kkiyama228"
__version__ = "0.2.0"
__icon__ = "exteraPlugins/1"
__app_version__ = ">=12.5.1"
# Account-bound client helpers used below require SDK 1.4.5.0 or newer.
__sdk_version__ = ">=1.4.5.0"
__requirements__ = ["requests"]
__category__ = ["integrations", "chats"]

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
AI_LABEL = "🤖 AI-ответ DeepReply:\n"
MAX_HISTORY_MESSAGES = 8
MAX_REPLY_CHARS = 1800
MAX_INPUT_CHARS = 6000


class DeepReplyAIPlugin(BasePlugin):
    def on_plugin_load(self):
        self._history = {}
        self._seen = set()
        self.add_hook("TL_updateNewMessage")
        self.logger.info("DeepReply AI loaded; auto-reply is disabled by default")

    def create_settings(self) -> List[Any]:
        return [
            Header(text="Подключение DeepSeek"),
            Text(
                text=(
                    "Для генерации ответа текст входящего личного сообщения "
                    "передаётся сервису DeepSeek. Не включай автоответ для "
                    "переписок с конфиденциальными данными."
                ),
                red=True,
            ),
            Input(
                key="api_key",
                text="DeepSeek API key",
                default="",
                subtext=(
                    "Вставь ключ здесь, в настройках плагина. Не добавляй его "
                    "в GitHub и никому не отправляй."
                ),
            ),
            Header(text="Автоответ"),
            Switch(
                key="enabled",
                text="Включить автоответ",
                default=False,
                subtext=(
                    "Отвечает на новые входящие текстовые сообщения "
                    "в личных чатах. Группы и каналы не затрагиваются."
                ),
            ),
            Text(
                text=(
                    "Каждый ответ начинается с отметки «AI-ответ DeepReply». "
                    "Собеседник должен понимать, что отвечает ИИ."
                )
            ),
        ]

    def on_update_hook(self, update_name: str, account: int, update: Any) -> HookResult:
        if update_name != "TL_updateNewMessage":
            return HookResult()

        if not self.get_setting("enabled", False):
            return HookResult()

        try:
            message = getattr(update, "message", None)
            if message is None or bool(getattr(message, "out", False)):
                return HookResult()

            # SDK exposes dialog_id on update.message; positive IDs are private chats.
            dialog_id = int(getattr(message, "dialog_id", 0) or 0)
            if dialog_id <= 0:
                return HookResult()

            body = str(getattr(message, "message", "") or "").strip()
            if not body or len(body) > MAX_INPUT_CHARS:
                return HookResult()

            message_id = int(getattr(message, "id", 0) or 0)
            if message_id:
                key = (account, dialog_id, message_id)
                if key in self._seen:
                    return HookResult()
                self._seen.add(key)
                if len(self._seen) > 1500:
                    self._seen.clear()
                    self._seen.add(key)

            api_key = str(self.get_setting("api_key", "") or "").strip()
            if not api_key:
                self.logger.warning("DeepReply AI: add the API key in plugin settings")
                return HookResult()

            # Network work must not block Telegram's update/UI thread.
            run_on_queue(
                lambda: self._generate_and_send(account, dialog_id, body, api_key)
            )
        except Exception:
            self.logger.exception("DeepReply AI: failed to process incoming update")

        return HookResult()

    def _generate_and_send(self, account: int, dialog_id: int, body: str, api_key: str):
        try:
            history_key = (account, dialog_id)
            history = list(self._history.get(history_key, []))

            messages = [
                {
                    "role": "system",
                    "content": (
                        "Ты — DeepReply AI, автоматический ИИ-помощник. "
                        "Ты отвечаешь вместо владельца аккаунта, но никогда не "
                        "скрывай, что ты искусственный интеллект. Не утверждай, "
                        "что ты человек или сам владелец аккаунта. Не обещай "
                        "действий от имени владельца. Не запрашивай пароли, "
                        "коды входа, платёжные данные и другие секреты. "
                        "Если собеседник просит личное решение или действие, "
                        "которое может выполнить только владелец, вежливо "
                        "скажи, что владелец ответит самостоятельно. "
                        "Пиши кратко и на языке собеседника."
                    ),
                }
            ]
            messages.extend(history[-MAX_HISTORY_MESSAGES:])
            messages.append({"role": "user", "content": body})

            response = requests.post(
                API_URL,
                headers={
                    "Authorization": "Bearer " + api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "model": MODEL,
                    "messages": messages,
                    "stream": False,
                    "thinking": {"type": "disabled"},
                    "max_tokens": 500,
                },
                timeout=(10, 35),
            )
            response.raise_for_status()
            payload = response.json()
            answer = str(
                payload["choices"][0]["message"].get("content") or ""
            ).strip()

            if not answer:
                self.logger.warning("DeepReply AI: DeepSeek returned an empty answer")
                return

            answer = answer[:MAX_REPLY_CHARS]
            # AccountClient is documented by exteraGram SDK; this sends from
            # the same account that received the update, not the selected UI account.
            self.client(account).send_text(dialog_id, AI_LABEL + answer)

            updated = history + [
                {"role": "user", "content": body},
                {"role": "assistant", "content": answer},
            ]
            self._history[history_key] = updated[-MAX_HISTORY_MESSAGES:]
        except Exception:
            self.logger.exception("DeepReply AI: generation or sending failed")

    def on_plugin_unload(self):
        self._history = {}
        self._seen = set()
