# DeepReply AI — exteraGram plugin
# Messages are sent to DeepSeek API for generation. Enable only if you accept this.

from typing import Any, List
import time
import requests

from base_plugin import BasePlugin, HookResult
from ui.settings import Header, Input, Switch, Text
from client_utils import run_on_queue

__id__ = "deepreply_ai"
__name__ = "DeepReply AI"
__description__ = "AI auto-replies in private chats using DeepSeek. Replies are clearly labeled as AI."
__author__ = "kkiyama228"
__version__ = "0.1.0"
__icon__ = "exteraPlugins/1"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.5.0"
__requirements__ = ["requests"]
__category__ = ["integrations", "chats"]

API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-flash"
AI_LABEL = "🤖 AI-ответ DeepReply: "
COOLDOWN_SECONDS = 60
MAX_HISTORY_MESSAGES = 8
MAX_REPLY_CHARS = 1800


class DeepReplyAIPlugin(BasePlugin):
    def on_plugin_load(self):
        self._last_reply = {}
        self._history = {}
        self._seen = set()
        self.add_hook("TL_updateNewMessage")
        self.add_hook("TL_updateNewChannelMessage")
        self.logger.info("DeepReply AI loaded; auto-reply is off by default")

    def create_settings(self) -> List[Any]:
        return [
            Header(text="Подключение DeepSeek"),
            Text(
                text="Важно: текст входящих личных сообщений будет отправляться в DeepSeek для генерации ответа. Не включай автоответ, если не согласен с этой передачей данных.",
                red=True,
            ),
            Input(
                key="api_key",
                text="DeepSeek API key",
                default="",
                subtext="Ключ хранится в настройках плагина на устройстве. Не публикуй его в GitHub и не отправляй в чат.",
            ),
            Header(text="Автоответ"),
            Switch(
                key="enabled",
                text="Включить автоответ",
                default=False,
                subtext="Отвечает только на новые входящие сообщения в личных чатах.",
            ),
            Text(
                text="Каждый ответ начинается с отметки «AI-ответ DeepReply», чтобы собеседник видел, что отвечает ИИ.",
            ),
        ]

    def on_update_hook(self, update_name: str, account: int, update: Any) -> HookResult:
        if update_name not in ("TL_updateNewMessage", "TL_updateNewChannelMessage"):
            return HookResult()
        if not self.get_setting("enabled", False):
            return HookResult()

        try:
            message = getattr(update, "message", None)
            if message is None:
                return HookResult()

            # Only ordinary incoming private messages. Negative dialog IDs are groups/channels.
            if bool(getattr(message, "out", False)):
                return HookResult()

            dialog_id = int(getattr(message, "dialog_id", 0) or 0)
            if dialog_id <= 0:
                return HookResult()

            body = str(getattr(message, "message", "") or "").strip()
            if not body:
                return HookResult()

            message_id = int(getattr(message, "id", 0) or 0)
            dedupe_key = (account, dialog_id, message_id)
            if message_id and dedupe_key in self._seen:
                return HookResult()
            if message_id:
                self._seen.add(dedupe_key)
                if len(self._seen) > 500:
                    self._seen.clear()
                    self._seen.add(dedupe_key)

            now = time.time()
            if now - self._last_reply.get((account, dialog_id), 0) < COOLDOWN_SECONDS:
                return HookResult()

            api_key = str(self.get_setting("api_key", "") or "").strip()
            if not api_key:
                self.logger.warning("DeepReply AI: add your DeepSeek API key in plugin settings")
                return HookResult()

            self._last_reply[(account, dialog_id)] = now
            run_on_queue(
                lambda: self._generate_and_send(account, dialog_id, body, api_key)
            )
        except Exception:
            self.logger.exception("DeepReply AI failed to process incoming update")

        return HookResult()

    def _generate_and_send(self, account: int, dialog_id: int, body: str, api_key: str):
        try:
            history = self._history.get((account, dialog_id), [])
            messages = [
                {
                    "role": "system",
                    "content": (
                        "Ты — DeepReply AI, автоматический ИИ-помощник пользователя Telegram. "
                        "Всегда честно говори, что ты ИИ, не выдавай себя за владельца аккаунта, "
                        "не обещай действий от его имени и не проси пароли, коды входа или личные "
                        "секреты. Отвечай кратко, дружелюбно и на языке собеседника. "
                        "Если вопрос требует личного решения владельца аккаунта, скажи, что он ответит сам."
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
                    "max_tokens": 500,
                },
                timeout=25,
            )
            response.raise_for_status()
            payload = response.json()
            answer = payload["choices"][0]["message"]["content"].strip()
            if not answer:
                return

            answer = answer[:MAX_REPLY_CHARS]
            client = self.client(account)
            client.send_text(dialog_id, AI_LABEL + answer)

            updated = history + [
                {"role": "user", "content": body},
                {"role": "assistant", "content": answer},
            ]
            self._history[(account, dialog_id)] = updated[-MAX_HISTORY_MESSAGES:]
        except Exception:
            self.logger.exception("DeepReply AI: generation or sending failed")
            self._last_reply[(account, dialog_id)] = 0

    def on_plugin_unload(self):
        self._history = {}
        self._last_reply = {}
        self._seen = set()
